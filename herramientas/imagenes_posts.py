"""Dibuja las piezas gráficas de las dos publicaciones detalladas.

- Carrusel de matrículas 2027 (4 diapositivas de 1080x1350, formato vertical de Facebook).
- Portada del Reel de English Day (1080x1920).
"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from PIL import Image, ImageDraw  # noqa: E402
from graficos import (CREMA, TINTA, BLANCO, hex_rgb, mezclar, fuente, envolver, montanas,  # noqa: E402
                      frailejon, etiqueta)

SALIDA = RAIZ / "static" / "imagenes"
SALIDA.mkdir(parents=True, exist_ok=True)
NARANJA, VERDE, AZUL, AMARILLO = hex_rgb("#e8661c"), hex_rgb("#2e7d32"), hex_rgb("#1d5fa8"), hex_rgb("#f2b705")
PIE = "Gimnasio del Campo Juan de la Cruz Varela · #SumapazEnRed"


def base(w=1080, h=1350, n=None, total=4):
    img = Image.new("RGB", (w, h), CREMA)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w, 150], fill=NARANJA)
    etiqueta(d, 70, 50, "FAMILIAS · MATRÍCULAS 2027", mezclar(NARANJA, TINTA, 0.35), tam=30)
    if n:
        f = fuente(30, "Bold")
        t = f"{n}/{total}"
        d.text((w - 70 - d.textlength(t, font=f), 58), t, font=f, fill=BLANCO)
    montanas(img, h - 70, VERDE, capas=3, alto=230)
    d = ImageDraw.Draw(img)
    d.rectangle([0, h - 80, w, h], fill=mezclar(VERDE, TINTA, 0.4))
    f = fuente(26, "SemiBold")
    d.text(((w - d.textlength(PIE, font=f)) / 2, h - 58), PIE, font=f, fill=BLANCO)
    return img, d


def escribir(d, x, y, texto, tam, peso="ExtraBold", color=TINTA, ancho=940, interlinea=1.18):
    f = fuente(tam, peso)
    for ln in envolver(d, texto, f, ancho):
        d.text((x, y), ln, font=f, fill=color)
        y += int(tam * interlinea)
    return y


# 1. Portada
img, d = base(n=1)
y = escribir(d, 70, 240, "Familias de Sumapaz:", 52, "Bold", mezclar(NARANJA, TINTA, 0.2))
y = escribir(d, 70, y + 10, "¡Renovemos la matrícula 2027!", 104, "Black", TINTA, 900, 1.08)
y = escribir(d, 70, y + 30, "La educación de nuestros niños, niñas y jóvenes continúa en su territorio.",
             42, "Medium", TINTA, 900, 1.3)
frailejon(d, 850, 860, 1.6)
frailejon(d, 720, 930, 1.05)
img.save(SALIDA / "matriculas-2027-1.png", optimize=True)

# 2. Documentos
img, d = base(n=2)
y = escribir(d, 70, 230, "¿Qué documentos necesitamos?", 74, "Black")
items = ["Documento de identidad del estudiante", "Certificado de afiliación a salud",
         "Recibo de un servicio público", "Documentos del padre, madre o acudiente"]
y += 30
for it in items:
    d.ellipse([70, y + 4, 122, y + 56], fill=VERDE)
    d.line([(83, y + 31), (94, y + 43), (111, y + 19)], fill=BLANCO, width=7)
    y = escribir(d, 150, y + 2, it, 44, "SemiBold", TINTA, 840, 1.2) + 26
d.rounded_rectangle([70, y + 10, 1010, y + 170], radius=28, fill=mezclar(AMARILLO, CREMA, 0.55))
escribir(d, 105, y + 38, "Preescolar: carné de vacunas y control de crecimiento y desarrollo.", 38, "Bold",
         TINTA, 870, 1.25)
img.save(SALIDA / "matriculas-2027-2.png", optimize=True)

# 3. Paso a paso
img, d = base(n=3)
y = escribir(d, 70, 230, "Paso a paso", 84, "Black")
pasos = ["Acérquense a la sede del colegio.", "Diligencien y firmen la prematrícula o la renovación.",
         "Actualicen datos de contacto y documentos."]
y += 40
for i, p in enumerate(pasos, 1):
    d.ellipse([70, y, 160, y + 90], fill=NARANJA)
    f = fuente(54, "Black")
    d.text((115 - d.textlength(str(i), font=f) / 2, y + 14), str(i), font=f, fill=BLANCO)
    y = max(escribir(d, 190, y + 12, p, 46, "SemiBold", TINTA, 820, 1.2), y + 100) + 40
img.save(SALIDA / "matriculas-2027-3.png", optimize=True)

# 4. Mensaje
img, d = base(n=4)
y = escribir(d, 70, 300, "Cada estudiante cuenta.", 88, "Black", TINTA, 940, 1.1)
y = escribir(d, 70, y + 10, "Cada familia es importante.", 88, "Black", NARANJA, 940, 1.1)
escribir(d, 70, y + 50, "Juntos seguimos construyendo oportunidades para la educación rural de Sumapaz.",
         44, "Medium", TINTA, 680, 1.3)
frailejon(d, 900, 1000, 1.3)
img.save(SALIDA / "matriculas-2027-4.png", optimize=True)

# Portada del Reel de English Day
W, H = 1080, 1920
img = Image.new("RGB", (W, H), AMARILLO)
montanas(img, H - 120, AZUL, capas=3, alto=520)
d = ImageDraw.Draw(img)
frailejon(d, 860, 1330, 2.0)
frailejon(d, 690, 1430, 1.3)
etiqueta(d, 80, 170, "APRENDEMOS · REEL", TINTA, tam=34)
y = escribir(d, 80, 300, "English Day", 150, "Black", TINTA, 940, 1.0)
y = escribir(d, 80, y + 20, "From the páramo to the world", 60, "Bold", mezclar(AZUL, TINTA, 0.3), 920, 1.15)
# globo de diálogo
bx, by = 80, y + 90
d.rounded_rectangle([bx, by, bx + 640, by + 170], radius=50, fill=BLANCO)
d.polygon([(bx + 120, by + 165), (bx + 90, by + 250), (bx + 210, by + 165)], fill=BLANCO)
f = fuente(64, "ExtraBold")
d.text((bx + 46, by + 48), "Hello from", font=f, fill=TINTA)
d.text((bx + 46 + d.textlength("Hello from ", font=f), by + 48), "Sumapaz!", font=f, fill=hex_rgb("#e8661c"))
d.rectangle([0, H - 120, W, H], fill=TINTA)
f = fuente(32, "SemiBold")
d.text(((W - d.textlength(PIE, font=f)) / 2, H - 80), PIE, font=f, fill=BLANCO)
img.save(SALIDA / "english-day-portada.png", optimize=True)
# Tarjetas por defecto (sin Pillow en el servidor) y portada del sitio
import json  # noqa: E402
from graficos import tarjeta_og  # noqa: E402
cfg = json.loads((RAIZ / "config.json").read_text(encoding="utf-8"))
og = RAIZ / "static" / "og"
og.mkdir(parents=True, exist_ok=True)
firma = f"{cfg['sitio']} · {cfg['institucion'].replace(' IED', '')}"
for clave, l in cfg["lineas"].items():
    tarjeta_og(og / f"{clave}.png", l["descripcion"].split(":")[0], "Calendario editorial", l["nombre"], l["color"], firma)
tarjeta_og(og / "portada.png", "Calendario editorial: la escuela que informa, comparte y transforma",
           cfg["institucion"].replace(" IED", "") + " · Sumapaz", "Agenda escolar", "#2e7d32", firma)
print("listo")
