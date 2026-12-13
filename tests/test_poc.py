import json
import tempfile
import unittest
from email.message import EmailMessage
from pathlib import Path

from mailagent.classifier import classify
from mailagent.pipeline import process

SAMPLES = Path(__file__).parent.parent / "samples"


class ClassifierTest(unittest.TestCase):
    def test_clear_invoice(self):
        r = classify("Factura F-1", "Importe con IVA, vencimiento 30 días", [])
        self.assertEqual((r.category, r.confidence), ("factura", 1.0))

    def test_unknown_goes_to_otros(self):
        self.assertEqual(classify("Hola", "Qué tal", []).category, "otros")


class PipelineTest(unittest.TestCase):
    def test_samples_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            traces = process(SAMPLES, out)
            got = {t["subject"]: (t["category"], t["decision"]) for t in traces}
            self.assertEqual(got["Factura F-2026-118"], ("factura", "erp"))
            self.assertEqual(got["Nova comanda 4471"], ("pedido", "erp"))
            self.assertEqual(got["Novedades de diciembre"][1], "revision")
            self.assertEqual(got["Duda sobre el pedido 4471"][1], "revision")
            self.assertEqual(len((out / "traces.jsonl").read_text(encoding="utf-8").splitlines()), 6)
            # segunda pasada: no duplica nada en el ERP
            self.assertEqual(process(SAMPLES, out), [])

    def test_attachment_name_cannot_escape_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            inbox, out = Path(tmp, "in"), Path(tmp, "out")
            inbox.mkdir()
            m = EmailMessage()
            m["Subject"] = "Factura con importe e IVA"
            m.set_content("factura")
            m.add_attachment(b"x", maintype="application", subtype="octet-stream", filename="../../evil.txt")
            (inbox / "a.eml").write_bytes(bytes(m))
            process(inbox, out)
            self.assertFalse(Path(tmp, "evil.txt").exists())
            self.assertEqual(len(list(out.rglob("evil.txt"))), 1)
            json.loads((out / "traces.jsonl").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
