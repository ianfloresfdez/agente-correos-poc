import argparse
import sys
from pathlib import Path

from . import dashboard, pipeline

p = argparse.ArgumentParser(description="PoC agente de correos -> ERP")
p.add_argument("--input", type=Path, default=Path("samples"))
p.add_argument("--out", type=Path, default=Path("out"))
args = p.parse_args()
sys.stdout.reconfigure(encoding="utf-8")  # consola de Windows

traces = pipeline.process(args.input, args.out)
for t in traces:
    print(f"{t['decision']:9} {t['category']:12} {t['confidence']:.2f}  {t['subject']}")
dashboard.build(Path("registry/agents.json"), args.out / "traces.jsonl", args.out / "dashboard.html")
print(f"\n{len(traces)} correos procesados. Dashboard: {args.out / 'dashboard.html'}")
