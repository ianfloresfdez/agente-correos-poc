"""Pipeline: leer correo -> clasificar -> ERP o revisión humana -> traza."""
import email
import hashlib
import json
import time
import uuid
from datetime import datetime, timezone
from email import policy
from pathlib import Path

from .classifier import THRESHOLD, classify

AGENT_ID = "agente-correos-erp"


def read_eml(path: Path):
    msg = email.message_from_bytes(path.read_bytes(), policy=policy.default)
    body = msg.get_body(preferencelist=("plain", "html"))
    attachments = [(p.get_filename() or "adjunto.bin", p.get_payload(decode=True) or b"") for p in msg.iter_attachments()]
    return msg, (body.get_content() if body else ""), attachments


def upload(dest: Path, raw: bytes, attachments, metadata: dict) -> None:
    """ERP simulado: una carpeta por correo con el .eml, los adjuntos y los metadatos.
    En producción esto sería una llamada a la API del ERP."""
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "correo.eml").write_bytes(raw)
    for name, data in attachments:
        (dest / Path(name).name).write_bytes(data)  # Path().name: el nombre viene del remitente, evita "../"
    (dest / "metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")


def process(input_dir: Path, out_dir: Path) -> list[dict]:
    run_id = uuid.uuid4().hex[:8]
    traces = []
    for path in sorted(input_dir.glob("*.eml")):
        start = time.perf_counter()
        raw = path.read_bytes()
        msg, body, attachments = read_eml(path)
        msg_id = hashlib.sha1((msg["Message-ID"] or path.name).encode()).hexdigest()[:12]
        result = classify(str(msg["Subject"] or ""), body, [n for n, _ in attachments])
        decision = "erp" if result.confidence >= THRESHOLD else "revision"
        dest = out_dir / ("erp/" + result.category if decision == "erp" else "revision") / msg_id
        if dest.exists():
            continue  # ya procesado: no duplicar en el ERP
        trace = {
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "run_id": run_id,
            "agent_id": AGENT_ID,
            "message_id": msg_id,
            "from": str(msg["From"] or ""),
            "subject": str(msg["Subject"] or ""),
            "attachments": [n for n, _ in attachments],
            "category": result.category,
            "confidence": result.confidence,
            "reason": result.reason,
            "decision": decision,
            "model": result.model,
            "input_tokens": result.input_tokens,
            "output_tokens": result.output_tokens,
            "cost_eur": 0.0,  # reglas = 0 €; con LLM: tokens x precio del modelo (o el dato del AI gateway)
        }
        upload(dest, raw, attachments, trace)
        trace["duration_ms"] = round((time.perf_counter() - start) * 1000, 1)
        traces.append(trace)
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "traces.jsonl").open("a", encoding="utf-8") as f:
        for t in traces:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
    return traces
