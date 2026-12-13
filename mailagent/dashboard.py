"""Registro de agentes en HTML: card A2A + gasto real en LiteLLM + decisiones + enlace a las trazas de Langfuse."""
import json
from collections import Counter
from html import escape
from pathlib import Path

from . import registro


def _spend(agent_id: str, keys: dict) -> str:
    if agent_id not in keys:
        return "sin key (no puede usar el LLM)"
    try:
        info = registro.litellm_key_info(keys[agent_id])
        return f"{info['spend']:.4f} € de {info['max_budget']} € (LiteLLM)"
    except Exception:
        return "LiteLLM no disponible"


def build(traces_path: Path, out_path: Path) -> None:
    traces = [json.loads(l) for l in traces_path.read_text(encoding="utf-8").splitlines() if l.strip()] if traces_path.exists() else []
    keys = registro.load_keys()

    cards = []
    for card in registro.load_cards():
        gov = registro.governance(card)
        mine = [t for t in traces if t["agent_id"] == gov["id"]]
        review = sum(t["decision"] == "revision" for t in mine)
        tokens = sum(t.get("input_tokens", 0) + t.get("output_tokens", 0) for t in mine)
        cats = ", ".join(f"{c}: {n}" for c, n in Counter(t["category"] for t in mine).most_common()) or "-"
        fields = "".join(f"<dt>{escape(k.replace('_', ' '))}</dt><dd>{escape(', '.join(v) if isinstance(v, list) else str(v))}</dd>"
                         for k, v in gov.items() if k not in ("id", "estado"))
        skills = ", ".join(s["name"] for s in card["skills"])
        cards.append(f"""<article class="card">
  <header><h2>{escape(card['name'])}</h2><span class="tag {escape(gov['estado'])}">{escape(gov['estado'])}</span></header>
  <p class="desc">{escape(card['description'])}</p>
  <dl><dt>skills</dt><dd>{escape(skills)}</dd><dt>versión</dt><dd>{escape(card['version'])}</dd>{fields}</dl>
  <div class="stats"><b>{len(mine)}</b> procesados · <b>{review}</b> a revisión · <b>{tokens}</b> tokens<br>
  Gasto: <b>{escape(_spend(gov['id'], keys))}</b><br><small>{escape(cats)}</small></div>
</article>""")

    rows = "".join(
        f"<tr><td>{escape(t['ts'])}</td><td>{escape(t['subject'])}</td><td>{escape(t['category'])}</td>"
        f"<td>{t['confidence']:.2f}</td><td class='{escape(t['decision'])}'>{escape(t['decision'])}</td><td>{escape(t['reason'])}</td></tr>"
        for t in reversed(traces[-50:])
    )
    out_path.write_text(f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><title>Registro de agentes</title>
<style>
body{{font-family:system-ui,sans-serif;margin:2rem auto;max-width:1100px;padding:0 1rem;color:#1d1d1f;background:#f6f6f4}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(340px,1fr));gap:1rem}}
.card{{background:#fff;border-radius:10px;padding:1rem 1.2rem;box-shadow:0 1px 3px #0002}}
.card header{{display:flex;justify-content:space-between;align-items:center}} h2{{font-size:1.05rem;margin:0}}
.desc{{font-size:.88rem;color:#444}}
dl{{display:grid;grid-template-columns:auto 1fr;gap:.2rem .8rem;font-size:.85rem}} dt{{color:#666}} dd{{margin:0}}
.tag{{font-size:.75rem;padding:.15rem .5rem;border-radius:99px;background:#e5e5e5}} .tag.aprobado{{background:#d6f5dd;color:#145a24}}
.stats{{border-top:1px solid #eee;padding-top:.6rem;font-size:.9rem}}
table{{width:100%;border-collapse:collapse;background:#fff;font-size:.85rem;margin-top:1rem}} th,td{{text-align:left;padding:.45rem;border-bottom:1px solid #eee;vertical-align:top}}
.revision{{color:#a15c00;font-weight:600}} .erp{{color:#145a24;font-weight:600}}
nav a{{margin-right:1rem}}
</style></head><body>
<h1>Registro de agentes</h1>
<nav><a href="{registro.LANGFUSE_URL}">Trazas en Langfuse ↗</a><a href="{registro.LITELLM_URL}/ui">Gasto y keys en LiteLLM ↗</a></nav>
<p>Cada agente tiene una card A2A con su ficha de gobierno. Solo los aprobados reciben key de LiteLLM: sin key no pueden usar el LLM, y el presupuesto se corta solo.</p>
<section class="grid">{''.join(cards)}</section>
<h2 style="margin-top:2rem">Últimas decisiones (explicabilidad)</h2>
<table><thead><tr><th>Fecha</th><th>Asunto</th><th>Categoría</th><th>Confianza</th><th>Decisión</th><th>Motivo</th></tr></thead><tbody>{rows}</tbody></table>
</body></html>""", encoding="utf-8")
