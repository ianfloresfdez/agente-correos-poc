"""Registro de agentes: cards A2A en agents/ + una key de LiteLLM por agente aprobado.
Sin card aprobada no hay key, y sin key el agente no puede llamar al LLM."""
import base64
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


def _post(url: str, body: dict, headers: dict) -> dict:
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read() or b"{}")


def litellm_key_info(key: str) -> dict:
    req = urllib.request.Request(f"{LITELLM_URL}/key/info?key={key}", headers={"Authorization": f"Bearer {LITELLM_MASTER_KEY}"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read())["info"]


def register() -> None:
    keys = load_keys()
    for card in load_cards():
        gov = governance(card)
        if gov["estado"] != "aprobado":
            print(f"- {gov['id']}: {gov['estado']}, sin key")
        elif gov["id"] in keys:
            print(f"- {gov['id']}: ya registrado")
        else:
            res = _post(f"{LITELLM_URL}/key/generate", {
                "key_alias": gov["id"],
                "models": gov["modelos_permitidos"],
                "max_budget": gov["presupuesto_mensual_eur"],  # shortcut: LiteLLM cuenta en USD; para la demo 1 USD ≈ 1 €
                "budget_duration": "30d",
                "metadata": {"responsable": gov["responsable"], "riesgo": gov["riesgo_eu_ai_act"]},
            }, {"Authorization": f"Bearer {LITELLM_MASTER_KEY}"})
            keys[gov["id"]] = res["key"]
            print(f"- {gov['id']}: key creada, presupuesto {gov['presupuesto_mensual_eur']} / 30 días")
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


if __name__ == "__main__":
    register()
