"""Agente con LangGraph: leer -> clasificar -> ERP o revisión humana. Cada correo es una traza en Langfuse."""
import email
import hashlib
import json
import time
import uuid
from datetime import datetime, timezone
from email import policy
from pathlib import Path
from typing import TypedDict

import openai
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph

from . import classifier
from .registro import agent_key

AGENT_ID = "agente-correos-erp"


class State(TypedDict, total=False):
    path: Path
    out: Path
    raw: bytes
    msg_id: str
    sender: str
    subject: str
    body: str
    attachments: list
    category: str
    confidence: float
    reason: str
    usage: dict
    decision: str


def leer(state: State) -> State:
    raw = state["path"].read_bytes()
    msg = email.message_from_bytes(raw, policy=policy.default)
    body = msg.get_body(preferencelist=("plain", "html"))
    return {
        "raw": raw,
        "msg_id": hashlib.sha1((msg["Message-ID"] or state["path"].name).encode()).hexdigest()[:12],
        "sender": str(msg["From"] or ""),
        "subject": str(msg["Subject"] or ""),
        "body": body.get_content() if body else "",
        "attachments": [(p.get_filename() or "adjunto.bin", p.get_payload(decode=True) or b"") for p in msg.iter_attachments()],
    }


def clasificar(state: State, config: RunnableConfig) -> State:
    try:
        result, usage = classifier.classify(
            state["subject"], state["body"], [n for n, _ in state["attachments"]], agent_key(AGENT_ID), config
        )
        return {**result.model_dump(), "usage": usage}
    except (PermissionError, openai.AuthenticationError):
        raise  # agente sin registrar o key bloqueada por el kill switch: parar del todo
    except Exception as e:  # LLM caído, presupuesto agotado, JSON roto... -> revisión humana, nunca se pierde el correo
        return {"category": "otros", "confidence": 0.0, "reason": f"Error del clasificador: {e}", "usage": {}}


def decidir(state: State) -> str:
    # "otros" no tiene destino en el ERP: siempre lo mira una persona
    return "erp" if state["category"] != "otros" and state["confidence"] >= classifier.THRESHOLD else "revision"


def _upload(state: State, dest: Path, decision: str) -> State:
    """ERP simulado: una carpeta por correo. En producción, la API del ERP."""
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "correo.eml").write_bytes(state["raw"])
    for name, data in state["attachments"]:
        (dest / Path(name).name).write_bytes(data)  # Path().name: el nombre viene del remitente, evita "../"
    meta = {k: state[k] for k in ("msg_id", "sender", "subject", "category", "confidence", "reason")}
    (dest / "metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"decision": decision}


def a_erp(state: State) -> State:
    return _upload(state, state["out"] / "erp" / state["category"] / state["msg_id"], "erp")


def a_revision(state: State) -> State:
    return _upload(state, state["out"] / "revision" / state["msg_id"], "revision")


def build_graph():
    g = StateGraph(State)
    g.add_node("leer", leer)
    g.add_node("clasificar", clasificar)
    g.add_node("a_erp", a_erp)
    g.add_node("a_revision", a_revision)
    g.add_edge(START, "leer")
    g.add_edge("leer", "clasificar")
    g.add_conditional_edges("clasificar", decidir, {"erp": "a_erp", "revision": "a_revision"})
    g.add_edge("a_erp", END)
    g.add_edge("a_revision", END)
    return g.compile()


def _already_done(out: Path, msg_id: str) -> bool:
    return any(out.glob(f"erp/*/{msg_id}")) or (out / "revision" / msg_id).exists()


def process(input_dir: Path, out_dir: Path, callbacks=None) -> list[dict]:
    graph, run_id, traces = build_graph(), uuid.uuid4().hex[:8], []
    out_dir.mkdir(parents=True, exist_ok=True)
    for path in sorted(input_dir.glob("*.eml")):
        if _already_done(out_dir, leer({"path": path})["msg_id"]):
            continue  # ya procesado: no duplicar en el ERP ni gastar LLM
        start = time.perf_counter()
        try:
            s = graph.invoke({"path": path, "out": out_dir}, config={
                "callbacks": callbacks or [],
                "run_name": AGENT_ID,
                "metadata": {"langfuse_session_id": run_id, "langfuse_tags": [AGENT_ID], "langfuse_user_id": AGENT_ID},
            })
        except openai.AuthenticationError as e:
            # Kill switch: el correo actual y los siguientes se quedan sin tocar en el buzón
            print(f"AGENTE DETENIDO (kill switch): {e}")
            break
        traces.append({
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "run_id": run_id,
            "agent_id": AGENT_ID,
            "message_id": s["msg_id"],
            "from": s["sender"],
            "subject": s["subject"],
            "attachments": [n for n, _ in s["attachments"]],
            "category": s["category"],
            "confidence": s["confidence"],
            "reason": s["reason"],
            "decision": s["decision"],
            "input_tokens": s["usage"].get("input_tokens", 0),
            "output_tokens": s["usage"].get("output_tokens", 0),
            "duration_ms": round((time.perf_counter() - start) * 1000),
        })
    with (out_dir / "traces.jsonl").open("a", encoding="utf-8") as f:
        for t in traces:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
    return traces
