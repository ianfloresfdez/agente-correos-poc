"""Clasificador por reglas. Devuelve lo mismo que devolverá el clasificador con LLM,
así se puede cambiar uno por otro sin tocar el resto del pipeline."""
import re
from dataclasses import dataclass

RULES = {
    "factura": ["factura", "invoice", "importe", "iva", "vencimiento", "pago"],
    "pedido": ["pedido", "comanda", "albarán", "albaran", "orden de compra", "entrega"],
    "reclamacion": ["reclamación", "reclamacion", "reclamació", "queja", "queixa", "incidencia", "defectuoso", "devolución"],
    "rrhh": ["currículum", "curriculum", "cv", "candidatura", "vacante", "oferta de empleo"],
}
# Por debajo de este umbral el correo va a revisión humana en vez de al ERP.
THRESHOLD = 0.7


@dataclass
class Classification:
    category: str
    confidence: float
    reason: str  # explicabilidad: por qué se ha decidido esto
    model: str = "rules-v1"
    input_tokens: int = 0
    output_tokens: int = 0


def classify(subject: str, body: str, attachment_names: list[str]) -> Classification:
    text = " ".join([subject, body, *attachment_names]).lower()
    hits = {cat: [w for w in words if re.search(rf"\b{re.escape(w)}\b", text)] for cat, words in RULES.items()}
    total = sum(len(h) for h in hits.values())
    if total == 0:
        return Classification("otros", 0.0, "No se ha reconocido ninguna palabra clave")
    best = max(hits, key=lambda c: len(hits[c]))
    # shortcut: confianza heurística (cuota de aciertos, penalizada si hay solo 1); el LLM dará la suya.
    confidence = round(len(hits[best]) / total * min(1, len(hits[best]) / 2), 2)
    return Classification(best, confidence, "Palabras clave: " + ", ".join(hits[best]))
