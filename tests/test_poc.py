"""Tests sin Docker ni LLM: el clasificador se sustituye por uno falso."""
import tempfile
import unittest
from email.message import EmailMessage
from pathlib import Path
from unittest.mock import patch

import httpx
import openai

from mailagent import pipeline, registro
from mailagent.classifier import Classification

SAMPLES = Path(__file__).parent.parent / "samples"
FAKE = {
    "Factura F-2026-118": ("factura", 0.95),
    "Nova comanda 4471": ("pedido", 0.9),
    "Reclamación producto defectuoso": ("reclamacion", 0.9),
    "Candidatura vacante analista": ("rrhh", 0.9),
    "Novedades de diciembre": ("otros", 1.0),
    "Duda sobre el pedido 4471": ("factura", 0.6),
}


def fake_classify(subject, body, attachments, api_key, config=None):
    cat, conf = FAKE.get(subject, ("factura", 0.9))
    return Classification(category=cat, confidence=conf, reason="test"), {"input_tokens": 10, "output_tokens": 5}


@patch.object(pipeline, "agent_key", lambda agent_id: "sk-test")
@patch.object(pipeline.classifier, "classify", fake_classify)
class PipelineTest(unittest.TestCase):
    def test_samples_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            got = {t["subject"]: t["decision"] for t in pipeline.process(SAMPLES, out)}
            self.assertEqual(got["Factura F-2026-118"], "erp")
            self.assertEqual(got["Novedades de diciembre"], "revision")  # "otros" siempre a revisión
            self.assertEqual(got["Duda sobre el pedido 4471"], "revision")  # confianza baja
            self.assertTrue((out / "erp" / "factura").is_dir())
            self.assertEqual(pipeline.process(SAMPLES, out), [])  # segunda pasada: no duplica

    def test_llm_error_goes_to_review(self):
        def boom(*a, **k):
            raise RuntimeError("Budget has been exceeded")
        with tempfile.TemporaryDirectory() as tmp, patch.object(pipeline.classifier, "classify", boom):
            traces = pipeline.process(SAMPLES, Path(tmp))
            self.assertTrue(all(t["decision"] == "revision" for t in traces))
            self.assertIn("Budget", traces[0]["reason"])

    def test_kill_switch_stops_agent(self):
        def blocked(*a, **k):
            resp = httpx.Response(401, request=httpx.Request("POST", "http://x"))
            raise openai.AuthenticationError("Key is blocked", response=resp, body=None)
        with tempfile.TemporaryDirectory() as tmp, patch.object(pipeline.classifier, "classify", blocked):
            self.assertEqual(pipeline.process(SAMPLES, Path(tmp)), [])
            self.assertFalse(any(Path(tmp).glob("erp/*")) or any(Path(tmp).glob("revision/*")))  # nada tocado

    def test_attachment_name_cannot_escape_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            inbox, out = Path(tmp, "in"), Path(tmp, "out")
            inbox.mkdir()
            m = EmailMessage()
            m["Subject"] = "Factura con importe"
            m.set_content("factura")
            m.add_attachment(b"x", maintype="application", subtype="octet-stream", filename="../../evil.txt")
            (inbox / "a.eml").write_bytes(bytes(m))
            pipeline.process(inbox, out)
            self.assertFalse(Path(tmp, "evil.txt").exists())
            self.assertEqual(len(list(out.rglob("evil.txt"))), 1)


class RegistryTest(unittest.TestCase):
    def test_unregistered_agent_has_no_key(self):
        with patch.object(registro, "load_keys", lambda: {}):
            with self.assertRaises(PermissionError):
                registro.agent_key("agente-inventado")

    def test_cards_are_valid(self):
        for card in registro.load_cards():
            for field in ("protocolVersion", "name", "description", "url", "version", "skills", "capabilities"):
                self.assertIn(field, card)
            gov = registro.governance(card)
            for field in ("id", "estado", "responsable", "modelos_permitidos", "riesgo_eu_ai_act", "presupuesto_mensual_eur"):
                self.assertIn(field, gov, f"{card['name']}: falta {field}")


if __name__ == "__main__":
    unittest.main()
