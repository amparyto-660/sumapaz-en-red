"""Piezas gráficas de «Sumapaz en Red» (requiere Pillow).

Todo el texto se coloca con `Lienzo.texto()`, que:
  * ajusta el tamaño para que el texto quepa en su caja (ancho y número de líneas),
  * registra la caja ocupada y lanza `Choque` si se sale del lienzo, de su caja
    o se superpone con otro elemento ya colocado (texto o ilustración).
Así ninguna imagen puede publicarse con textos encimados o por fuera de su contenedor.
"""
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parent
FUENTES = {
    "Regular": RAIZ / "static" / "fuentes" / "AtkinsonHyperlegible-Regular.ttf",
    "Bold": RAIZ / "static" / "fuentes" / "AtkinsonHyperlegible-Bold.ttf",
}

NIEBLA = (238, 242, 240)
PAPEL = (255, 255, 255)
MUSGO = (30, 58, 44)
SUAVE = (74, 90, 81)
FLOR = (233, 182, 43)        # flor del frailejón
HOJA = (163, 181, 150)       # hoja plateada del frailejón
TALLO = (104, 92, 76)
MARGEN = 60                  # zona segura para redes sociales


class Choque(Exception):
    """Un elemento se sale de su caja o se superpone con otro."""


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mezclar(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


_cache = {}


def fuente(tam, peso="Bold"):
    clave = (tam, peso)
    if clave not in _cache:
        _cache[clave] = ImageFont.truetype(str(FUENTES[peso]), tam)
    return _cache[clave]


def _envolver(draw, texto, f, ancho):
    lineas = []
    for parrafo in texto.split("\n"):
        actual = ""
        for palabra in parrafo.split():
            prueba = f"{actual} {palabra}".strip()
            if draw.textlength(prueba, font=f) <= ancho:
                actual = prueba
            else:
                if actual:
                    lineas.append(actual)
                actual = palabra
        lineas.append(actual)
    return lineas


def _cortar(draw, linea, f, ancho):
    while linea and draw.textlength(linea + "…", font=f) > ancho:
        linea = linea[:-1].rstrip()
    return linea.rstrip(" ,.;:·") + "…"


def _cruzan(a, b):
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


class Lienzo:
    def __init__(self, w, h, fondo=NIEBLA):
        self.img = Image.new("RGB", (w, h), fondo)
        self.draw = ImageDraw.Draw(self.img)
        self.w, self.h = w, h
        self.ocupado = []  # (nombre, caja)

    # -- registro de cajas
    def reservar(self, nombre, caja, permitir=()):
        x0, y0, x1, y1 = caja
        if x0 < 0 or y0 < 0 or x1 > self.w or y1 > self.h:
            raise Choque(f"«{nombre}» se sale del lienzo: {caja}")
        for otro, c in self.ocupado:
            if otro not in permitir and _cruzan(caja, c):
                raise Choque(f"«{nombre}» se superpone con «{otro}»")
        self.ocupado.append((nombre, caja))
        return caja

    # -- texto que siempre cabe en su caja
    def texto(self, nombre, texto, caja, tam_max, tam_min=18, peso="Bold", color=MUSGO,
              max_lineas=1, interlinea=1.12, alinear="izq", vertical="arriba", permitir=()):
        x0, y0, x1, y1 = caja
        ancho, alto = x1 - x0, y1 - y0
        elegido = None
        for tam in range(tam_max, tam_min - 1, -1):
            f = fuente(tam, peso)
            lineas = _envolver(self.draw, texto, f, ancho)
            paso = round(tam * interlinea)
            asc, desc = f.getmetrics()
            if len(lineas) <= max_lineas and paso * (len(lineas) - 1) + asc + desc <= alto:
                elegido = (f, lineas, paso)
                break
        if not elegido:  # al mínimo: corta con puntos suspensivos sin salirse
            f = fuente(tam_min, peso)
            paso = round(tam_min * interlinea)
            asc, desc = f.getmetrics()
            cabe = max(1, min(max_lineas, (alto - asc - desc) // paso + 1))
            lineas = _envolver(self.draw, texto, f, ancho)
            if len(lineas) > cabe:
                lineas = lineas[:cabe]
                lineas[-1] = _cortar(self.draw, lineas[-1], f, ancho)
            elegido = (f, lineas, paso)
        f, lineas, paso = elegido
        asc, desc = f.getmetrics()
        total = paso * (len(lineas) - 1) + asc + desc
        y = y0 if vertical == "arriba" else (y1 - total if vertical == "abajo" else y0 + (alto - total) // 2)
        usada = [x1, y, x0, y]
        for ln in lineas:
            w = self.draw.textlength(ln, font=f)
            x = x0 if alinear == "izq" else (x1 - w if alinear == "der" else x0 + (ancho - w) / 2)
            self.draw.text((x, y), ln, font=f, fill=color)
            bb = self.draw.textbbox((x, y), ln, font=f)
            usada = [min(usada[0], bb[0]), min(usada[1], bb[1]), max(usada[2], bb[2]), max(usada[3], bb[3])]
            y += paso
        usada = tuple(round(v) for v in usada)
        if usada[0] < x0 - 4 or usada[2] > x1 + 4 or usada[1] < y0 - 4 or usada[3] > y1 + 4:
            raise Choque(f"«{nombre}» no cabe en su caja: {usada} vs {caja}")
        self.reservar(nombre, usada, permitir)
        return usada, f.size

    def pastilla(self, nombre, texto, x, y, fondo, color=PAPEL, tam=26, permitir=()):
        f = fuente(tam, "Bold")
        ancho = self.draw.textlength(texto, font=f)
        alto = tam + 20
        caja = (x, y, round(x + ancho + 40), y + alto)
        self.draw.rounded_rectangle(caja, radius=alto // 2, fill=fondo)
        self.draw.ellipse((x + 14, y + alto // 2 - 6, x + 26, y + alto // 2 + 6), fill=FLOR)
        self.draw.text((x + 32, y + 8), texto, font=f, fill=color)
        return self.reservar(nombre, caja, permitir)


# --------------------------------------------------------------------------- ilustración

def frailejon(draw, x, y, t=1.0):
    """Frailejón: tallo con hojas secas, roseta plateada y capítulos amarillos.
    (x, y) es la base de la roseta; devuelve la caja que ocupa."""
    draw.rounded_rectangle([x - 16 * t, y, x + 16 * t, y + 130 * t], radius=8 * t, fill=TALLO)
    for k in range(6):
        yy = y + (14 + k * 20) * t
        draw.line([(x - 15 * t, yy), (x + 15 * t, yy + 7 * t)], fill=mezclar(TALLO, (50, 42, 34), .4),
                  width=max(1, int(3 * t)))
    for dx, alto in ((-26, 80), (4, 98), (30, 70)):
        tx, ty = x + dx * t, y - alto * t
        draw.line([(x + dx * .4 * t, y - 18 * t), (tx, ty)], fill=(116, 136, 88), width=max(1, int(3 * t)))
        draw.ellipse([tx - 9 * t, ty - 9 * t, tx + 9 * t, ty + 9 * t], fill=FLOR)
    for ang in range(-75, 76, 15):
        a = math.radians(ang - 90)
        largo, ancho = (60 - abs(ang) * .18) * t, 9 * t
        ux, uy, px, py = math.cos(a), math.sin(a), -math.sin(a), math.cos(a)
        bx, by = x, y + 6 * t
        pts = [(bx, by), (bx + ux * largo * .35 + px * ancho, by + uy * largo * .35 + py * ancho),
               (bx + ux * largo, by + uy * largo),
               (bx + ux * largo * .35 - px * ancho, by + uy * largo * .35 - py * ancho)]
        draw.polygon(pts, fill=mezclar(HOJA, (236, 240, 228), .25 if ang % 30 == 0 else 0))
    draw.ellipse([x - 14 * t, y - 4 * t, x + 14 * t, y + 16 * t], fill=mezclar(HOJA, (88, 108, 80), .3))
    return (x - 62 * t, y - 108 * t, x + 62 * t, y + 130 * t)


CIELO = (214, 228, 228)
LEJOS = (152, 175, 180)      # cordillera azulada por la niebla
MEDIO = (118, 152, 126)
CERCA = (70, 112, 80)


def paisaje(w, h, color=None, frailejones=((0.62, 0.70, 1.0), (0.82, 0.78, 0.7)), arriba=None):
    """Panel de páramo con colores naturales; `color` (la línea) solo tiñe levemente el cielo.
    `arriba` es el color del borde superior, para fundirse con el fondo de la pieza."""
    cielo = mezclar(CIELO, color, .10) if color else CIELO
    arriba = arriba or mezclar(cielo, NIEBLA, .2)
    img = Image.new("RGB", (w, h), cielo)
    d = ImageDraw.Draw(img)
    for i in range(h):
        d.line([(0, i), (w, i)], fill=mezclar(arriba, cielo, min(1, i / (h * .55))))
    sol = h * .15
    d.ellipse([w * .64, h * .10, w * .64 + sol, h * .10 + sol], fill=mezclar(FLOR, NIEBLA, .35))
    capas = [
        (0.56, [0, .40, .16, .18, .34, .34, .52, .10, .70, .30, .86, .16, 1, .32], LEJOS),
        (0.70, [0, .30, .20, .55, .38, .28, .58, .50, .78, .24, 1, .46], MEDIO),
        (0.86, [0, .60, .22, .38, .46, .62, .70, .40, 1, .58], CERCA),
    ]
    for base, p, tono in capas:
        alto = h * .32
        pts = [(p[j] * w, h * base - alto + p[j + 1] * alto) for j in range(0, len(p), 2)]
        d.polygon([(0, h)] + pts + [(w, h)], fill=tono)
    for fx, fy, t in frailejones:
        frailejon(d, w * fx, h * fy, t)
    return img


def encajar(img, w, h):
    """Fotos: recorta para cubrir. Piezas con texto u otra proporción: las muestra completas
    sobre el color de su borde, para no cortar títulos ni etiquetas."""
    img = img.convert("RGB")
    if abs(img.width / img.height - w / h) / (w / h) < .12:
        return cubrir(img, w, h)
    borde = img.getpixel((4, round(img.height * .08)))  # el fondo de la pieza, junto al margen
    lienzo = Image.new("RGB", (w, h), borde)
    r = min(w / img.width, h / img.height)
    pequeña = img.resize((round(img.width * r), round(img.height * r)), Image.LANCZOS)
    lienzo.paste(pequeña, ((w - pequeña.width) // 2, (h - pequeña.height) // 2))
    return lienzo


def cubrir(img, w, h):
    r = max(w / img.width, h / img.height)
    img = img.resize((round(img.width * r), round(img.height * r)), Image.LANCZOS)
    x, y = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((x, y, x + w, y + h))


def marca(lz, x, y, nombre="marca"):
    """Monograma de montañas (24 px de alto)."""
    d = lz.draw
    d.polygon([(x, y + 24), (x + 11, y + 6), (x + 18, y + 16), (x + 27, y), (x + 40, y + 24)], fill=MUSGO)
    d.polygon([(x, y + 24), (x + 14, y + 13), (x + 21, y + 20), (x + 30, y + 10), (x + 40, y + 24)],
              fill=(91, 140, 90))
    return lz.reservar(nombre, (x, y, x + 40, y + 24))


# --------------------------------------------------------------------------- tarjeta para compartir

def tarjeta_og(salida, titulo, detalle, linea_nombre, color_hex, sitio, fondo=None):
    """Tarjeta 1200x630 con zona segura de 60 px y verificación de choques."""
    W, H = 1200, 630
    color = hex_rgb(color_hex)
    lz = Lienzo(W, H, NIEBLA)
    panel_x = 760
    if fondo is not None:
        panel = encajar(fondo, W - panel_x, H)
    else:
        panel = paisaje(W - panel_x, H, color, ((0.50, 0.60, 1.05), (0.78, 0.70, 0.72)))
    lz.img.paste(panel, (panel_x, 0))
    lz.draw.rectangle([panel_x - 8, 0, panel_x - 1, H], fill=color)
    lz.reservar("panel", (panel_x - 8, 0, W, H))

    col = (MARGEN, MARGEN, panel_x - 48, H - MARGEN)   # columna de texto
    lz.pastilla("línea", linea_nombre, col[0], col[1], color)
    caja_tit = (col[0], col[1] + 84, col[2], col[3] - 130)
    usada, _ = lz.texto("título", titulo, caja_tit, 70, 40, "Bold", MUSGO, max_lineas=4, interlinea=1.08)
    lz.texto("detalle", detalle, (col[0], usada[3] + 22, col[2], usada[3] + 22 + 40), 32, 22, "Regular",
             mezclar(color, MUSGO, .25))
    marca(lz, col[0], col[3] - 28)
    lz.texto("firma", sitio, (col[0] + 56, col[3] - 36, col[2], col[3]), 28, 22, "Bold", MUSGO,
             vertical="centro")
    lz.img.save(salida, "PNG", optimize=True)
    return salida


# --------------------------------------------------------------------------- piezas de publicación

def pieza_vertical(salida, w, h, color_hex, etiqueta, numero, bloques, pie, frailejones=None, fondo=NIEBLA,
                   _inicio=None):
    """Diapositiva vertical genérica: etiqueta arriba, bloques de texto y un páramo abajo.
    `bloques` es una lista de dicts para Lienzo.texto (con 'nombre', 'texto', 'alto', etc.)."""
    color = hex_rgb(color_hex)
    lz = Lienzo(w, h, fondo)
    m = 72
    lz.draw.rectangle([0, 0, w, 14], fill=color)
    lz.reservar("franja", (0, 0, w, 14))
    lz.pastilla("etiqueta", etiqueta, m, 56, color, tam=30)
    if numero:
        lz.texto("número", numero, (w - m - 120, 56, w - m, 106), 30, 22, "Bold", SUAVE, alinear="der",
                 vertical="centro")
    alto_paisaje = round(h * .30)
    y_paisaje = h - alto_paisaje
    panel = paisaje(w, alto_paisaje, color, frailejones or ((0.78, 0.48, 1.2), (0.62, 0.62, 0.8)), arriba=fondo)
    lz.img.paste(panel, (0, y_paisaje))
    lz.reservar("paisaje", (0, y_paisaje, w, h))
    tope, piso = 150, y_paisaje - 40
    y = _inicio if _inicio is not None else tope
    for b in bloques:
        if b.get("tipo") == "lista":
            for i, item in enumerate(b["items"]):
                cy = y + 6
                lz.draw.ellipse([m, cy, m + 44, cy + 44], fill=color)
                lz.draw.line([(m + 11, cy + 23), (m + 19, cy + 32), (m + 33, cy + 13)], fill=PAPEL, width=6)
                lz.reservar(f"viñeta{i}", (m, cy, m + 44, cy + 44))
                usada, _ = lz.texto(f"ítem{i}", item, (m + 66, y, w - m, y + b["alto"]), b["tam"], 26,
                                    "Regular", MUSGO, max_lineas=2, interlinea=1.18)
                y = usada[3] + 24
            continue
        if b.get("tipo") == "pasos":
            for i, item in enumerate(b["items"], 1):
                lz.draw.ellipse([m, y, m + 72, y + 72], fill=color)
                lz.texto(f"n{i}", str(i), (m, y, m + 72, y + 72), 44, 30, "Bold", PAPEL, alinear="centro",
                         vertical="centro")
                usada, _ = lz.texto(f"paso{i}", item, (m + 96, y + 4, w - m, y + b["alto"]), b["tam"], 28,
                                    "Regular", MUSGO, max_lineas=3, interlinea=1.18)
                y = max(usada[3], y + 72) + 36
            continue
        if b.get("tipo") == "recuadro":
            caja = (m, y, w - m, y + b["alto"])
            lz.draw.rounded_rectangle(caja, radius=24, fill=mezclar(FLOR, PAPEL, .62))
            lz.reservar("recuadro", caja)
            lz.texto(b["nombre"], b["texto"], (m + 32, y + 24, w - m - 32, y + b["alto"] - 24), b["tam"], 24,
                     "Bold", MUSGO, max_lineas=3, interlinea=1.2, vertical="centro", permitir=("recuadro",))
            y += b["alto"] + 30
            continue
        caja = (m, y, b.get("x1", w - m), y + b["alto"])
        usada, _ = lz.texto(b["nombre"], b["texto"], caja, b["tam"], b.get("min", 26), b.get("peso", "Bold"),
                            b.get("color", MUSGO), max_lineas=b.get("lineas", 3),
                            interlinea=b.get("interlinea", 1.1))
        y = usada[3] + b.get("despues", 24)
    if _inicio is None:  # segunda pasada: centra el bloque de texto en el espacio libre
        usado = y - tope
        holgura = max(0, piso - tope - usado)
        return pieza_vertical(salida, w, h, color_hex, etiqueta, numero, bloques, pie, frailejones, fondo,
                              _inicio=tope + round(holgura * .45))
    lz.draw.rectangle([0, h - 64, w, h], fill=MUSGO)
    lz.reservar("barra", (0, h - 64, w, h), permitir=("paisaje",))
    lz.texto("pie", pie, (m, h - 64, w - m, h), 26, 16, "Bold", PAPEL, alinear="centro", vertical="centro",
             permitir=("paisaje", "barra"))
    lz.img.save(salida, "PNG", optimize=True)
    return lz
