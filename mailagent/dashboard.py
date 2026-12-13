"""Genera un HTML estático con el registro de agentes y las trazas: el "sitio donde se ven todos los agentes"."""
import json
from collections import Counter
from html import escape
from pathlib import Path


def build(registry_path: Path, traces_path: Path, out_path: Path) -> None:
    agents = json.loads(registry_path.read_text(encoding="utf-8"))
    traces = [json.loads(l) for l in traces_path.read_text(encoding="utf-8").splitlines() if l.strip()] if traces_path.exists() else []

    cards = []
    for a in agents:
        mine = [t for t in traces if t["agent_id"] == a["id"]]
        review = sum(t["decision"] == "revision" for t in mine)
        cost = sum(t["cost_eur"] for t in mine)
        cats = ", ".join(f"{c}: {n}" for c, n in Counter(t["category"] for t in mine).most_common()) or "-"
        fields = "".join(f"<dt>{escape(k)}</dt><dd>{escape(str(v))}</dd>" for k, v in a.items() if k not in ("id", "nombre", "estado"))
        cards.append(f"""<article class="card">
  <header><h2>{escape(a['nombre'])}</h2><span class="tag {escape(a['estado'])}">{escape(a['estado'])}</span></header>
  <dl>{fields}</dl>
  <div class="stats"><b>{len(mine)}</b> procesados · <b>{review}</b> a revisión · <b>{cost:.2f} €</b> / {escape(str(a.get('presupuesto_mensual_eur', '-')))} €<br><small>{escape(cats)}</small></div>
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
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:1rem}}
.card{{background:#fff;border-radius:10px;padding:1rem 1.2rem;box-shadow:0 1px 3px #0002}}
.card header{{display:flex;justify-content:space-between;align-items:center}} h2{{font-size:1.05rem;margin:0}}
dl{{display:grid;grid-template-columns:auto 1fr;gap:.2rem .8rem;font-size:.85rem}} dt{{color:#666}} dd{{margin:0}}
.tag{{font-size:.75rem;padding:.15rem .5rem;border-radius:99px;background:#e5e5e5}} .tag.activo{{background:#d6f5dd;color:#145a24}}
.stats{{border-top:1px solid #eee;padding-top:.6rem;font-size:.9rem}}
table{{width:100%;border-collapse:collapse;background:#fff;font-size:.85rem;margin-top:1rem}} th,td{{text-align:left;padding:.45rem;border-bottom:1px solid #eee}}
.revision{{color:#a15c00;font-weight:600}} .erp{{color:#145a24;font-weight:600}}
</style></head><body>
<h1>Registro de agentes</h1>
<p>Ficha de cada agente (responsable, datos, riesgo, presupuesto) y su actividad real a partir de las trazas.</p>
<section class="grid">{''.join(cards)}</section>
<h2 style="margin-top:2rem">Últimas ejecuciones (trazabilidad y explicabilidad)</h2>
<table><thead><tr><th>Fecha</th><th>Asunto</th><th>Categoría</th><th>Confianza</th><th>Decisión</th><th>Motivo</th></tr></thead><tbody>{rows}</tbody></table>
</body></html>""", encoding="utf-8")
