"""Dibujo de tarjetas e imágenes del calendario (requiere Pillow).

Lo usan build.py (tarjetas Open Graph de 1200x630 por publicación) y
herramientas/imagenes_posts.py (piezas gráficas de las publicaciones).
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageFilter

RAIZ = Path(__file__).resolve().parent
FUENTE = RAIZ / "static" / "fuentes" / "Montserrat.ttf"

CREMA = (251, 246, 236)
TINTA = (31, 42, 55)
BLANCO = (255, 255, 255)


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mezclar(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def fuente(tam, peso="Bold"):
    f = ImageFont.truetype(str(FUENTE), tam)
    try:
        f.set_variation_by_name(peso)
    except Exception:
        pass
    return f


def envolver(draw, texto, f, ancho):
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


def texto_ajustado(draw, texto, ancho, max_lineas, tam_max, tam_min=28, peso="ExtraBold"):
    """Busca el tamaño más grande que deja el texto en max_lineas."""
    for tam in range(tam_max, tam_min - 1, -2):
        f = fuente(tam, peso)
        lineas = envolver(draw, texto, f, ancho)
        if len(lineas) <= max_lineas:
            return f, lineas
    f = fuente(tam_min, peso)
    lineas = envolver(draw, texto, f, ancho)[:max_lineas]
    lineas[-1] = lineas[-1].rstrip(".,;:") + "…"
    return f, lineas


def montanas(img, base_y, color, capas=3, alto=None):
    """Siluetas de montañas de páramo, de atrás hacia adelante."""
    w, h = img.size
    alto = alto or int(h * 0.22)
    draw = ImageDraw.Draw(img)
    patrones = [
        [0.00, 0.55, 0.12, 0.30, 0.25, 0.50, 0.40, 0.18, 0.55, 0.45, 0.70, 0.25, 0.85, 0.40, 1.00, 0.20],
        [0.00, 0.35, 0.15, 0.60, 0.30, 0.35, 0.48, 0.55, 0.62, 0.30, 0.78, 0.58, 0.92, 0.38, 1.00, 0.50],
        [0.00, 0.70, 0.20, 0.50, 0.38, 0.72, 0.55, 0.52, 0.75, 0.75, 0.90, 0.58, 1.00, 0.70],
    ]
    for i in range(capas):
        p = patrones[i % len(patrones)]
        tono = mezclar(color, (255, 255, 255), 0.55 - i * 0.22)
        pts = [(p[j] * w, base_y - alto + p[j + 1] * alto + i * alto * 0.18) for j in range(0, len(p), 2)]
        draw.polygon([(0, h)] + pts + [(w, h)], fill=tono)


def frailejon(draw, x, y, escala=1.0, color_hojas=(170, 186, 150), color_tallo=(110, 96, 78)):
    """Frailejón estilizado: tallo grueso cubierto de hojas secas, roseta de hojas
    lanceoladas plateadas hacia arriba y capítulos amarillos sobre varas."""
    import math
    t = escala
    # tallo con textura de hojas secas
    draw.rounded_rectangle([x - 16 * t, y, x + 16 * t, y + 120 * t], radius=8 * t, fill=color_tallo)
    for k in range(5):
        yy = y + (14 + k * 22) * t
        draw.line([(x - 15 * t, yy), (x + 15 * t, yy + 8 * t)], fill=mezclar(color_tallo, (60, 50, 40), 0.4),
                  width=max(1, int(3 * t)))
    # varas florales con capítulos amarillos
    for dx, alto in ((-26, 78), (4, 96), (30, 70)):
        bx, by = x + dx * 0.4 * t, y - 18 * t
        tx, ty = x + dx * t, y - alto * t
        draw.line([(bx, by), (tx, ty)], fill=(120, 140, 90), width=max(1, int(3 * t)))
        draw.ellipse([tx - 8 * t, ty - 8 * t, tx + 8 * t, ty + 8 * t], fill=(242, 183, 5))
    # roseta: hojas lanceoladas en abanico
    for ang in range(-75, 76, 15):
        a = math.radians(ang - 90)
        largo = (58 - abs(ang) * 0.18) * t
        ancho = 9 * t
        ux, uy = math.cos(a), math.sin(a)
        px, py = -uy, ux
        bx, by = x, y + 6 * t
        pts = [(bx, by),
               (bx + ux * largo * 0.35 + px * ancho, by + uy * largo * 0.35 + py * ancho),
               (bx + ux * largo, by + uy * largo),
               (bx + ux * largo * 0.35 - px * ancho, by + uy * largo * 0.35 - py * ancho)]
        tono = mezclar(color_hojas, (235, 238, 225), 0.25 if ang % 30 == 0 else 0.0)
        draw.polygon(pts, fill=tono)
    draw.ellipse([x - 14 * t, y - 4 * t, x + 14 * t, y + 16 * t], fill=mezclar(color_hojas, (90, 110, 80), 0.3))


def etiqueta(draw, x, y, texto, fondo, color=BLANCO, tam=26, pad=(18, 10)):
    f = fuente(tam, "Bold")
    ancho = draw.textlength(texto, font=f)
    draw.rounded_rectangle([x, y, x + ancho + pad[0] * 2, y + tam + pad[1] * 2], radius=(tam + pad[1] * 2) // 2,
                           fill=fondo)
    draw.text((x + pad[0], y + pad[1] - 2), texto, font=f, fill=color)
    return x + ancho + pad[0] * 2


def cubrir(img, w, h):
    """Recorta una imagen para cubrir w x h sin deformarla."""
    r = max(w / img.width, h / img.height)
    img = img.resize((round(img.width * r), round(img.height * r)), Image.LANCZOS)
    x, y = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((x, y, x + w, y + h))


def tarjeta_og(salida, titulo, detalle, linea_nombre, color_hex, sitio, fondo=None):
    """Tarjeta 1200x630 para la vista previa al compartir."""
    W, H = 1200, 630
    color = hex_rgb(color_hex)
    if fondo is not None:
        # Panel: la imagen a la derecha (sin deformar) y el título a la izquierda
        img = Image.new("RGB", (W, H), CREMA)
        panel_w = 500
        img.paste(cubrir(fondo.convert("RGB"), panel_w, H), (W - panel_w, 0))
        draw = ImageDraw.Draw(img)
        draw.rectangle([0, 0, 22, H], fill=color)
        etiqueta(draw, 70, 60, linea_nombre.upper(), color)
        f, lineas = texto_ajustado(draw, titulo, W - panel_w - 120, 4, 58)
        y = 150
        for ln in lineas:
            draw.text((70, y), ln, font=f, fill=TINTA)
            y += f.size + 12
        draw.text((70, y + 18), detalle, font=fuente(28, "SemiBold"), fill=mezclar(color, TINTA, 0.35))
        draw.rectangle([0, H - 64, W - panel_w, H], fill=mezclar(color, TINTA, 0.25))
        draw.text((70, H - 48), sitio, font=fuente(22, "SemiBold"), fill=BLANCO)
    else:
        img = Image.new("RGB", (W, H), CREMA)
        draw = ImageDraw.Draw(img)
        draw.rectangle([0, 0, 22, H], fill=color)
        montanas(img, H + 10, color, capas=3, alto=190)
        draw = ImageDraw.Draw(img)
        frailejon(draw, 1050, 330, 1.1)
        frailejon(draw, 960, 400, 0.75)
        etiqueta(draw, 70, 60, linea_nombre.upper(), color)
        f, lineas = texto_ajustado(draw, titulo, 820, 3, 66)
        y = 150
        for ln in lineas:
            draw.text((70, y), ln, font=f, fill=TINTA)
            y += f.size + 12
        draw.text((70, y + 18), detalle, font=fuente(30, "SemiBold"), fill=mezclar(color, TINTA, 0.35))
        draw.rectangle([0, H - 64, W, H], fill=mezclar(color, TINTA, 0.25))
        draw.text((70, H - 48), sitio, font=fuente(24, "SemiBold"), fill=BLANCO)
    img.save(salida, "PNG", optimize=True)
    return salida
