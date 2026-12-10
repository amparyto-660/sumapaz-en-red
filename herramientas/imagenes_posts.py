"""Dibuja las piezas gráficas con verificación de choques (graficos.Lienzo).

- Carrusel de matrículas 2027: 4 diapositivas de 1080x1350 (vertical de Facebook).
- Portada del Reel de English Day: 1080x1920.
- Tarjetas para compartir por defecto (una por línea) y la portada del sitio.
Si algún texto no cabe o choca con otro elemento, el script se detiene con el motivo.
"""
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from graficos import (Lienzo, paisaje, pieza_vertical, tarjeta_og, hex_rgb, mezclar,  # noqa: E402
                      MUSGO, PAPEL, SUAVE, FLOR, NIEBLA)

cfg = json.loads((RAIZ / "config.json").read_text(encoding="utf-8"))
L = cfg["lineas"]
SALIDA = RAIZ / "static" / "imagenes"
SALIDA.mkdir(parents=True, exist_ok=True)
PIE = "Gimnasio del Campo Juan de la Cruz Varela · #SumapazEnRed"
FAM = L["familias"]["color"]
W, H = 1080, 1350

# 1. Portada del carrusel
pieza_vertical(SALIDA / "matriculas-2027-1.png", W, H, FAM, "Familias · Matrículas 2027", "1 de 4", [
    {"nombre": "saludo", "texto": "Familias de Sumapaz:", "alto": 70, "tam": 52, "peso": "Bold",
     "color": hex_rgb(FAM), "lineas": 1, "despues": 12},
    {"nombre": "titular", "texto": "¡Renovemos la matrícula 2027!", "alto": 330, "tam": 112, "min": 70,
     "lineas": 3, "interlinea": 1.02, "despues": 34},
    {"nombre": "bajada", "texto": "La educación de nuestros niños, niñas y jóvenes continúa en su territorio.",
     "alto": 170, "tam": 46, "peso": "Regular", "lineas": 3, "interlinea": 1.25},
], PIE)

# 2. Documentos
pieza_vertical(SALIDA / "matriculas-2027-2.png", W, H, FAM, "Familias · Matrículas 2027", "2 de 4", [
    {"nombre": "titular", "texto": "¿Qué documentos necesitamos?", "alto": 190, "tam": 80, "min": 56,
     "lineas": 2, "interlinea": 1.04, "despues": 30},
    {"tipo": "lista", "alto": 110, "tam": 42, "items": [
        "Documento de identidad del estudiante", "Certificado de afiliación a salud",
        "Recibo de un servicio público", "Documentos del padre, madre o acudiente"]},
    {"tipo": "recuadro", "nombre": "preescolar", "alto": 150, "tam": 38,
     "texto": "Preescolar: carné de vacunas y control de crecimiento y desarrollo."},
], PIE, frailejones=((0.86, 0.55, 0.9),))

# 3. Paso a paso
pieza_vertical(SALIDA / "matriculas-2027-3.png", W, H, FAM, "Familias · Matrículas 2027", "3 de 4", [
    {"nombre": "titular", "texto": "Paso a paso", "alto": 110, "tam": 92, "min": 60, "lineas": 1, "despues": 44},
    {"tipo": "pasos", "alto": 150, "tam": 46, "items": [
        "Acérquense a la sede del colegio.", "Diligencien y firmen la prematrícula o la renovación.",
        "Actualicen datos de contacto y documentos."]},
], PIE)

# 4. Mensaje
pieza_vertical(SALIDA / "matriculas-2027-4.png", W, H, FAM, "Familias · Matrículas 2027", "4 de 4", [
    {"nombre": "frase1", "texto": "Cada estudiante cuenta.", "alto": 220, "tam": 96, "min": 64, "lineas": 2,
     "interlinea": 1.04, "despues": 10},
    {"nombre": "frase2", "texto": "Cada familia es importante.", "alto": 220, "tam": 96, "min": 64,
     "lineas": 2, "interlinea": 1.04, "color": hex_rgb(FAM), "despues": 40},
    {"nombre": "cierre", "texto": "Juntos seguimos construyendo oportunidades para la educación rural de Sumapaz.",
     "alto": 170, "tam": 44, "peso": "Regular", "lineas": 3, "interlinea": 1.25},
], PIE)

# Portada del Reel (9:16)
APR = hex_rgb(L["aprendemos"]["color"])
RW, RH = 1080, 1920
FONDO_REEL = mezclar(FLOR, PAPEL, .25)
lz = Lienzo(RW, RH, FONDO_REEL)
m = 80
alto_p = 640
lz.img.paste(paisaje(RW, alto_p, hex_rgb(L["agenda"]["color"]), ((0.72, 0.50, 1.7), (0.50, 0.64, 1.1)),
                     arriba=FONDO_REEL),
             (0, RH - alto_p))
lz.reservar("paisaje", (0, RH - alto_p, RW, RH))
lz.pastilla("etiqueta", "Aprendemos · Reel", m, 150, MUSGO, tam=34)
u, _ = lz.texto("título", "English Day", (m, 260, RW - m, 560), 190, 110, "Bold", MUSGO, max_lineas=2,
                interlinea=.98)
u, _ = lz.texto("lema", "From the páramo to the world", (m, u[3] + 24, RW - m, u[3] + 24 + 150), 66, 40,
                "Bold", APR, max_lineas=2, interlinea=1.1)
by = u[3] + 80
burbuja = (m, by, RW - m - 120, by + 190)
lz.draw.rounded_rectangle(burbuja, radius=60, fill=PAPEL)
lz.draw.polygon([(m + 120, by + 185), (m + 96, by + 270), (m + 220, by + 185)], fill=PAPEL)
lz.reservar("burbuja", (m, by, RW - m - 120, by + 270))
lz.texto("saludo", "Hello from Sumapaz!", (m + 50, by + 30, RW - m - 170, by + 160), 76, 44, "Bold", MUSGO,
         vertical="centro", permitir=("burbuja",))
lz.draw.rectangle([0, RH - 110, RW, RH], fill=MUSGO)
lz.reservar("barra", (0, RH - 110, RW, RH), permitir=("paisaje",))
lz.texto("pie", PIE, (m, RH - 110, RW - m, RH), 34, 20, "Bold", PAPEL, alinear="centro", vertical="centro",
         permitir=("paisaje", "barra"))
lz.img.save(SALIDA / "english-day-portada.png", optimize=True)

# Tarjetas por defecto
og = RAIZ / "static" / "og"
og.mkdir(parents=True, exist_ok=True)
firma = cfg.get("firma_corta") or cfg["sitio"]
for clave, l in L.items():
    tarjeta_og(og / f"{clave}.png", l["descripcion"].split(":")[0], "Calendario editorial", l["nombre"],
               l["color"], firma)
tarjeta_og(og / "portada.png", "Calendario editorial del colegio", "Agenda, aprendizajes y vida en el páramo",
           "Sumapaz en Red", L["territorio"]["color"], firma)
print("listo: piezas y tarjetas sin choques")
