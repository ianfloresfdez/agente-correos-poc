"""Registro de agentes: cards A2A en agents/ + una key de LiteLLM por agente aprobado.
Sin card aprobada no hay key, y sin key el agente no puede llamar al LLM."""
import base64
import hashlib
import json
import urllib.request
from pathlib import Path

LITELLM_URL = "http://localhost:4000"
LITELLM_MASTER_KEY = "sk-master-demo"  # shortcut: clave de demo; en real, de un gestor de secretos
LANGFUSE_URL = "http://localhost:3100"
LANGFUSE_KEYS = ("pk-lf-demo", "sk-lf-demo")
AGENTS_DIR = Path("agents")
KEYS_FILE = Path(".agent-keys.json")  # en .gitignore
GOV_EXT = "https://example.com/a2a/ext/gobierno/v1"


def load_cards() -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(AGENTS_DIR.glob("*.json"))]


def governance(card: dict) -> dict:
    return next(e["params"] for e in card["capabilities"]["extensions"] if e["uri"] == GOV_EXT)


def load_keys() -> dict:
    return json.loads(KEYS_FILE.read_text()) if KEYS_FILE.exists() else {}


def agent_key(agent_id: str) -> str:
    key = load_keys().get(agent_id)
    if not key:
        raise PermissionError(f"El agente '{agent_id}' no está registrado: ejecuta `python -m mailagent.registro`")
    return key


def _post(url: str, body: dict, headers: dict, method: str = "POST") -> dict:
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", **headers}, method=method)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read() or b"{}")


def register() -> None:
    """Da de alta cada card en la pestaña Agents de LiteLLM y, si está aprobada, le crea una key vinculada."""
    admin = {"Authorization": f"Bearer {LITELLM_MASTER_KEY}"}
    with urllib.request.urlopen(urllib.request.Request(f"{LITELLM_URL}/v1/agents", headers=admin), timeout=10) as r:
        existing = {a["agent_name"]: a["agent_id"] for a in json.loads(r.read())}
    keys = load_keys()
    for card in load_cards():
        gov = governance(card)
        approved = gov["estado"] == "aprobado"
        if gov["id"] not in existing:
            existing[gov["id"]] = _post(f"{LITELLM_URL}/v1/agents", {
                "agent_name": gov["id"],
                "agent_card_params": card,
                "enabled": approved,
                "object_permission": {"models": gov["modelos_permitidos"]},
            }, admin)["agent_id"]
            print(f"- {gov['id']}: dado de alta en LiteLLM ({'activo' if approved else gov['estado']})")
        if not approved:
            print(f"- {gov['id']}: {gov['estado']}, sin key")
            continue
        budget = {
            "agent_id": existing[gov["id"]],  # el gasto de la key se atribuye al agente en la pestaña Agents
            "models": gov["modelos_permitidos"],
            "max_budget": gov["presupuesto_mensual_eur"],  # shortcut: LiteLLM cuenta en USD; para la demo 1 USD ≈ 1 €
            "budget_duration": "30d",
            "metadata": {"responsable": gov["responsable"], "riesgo": gov["riesgo_eu_ai_act"]},
        }
        if gov["id"] in keys:  # re-aplica la card por si cambió el presupuesto o los modelos
            _post(f"{LITELLM_URL}/key/update", {"key": keys[gov["id"]], **budget}, admin)
            print(f"- {gov['id']}: key actualizada")
        else:
            keys[gov["id"]] = _post(f"{LITELLM_URL}/key/generate", {"key_alias": gov["id"], **budget}, admin)["key"]
            print(f"- {gov['id']}: key creada, presupuesto {gov['presupuesto_mensual_eur']} / 30 días")
        # Kill switch: LiteLLM solo llama a un webhook; lo apuntamos a su propio /key/block para que corte la key del agente.
        _post(f"{LITELLM_URL}/v1/agents/{existing[gov['id']]}", {"kill_switch": {
            "url": "http://localhost:4000/key/block",  # visto desde dentro del contenedor de LiteLLM
            "body": {"key": hashlib.sha256(keys[gov["id"]].encode()).hexdigest()},  # hash, no la key en claro
            "auth": {"type": "bearer", "token": LITELLM_MASTER_KEY},  # shortcut: master key; en real, una key solo para /key/block
        }}, admin, "PATCH")
        print(f"- {gov['id']}: kill switch conectado")
    KEYS_FILE.write_text(json.dumps(keys, indent=2))
    _langfuse_price()


def _langfuse_price() -> None:
    """Mismo precio que en litellm/config.yaml, para que Langfuse calcule el coste de cada traza."""
    auth = {"Authorization": "Basic " + base64.b64encode(":".join(LANGFUSE_KEYS).encode()).decode()}
    with urllib.request.urlopen(urllib.request.Request(f"{LANGFUSE_URL}/api/public/models?limit=100", headers=auth), timeout=10) as r:
        if any(m["modelName"] == "clasificador" for m in json.loads(r.read())["data"]):
            return
    _post(f"{LANGFUSE_URL}/api/public/models", {"modelName": "clasificador", "matchPattern": "(?i)^clasificador$",
          "unit": "TOKENS", "inputPrice": 0.00000015, "outputPrice": 0.0000006}, auth)
    print("- precio del modelo 'clasificador' registrado en Langfuse")


def kill(agent_id: str) -> None:
    """Dispara el kill switch del agente (lo mismo que el botón de la UI de LiteLLM)."""
    admin = {"Authorization": f"Bearer {LITELLM_MASTER_KEY}"}
    with urllib.request.urlopen(urllib.request.Request(f"{LITELLM_URL}/v1/agents", headers=admin), timeout=10) as r:
        litellm_id = next(a["agent_id"] for a in json.loads(r.read()) if a["agent_name"] == agent_id)
    _post(f"{LITELLM_URL}/v1/agents/{litellm_id}/kill_switch", {}, admin)
    print(f"Kill switch disparado: la key de '{agent_id}' está bloqueada")


def reactivate(agent_id: str) -> None:
    _post(f"{LITELLM_URL}/key/unblock", {"key": agent_key(agent_id)}, {"Authorization": f"Bearer {LITELLM_MASTER_KEY}"})
    print(f"'{agent_id}' reactivado")


if __name__ == "__main__":
    import sys
    # python -m mailagent.registro                       -> registrar
    # python -m mailagent.registro kill <agente>         -> disparar kill switch
    # python -m mailagent.registro reactivar <agente>    -> desbloquear
    {"kill": kill, "reactivar": reactivate}[sys.argv[1]](sys.argv[2]) if len(sys.argv) > 2 else register()
