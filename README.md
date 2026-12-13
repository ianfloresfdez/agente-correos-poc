# Agente de correos → ERP, con gobierno de agentes

Prueba de concepto de un agente de IA que **lee los correos de un buzón, los clasifica y sube cada correo con sus adjuntos al ERP**. Lo importante no es solo el agente, sino **la plataforma que lo controla**: quién es cada agente, qué puede hacer, cuánto gasta, por qué decide lo que decide y cómo se para si algo va mal.

Todo funciona en local, con herramientas open source y un modelo de IA gratuito.

## Cómo funciona

```
 1. ALTA            2. TRABAJO                          3. CONTROL
 ─────────          ──────────                          ──────────
 Ficha del    ──►   Correo ──► IA clasifica ──► ¿Seguro?  Gasto por agente  (LiteLLM)
 agente             y explica por qué            │  sí ──► ERP   Traza de cada paso (Langfuse)
 (aprobada)                                      │  no ──► Revisión humana
     │                                                         Presupuesto que se corta solo
     └──► Catálogo de agentes + llave con presupuesto          Kill switch: parar al instante
```

**1. Alta del agente.** Cada agente tiene una **ficha** (`agents/*.json`): qué hace, quién es el responsable, a qué datos accede, su nivel de riesgo y su presupuesto. La ficha usa el estándar abierto A2A. Al registrarla, el agente aparece en el **catálogo de agentes** (pestaña *Agents* de LiteLLM). Solo si está **aprobada** recibe una **llave** para usar la IA, con su presupuesto. Un agente sin aprobar sale en el catálogo, pero no puede hacer nada.

**2. Trabajo.** Por cada correo, el agente lo lee, la IA lo clasifica (factura, pedido, reclamación, RRHH u otros) y **explica el motivo**:
- Si está seguro, el correo y sus adjuntos van al **ERP**, en la carpeta de su categoría.
- Si duda, si es "otros" o si algo falla, va a una **bandeja de revisión humana**. Nunca se pierde un correo.

**3. Control.**
- **Gasto**: cada llamada a la IA pasa por un gateway (LiteLLM) que apunta el gasto en la cuenta del agente. Si agota su presupuesto, el gateway le corta el acceso solo.
- **Trazas**: cada ejecución queda registrada paso a paso en Langfuse, con qué entró, qué decidió, por qué, cuánto tardó y cuánto costó.
- **Kill switch**: un botón en la ficha del agente lo detiene al instante. El agente deja de procesar y los correos pendientes se quedan intactos en el buzón. Se reactiva con un comando.

## Qué cubre de la plataforma de gobierno

| Necesidad | Cómo se resuelve |
|---|---|
| **Inventario** | Catálogo con la ficha de cada agente, activo o planificado |
| **Trazabilidad** | Cada correo es una traza en Langfuse, ligada a su agente |
| **Observabilidad** | Tiempos, errores y volumen por agente (Langfuse y LiteLLM) |
| **Explicabilidad** | La IA justifica cada decisión y el motivo se guarda |
| **Control del gasto** | Presupuesto por agente que se corta automáticamente |
| **Seguridad** | Sin aprobación no hay llave; kill switch; el correo se trata como dato, nunca como instrucciones |
| **Supervisión humana** | Los casos dudosos siempre los revisa una persona |

## Probarlo

Requisitos: Docker Desktop, Ollama con el modelo `gemma4:12b` y Python 3.10 o superior.

```powershell
docker compose up -d
python -m venv .venv; .\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python -m mailagent.registro                              # alta de los agentes
.\.venv\Scripts\python -m mailagent                                       # procesar los correos de samples/
.\.venv\Scripts\python -m mailagent.registro kill agente-correos-erp      # parar el agente
.\.venv\Scripts\python -m mailagent.registro reactivar agente-correos-erp # volver a activarlo
```

| Dónde mirar | Qué se ve | Acceso de demo |
|---|---|---|
| http://localhost:4000/ui → *Agentic → Agents* | Catálogo, fichas, gasto, kill switch | `admin` / `admin` |
| http://localhost:3100 | Trazas de cada correo y motivo de cada decisión | `admin@demo.local` / `admin1234` |
| Carpeta `out/` | El "ERP" (`erp/`) y la bandeja de revisión (`revision/`) | |

**Qué es de demo:** los correos son ficheros de ejemplo (en real, Microsoft Graph). El ERP es una carpeta (en real, su API). El coste es simulado, porque el modelo local es gratis. Las contraseñas son de prueba.

## Otras propuestas

- **Todo Microsoft**: Azure AI Foundry para los agentes, Entra Agent ID para su identidad, Microsoft Agent 365 como catálogo y Azure API Management como gateway de gasto. Encaja con el ecosistema de la empresa y tiene soporte oficial, a cambio de licencias, dependencia del proveedor y productos aún muy nuevos.
- **Power Automate (RPA low-code)**: el flujo de correo a ERP se monta muy rápido con sus conectores de Outlook. Sirve para un primer piloto, pero da menos control sobre trazas, coste y versiones, y la IA de AI Builder consume créditos.
- **Mixto**: mantener LiteLLM y Langfuse como capa de gobierno independiente del proveedor, y usar modelos de Azure (Azure OpenAI o Claude en Foundry). Es el paso natural desde esta PoC: solo cambia `litellm/config.yaml`.
- **Catálogo a escala**: con decenas de agentes y equipos, publicar las mismas fichas en un portal como Backstage, o en el AI Hub de LiteLLM.
- **Cumplimiento (EU AI Act)**: si hacen falta evaluación de riesgos y auditorías formales, sumar una plataforma de gobierno de IA (Credo AI, IBM watsonx.governance…).
- **Siguientes pasos de esta PoC**: conectar el buzón real con Microsoft Graph, medir la calidad de la clasificación con un conjunto de correos etiquetados en Langfuse, llevar la revisión humana a Teams y dar a cada agente su propia identidad de Entra ID (LiteLLM ya lo soporta).
