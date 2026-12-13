"""Genera correos .eml ficticios para la demo. Uso: python samples/make_samples.py"""
from email.message import EmailMessage
from pathlib import Path

HERE = Path(__file__).parent
SAMPLES = [
    ("01_factura.eml", "facturacion@proveedor-demo.es", "Factura F-2026-118",
     "Adjuntamos la factura F-2026-118. Importe: 1.240,00 € IVA incluido. Vencimiento: 30 días.",
     [("factura_F-2026-118.pdf", b"%PDF-1.4 demo")]),
    ("02_comanda.eml", "compres@client-demo.cat", "Nova comanda 4471",
     "Bon dia, us enviem la comanda 4471. Entrega prevista la setmana vinent. Pedido adjunto.",
     [("comanda_4471.xlsx", b"demo")]),
    ("03_reclamacion.eml", "cliente@correo-demo.es", "Reclamación producto defectuoso",
     "Abro una reclamación: el producto llegó defectuoso y solicito la devolución.",
     [("foto.jpg", b"demo")]),
    ("04_candidatura.eml", "candidata@correo-demo.es", "Candidatura vacante analista",
     "Os envío mi currículum para la vacante publicada.",
     [("cv.pdf", b"%PDF-1.4 demo")]),
    ("05_newsletter.eml", "news@marketing-demo.com", "Novedades de diciembre",
     "Descubre nuestras novedades de este mes.", []),
    ("06_ambiguo.eml", "admin@cliente2-demo.es", "Duda sobre el pedido 4471",
     "No cuadra la factura del pedido 4471, ¿podéis revisar el importe?", []),
]

for name, sender, subject, body, attachments in SAMPLES:
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = sender, "buzon@empresa-demo.es", subject
    m["Message-ID"] = f"<{name}@demo>"
    m.set_content(body)
    for fname, data in attachments:
        m.add_attachment(data, maintype="application", subtype="octet-stream", filename=fname)
    (HERE / name).write_bytes(bytes(m))
print(f"{len(SAMPLES)} correos generados en {HERE}")
