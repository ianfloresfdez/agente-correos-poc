# PoC: agente de correos → ERP con capa de gobierno

Prueba de concepto de un agente que **lee correos, los clasifica y sube el correo con sus adjuntos a un ERP**, dentro de una **plataforma de gobierno de agentes** (registro, trazabilidad, explicabilidad, control de gasto).

Coste: 0 €. Solo Python estándar (3.10+), sin dependencias ni cuentas.

## Probarlo

```powershell
python samples/make_samples.py   # genera 6 correos .eml de ejemplo
python -m mailagent              # procesa y genera out/dashboard.html
python -m unittest -v            # tests
```

Abre `out/dashboard.html` para ver el registro de agentes y las trazas.

## Qué hace

```
Correo (.eml)  →  Clasificador  →  confianza ≥ 0.7 ?  →  sí: ERP (out/erp/<categoría>/)
                     │                                   no: revisión humana (out/revision/)
                     └──────── traza de cada decisión ──→  out/traces.jsonl  →  dashboard
```

- **Clasificación con motivo**: cada decisión guarda la categoría, la confianza y el motivo (explicabilidad).
- **Revisión humana**: si la confianza es baja, el correo no va al ERP.
- **Idempotencia**: si un correo ya se ha procesado, no se vuelve a subir.
- **Trazas**: agente, ejecución, modelo, tokens, coste y duración de cada correo.
- **Registro de agentes** (`registry/agents.json`): una ficha por agente con su responsable, propósito, datos, riesgo, supervisión y presupuesto.
- **Seguridad básica**: los nombres de los adjuntos vienen del remitente y se limpian para que no puedan escribir fuera de su carpeta.

## Qué es simulado y cómo pasaría a producción

| En la PoC | En producción (ecosistema Microsoft) |
|---|---|
| Ficheros `.eml` en `samples/` | **Microsoft Graph** Mail API (webhooks o delta query), app de Entra ID con `Mail.Read` limitada al buzón |
| Clasificador por palabras clave (`rules-v1`) | LLM (Azure OpenAI o Claude en **Azure AI Foundry**) con salida JSON: categoría, confianza y motivo |
| Carpeta `out/erp/` | API del ERP |
| `traces.jsonl` | **OpenTelemetry** → Foundry observability / Application Insights |
| `cost_eur = 0` | Tokens medidos en **Azure API Management** (AI gateway), con presupuesto por agente |
| `registry/agents.json` + dashboard HTML | **Entra Agent ID** + **Microsoft Agent 365** como registro oficial; Power BI para coste y uso |

Para cambiar el clasificador basta con sustituir `classify()` en `mailagent/classifier.py`: devuelve el mismo objeto `Classification`.

## Estructura

```
mailagent/classifier.py   clasificación (sustituible por LLM)
mailagent/pipeline.py     leer → clasificar → ERP/revisión → traza
mailagent/dashboard.py    registro de agentes + trazas en HTML
registry/agents.json      fichas de los agentes
samples/                  correos de ejemplo (ficticios)
tests/                    tests
```
