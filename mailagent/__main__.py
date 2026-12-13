import argparse
import os
import sys
from pathlib import Path

from . import dashboard, pipeline, registro

p = argparse.ArgumentParser(description="PoC agente de correos -> ERP")
p.add_argument("--input", type=Path, default=Path("samples"))
p.add_argument("--out", type=Path, default=Path("out"))
args = p.parse_args()
sys.stdout.reconfigure(encoding="utf-8")  # consola de Windows

os.environ.setdefault("LANGFUSE_BASE_URL", registro.LANGFUSE_URL)
os.environ.setdefault("LANGFUSE_PUBLIC_KEY", registro.LANGFUSE_KEYS[0])
os.environ.setdefault("LANGFUSE_SECRET_KEY", registro.LANGFUSE_KEYS[1])
from langfuse import get_client  # noqa: E402  (lee las variables de entorno al importarse)
from langfuse.langchain import CallbackHandler  # noqa: E402

traces = pipeline.process(args.input, args.out, callbacks=[CallbackHandler()])
get_client().flush()
for t in traces:
    print(f"{t['decision']:9} {t['category']:12} {t['confidence']:.2f}  {t['subject']}")
dashboard.build(args.out / "traces.jsonl", args.out / "dashboard.html")
print(f"\n{len(traces)} correos procesados. Dashboard: {args.out / 'dashboard.html'} · Trazas: {registro.LANGFUSE_URL}")
