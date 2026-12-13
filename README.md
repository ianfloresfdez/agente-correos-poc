# PoC: agente de correos → ERP con plataforma de gobierno de agentes

Un agente que **lee correos, los clasifica con un LLM y sube el correo con sus adjuntos a un ERP**, dentro de una **plataforma de gobierno** con registro de agentes, control de gasto, trazabilidad y explicabilidad.

Stack 100 % open source y local, con coste 0 €:

| Pieza | Para qué |
|---|---|
| **LangGraph** | El agente como grafo: `leer → clasificar → ERP / revisión humana` |
| **LiteLLM** | Gateway LLM: una key por agente, modelos permitidos y presupuesto que se corta solo |
| **Langfuse** | Trazas de cada ejecución, tokens, coste, latencia y calidad |
| **Agent cards A2A** (`agents/*.json`) | La ficha de cada agente en un estándar abierto, ampliada con campos de gobierno. Se registran en la pestaña **Agents** de LiteLLM |
| **Ollama** (gemma4:12b) | Modelo local gratuito. Se cambia por Azure OpenAI o Claude solo en `litellm/config.yaml` |

## Arrancarlo

Requisitos: Docker Desktop, Ollama con `gemma4:12b` y Python 3.10 o superior.

```powershell
docker compose up -d                         # LiteLLM :4000 y Langfuse :3100
python -m venv .venv; .\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python -m mailagent.registro # da de alta las cards en LiteLLM y crea la key de cada agente aprobado
.\.venv\Scripts\python -m mailagent          # procesa samples/
.\.venv\Scripts\python -m unittest -v        # tests (no necesitan Docker ni LLM)
```

- **Registro de agentes y gasto por agente**: http://localhost:4000/ui, pestaña **Agents** (usuario `admin`, contraseña `admin`)
- **Trazas y motivo de cada decisión**: http://localhost:3100 (usuario `admin@demo.local`, contraseña `admin1234`)

## Cómo funciona el gobierno

```
agents/*.json (card A2A + ficha de gobierno, aprobada por PR)
      │  estado = aprobado
      ▼
mailagent.registro ──► LiteLLM Agents: agente con su card (activo solo si está aprobado)
                      └► key vinculada al agente (modelos permitidos + presupuesto 30 días)
                                    │
Correo ──► LangGraph: leer → clasificar (LLM vía LiteLLM con su key) → ERP | revisión humana
                │                                                    
                └──► Langfuse: traza de cada paso, tokens, coste, motivo de la decisión
```

- **Sin card aprobada no hay key**, y sin key el agente no puede llamar al LLM. El agente "Validación de facturas" está `planificado`: aparece en la pestaña Agents, desactivado y sin key.
- **Gasto por agente**: cada key está vinculada a su agente, así que la pestaña Agents muestra el gasto y la actividad de cada uno.
- **Presupuesto**: cuando el agente agota el suyo, LiteLLM rechaza las llamadas y los correos van a revisión humana. No se pierde ninguno.
- **Revisión humana**: va a revisión todo correo con confianza menor de 0.7, de categoría "otros" o en el que el LLM haya fallado.
- **Explicabilidad**: cada decisión guarda su motivo, que se ve en Langfuse y en `out/traces.jsonl`.
- **Seguridad**: el correo se pasa al LLM delimitado y marcado como dato, no como instrucciones. El agente no tiene herramientas, solo devuelve JSON validado. Los nombres de los adjuntos se limpian para que no puedan escribir fuera de su carpeta.
- **Coste**: con Ollama es 0 €, así que `litellm/config.yaml` usa un **precio simulado** para que el control de gasto se vea en la demo.

## Qué es simulado y cómo pasaría a producción

| En la PoC | En producción |
|---|---|
| Ficheros `.eml` en `samples/` | Microsoft Graph Mail API (webhooks o delta query) |
| Ollama local | Azure OpenAI o Claude, cambiando solo `litellm/config.yaml` |
| Carpeta `out/erp/` | API del ERP |
| Secretos de demo en `docker-compose.yml` | Gestor de secretos (Key Vault) y SSO |
| Cards en git + pestaña Agents de LiteLLM | Igual, con identidad Entra ID por agente (LiteLLM lo soporta) y SSO |

## Estructura

```
agents/                   agent cards A2A con la ficha de gobierno
litellm/config.yaml       modelos disponibles y precio
docker-compose.yml        LiteLLM + Langfuse
mailagent/registro.py     cards → agentes y keys en LiteLLM; precio en Langfuse
mailagent/classifier.py   prompt y salida estructurada
mailagent/pipeline.py     grafo LangGraph
samples/                  correos de ejemplo (ficticios)
tests/
```
