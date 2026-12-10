#!/usr/bin/env python3
"""
Genera el sitio estático del calendario editorial «Sumapaz en Red».

Lee las publicaciones de una hoja de cálculo (CSV, XLSX o JSON, local o por URL,
por ejemplo la del Apps Script conectado a Google Sheets) y escribe en public/:

  index.html              calendario mensual con filtros
  p/<id>/index.html       una página por publicación, con etiquetas Open Graph
  p/<id>/evento.ics       la publicación como evento de calendario
  og/<id>.png             tarjeta 1200x630 para la vista previa al compartir (si hay Pillow)
  publicaciones.json      los datos, para usarlos desde cualquier sitio
  calendario.ics          suscripción para Google Calendar, Outlook, etc.
  embed/index.html        widget para incrustar con <iframe>
  admin/index.html        formulario para crear y editar publicaciones

Uso:  python build.py
Variables de entorno opcionales: URL_BASE, FUENTE_DATOS, APPS_SCRIPT_URL.
Solo usa la biblioteca estándar; Pillow (requirements.txt) es opcional para las tarjetas.
"""

import csv
import html
import io
import json
import os
import re
import shutil
import sys
import unicodedata
import urllib.parse
import urllib.request
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from xml.etree import ElementTree as ET

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None

RAIZ = Path(__file__).resolve().parent
SALIDA = RAIZ / "public"
COLUMNAS = ["id", "fecha", "hora", "linea", "formato", "titulo", "texto", "hashtags",
            "imagen", "enlace", "estado", "responsable"]
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]
AVISOS = []


def aviso(msg):
    AVISOS.append(msg)
    print(f"  ⚠ {msg}", file=sys.stderr)


# --------------------------------------------------------------------------- utilidades

def esc(t):
    return html.escape(str(t or ""), quote=True)


def sin_tildes(t):
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def slug(t, maximo=60):
    t = re.sub(r"[^a-z0-9]+", "-", sin_tildes(t)).strip("-")
    return t[:maximo].rstrip("-") or "publicacion"


def recortar(t, n):
    t = re.sub(r"\s+", " ", t or "").strip()
    return t if len(t) <= n else t[: n - 1].rsplit(" ", 1)[0].rstrip(",.;:") + "…"


def fecha_larga(d, con_dia=True, con_anio=True):
    s = f"{d.day} de {MESES[d.month - 1]}"
    if con_anio:
        s += f" de {d.year}"
    return f"{DIAS[d.weekday()]} {s}" if con_dia else s


def hora_12(h):
    hh, mm = map(int, h.split(":"))
    sufijo = "a. m." if hh < 12 else "p. m."
    return f"{(hh % 12) or 12}:{mm:02d} {sufijo}"


def cargar_config():
    cfg = json.loads((RAIZ / "config.json").read_text(encoding="utf-8"))
    cfg["url_base"] = (os.environ.get("URL_BASE") or cfg.get("url_base") or "").rstrip("/")
    cfg["fuente_datos"] = os.environ.get("FUENTE_DATOS") or cfg.get("fuente_datos") or "datos/publicaciones.csv"
    cfg["apps_script_url"] = os.environ.get("APPS_SCRIPT_URL") or cfg.get("apps_script_url") or ""
    if not cfg["url_base"].startswith("http"):
        aviso("url_base no está definida: las vistas previas al compartir necesitan la dirección pública del sitio.")
    return cfg


# --------------------------------------------------------------------------- lectura de datos

def leer_xlsx(datos):
    """Lector mínimo de .xlsx (primera hoja) sin dependencias."""
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    z = zipfile.ZipFile(io.BytesIO(datos))
    compartidas = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", ns):
            compartidas.append("".join(t.text or "" for t in si.iter(f"{{{ns['m']}}}t")))
    libro = ET.fromstring(z.read("xl/workbook.xml"))
    rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    primera = libro.find("m:sheets/m:sheet", ns)
    rid = primera.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
    destino = next(r.get("Target") for r in rels if r.get("Id") == rid)
    ruta = "xl/" + destino.lstrip("/").replace("xl/", "", 1)
    hoja = ET.fromstring(z.read(ruta))
    filas = []
    for fila in hoja.iter(f"{{{ns['m']}}}row"):
        valores = {}
        for c in fila.findall("m:c", ns):
            ref = re.match(r"([A-Z]+)", c.get("r")).group(1)
            col = 0
            for ch in ref:
                col = col * 26 + ord(ch) - 64
            tipo = c.get("t")
            v = c.find("m:v", ns)
            if tipo == "s" and v is not None:
                valor = compartidas[int(v.text)]
            elif tipo == "inlineStr":
                valor = "".join(t.text or "" for t in c.iter(f"{{{ns['m']}}}t"))
            else:
                valor = v.text if v is not None else ""
            valores[col - 1] = valor
        if valores:
            filas.append([valores.get(i, "") for i in range(max(valores) + 1)])
    if not filas:
        return []
    cab = [str(x) for x in filas[0]]
    return [dict(zip(cab, f + [""] * (len(cab) - len(f)))) for f in filas[1:]]


def leer_fuente(fuente):
    if re.match(r"^https?://", fuente):
        print(f"Leyendo datos de {fuente.split('?')[0]} …")
        req = urllib.request.Request(fuente, headers={"User-Agent": "sumapaz-en-red/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                datos = r.read()
        except Exception as e:  # no publicar datos viejos si la hoja no responde
            sys.exit(f"No pude leer la fuente de datos ({e}). No se publica nada; el sitio anterior sigue en línea.")
        nombre = fuente.split("?")[0].lower()
    else:
        ruta = (RAIZ / fuente) if not Path(fuente).is_absolute() else Path(fuente)
        if not ruta.exists():
            sys.exit(f"No encuentro la fuente de datos: {ruta}")
        datos, nombre = ruta.read_bytes(), ruta.name.lower()

    if datos[:2] == b"PK":
        return leer_xlsx(datos)
    texto = datos.decode("utf-8-sig", errors="replace").strip()
    if texto.startswith("{") or texto.startswith("["):
        obj = json.loads(texto)
        if isinstance(obj, dict):
            if obj.get("ok") is False:
                sys.exit(f"La fuente respondió con error: {obj.get('error')}")
            obj = obj.get("publicaciones") or obj.get("datos") or []
        return obj
    if texto.lstrip().lower().startswith("<!doctype") or texto.lstrip().startswith("<html"):
        sys.exit("La fuente devolvió una página web y no datos. Revisa que la hoja o el Apps Script sean públicos.")
    return list(csv.DictReader(io.StringIO(texto)))


# --------------------------------------------------------------------------- normalización

def parse_fecha(v):
    v = str(v or "").strip()
    if not v:
        return None
    if re.fullmatch(r"\d+(\.\d+)?", v):  # número de serie de Excel
        return date(1899, 12, 30) + timedelta(days=int(float(v)))
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%d/%m/%y"):
        try:
            return datetime.strptime(v[:10] if fmt.startswith("%Y") else v.split(" ")[0], fmt).date()
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(v.replace("Z", "+00:00")).date()
    except ValueError:
        return None


def parse_hora(v):
    v = str(v or "").strip().lower()
    if not v:
        return "08:00"
    if re.fullmatch(r"0?\.\d+", v):  # fracción de día de Excel
        minutos = round(float(v) * 24 * 60)
        return f"{minutos // 60:02d}:{minutos % 60:02d}"
    m = re.search(r"(\d{1,2})[:.h](\d{2})", v) or re.search(r"^(\d{1,2})()\s*(a|p)", v)
    if not m:
        return "08:00"
    hh, mm = int(m.group(1)), int(m.group(2) or 0)
    tarde = re.search(r"p\.?\s*m|pm", v)
    manana = re.search(r"a\.?\s*m|am", v)
    if tarde and hh < 12:
        hh += 12
    if manana and hh == 12:
        hh = 0
    return f"{min(hh, 23):02d}:{min(mm, 59):02d}"


def normalizar(filas, cfg):
    lineas = cfg["lineas"]
    alias = {}
    for clave, l in lineas.items():
        alias[sin_tildes(clave)] = clave
        alias[sin_tildes(l["nombre"])] = clave
    formatos = {sin_tildes(f): f for f in cfg.get("formatos", [])}

    pubs, ids = [], set()
    for n, crudo in enumerate(filas, start=2):
        fila = {re.sub(r"\s+", "_", sin_tildes(k).strip()): ("" if v is None else str(v).strip())
                for k, v in crudo.items() if k is not None}
        if not any(fila.values()):
            continue
        estado = sin_tildes(fila.get("estado") or "programado")
        if estado == "borrador":
            continue
        f = parse_fecha(fila.get("fecha"))
        titulo = fila.get("titulo", "")
        if not f or not titulo:
            aviso(f"Fila {n}: falta la fecha o el título; se omite.")
            continue
        linea = alias.get(sin_tildes(fila.get("linea")), None)
        if not linea:
            linea = next(iter(lineas))
            aviso(f"Fila {n}: línea «{fila.get('linea')}» desconocida; se usa «{linea}».")
        formato = formatos.get(sin_tildes(fila.get("formato")), fila.get("formato") or "Foto")
        pid = slug(fila.get("id") or f"{f.isoformat()}-{titulo}", 80)
        base, k = pid, 2
        while pid in ids:
            pid, k = f"{base}-{k}", k + 1
        ids.add(pid)
        etiquetas = [t if t.startswith("#") else f"#{t}"
                     for t in re.split(r"[\s,;]+", fila.get("hashtags", "")) if t.strip("#")]
        imagenes = [x.strip() for x in re.split(r"\s*\|\s*|\n", fila.get("imagen", "")) if x.strip()]
        pubs.append({
            "id": pid, "fecha": f, "hora": parse_hora(fila.get("hora")), "linea": linea,
            "formato": formato, "titulo": titulo, "texto": fila.get("texto", ""),
            "hashtags": etiquetas, "imagen": imagenes[0] if imagenes else "", "imagenes": imagenes, "enlace": fila.get("enlace", ""),
            "estado": estado or "programado", "responsable": fila.get("responsable", ""),
        })
    pubs.sort(key=lambda p: (p["fecha"], p["hora"]))
    return pubs


# --------------------------------------------------------------------------- imágenes

def preparar_imagenes(pubs, cfg):
    """Genera og/<id>.png con Pillow; si no está, usa la imagen propia o la de la línea."""
    destino = SALIDA / "og"
    destino.mkdir(parents=True, exist_ok=True)
    try:
        sys.path.insert(0, str(RAIZ))
        import graficos
        from PIL import Image
    except Exception:
        graficos = None
        aviso("Pillow no está instalado: se usan las tarjetas genéricas por línea.")
    for p in pubs:
        l = cfg["lineas"][p["linea"]]
        img = p["imagen"]
        p["imagen_abs"] = ""
        if img:
            p["imagen_abs"] = img if img.startswith("http") else f"{cfg['url_base']}/{img.lstrip('/')}"
            p["imagen_rel"] = img if img.startswith("http") else img.lstrip("/")
        if graficos:
            fondo = None
            if img:
                try:
                    if img.startswith("http"):
                        req = urllib.request.Request(img, headers={"User-Agent": "sumapaz-en-red/1.0"})
                        with urllib.request.urlopen(req, timeout=30) as r:
                            fondo = Image.open(io.BytesIO(r.read()))
                    else:
                        fondo = Image.open(RAIZ / img.lstrip("/"))
                    fondo.load()
                except Exception as e:
                    aviso(f"{p['id']}: no pude abrir la imagen ({e}); se usa la tarjeta sin foto.")
                    fondo = None
            detalle = f"{fecha_larga(p['fecha'], con_anio=False).capitalize()} · {p['formato']}"
            graficos.tarjeta_og(destino / f"{p['id']}.png", p["titulo"], detalle, l["nombre"], l["color"],
                                f"{cfg['sitio']} · {cfg['institucion'].replace(' IED', '')}", fondo)
            p["og_rel"] = f"og/{p['id']}.png"
            p["og_dims"] = True
        else:
            p["og_dims"] = not img
            p["og_rel"] = p.get("imagen_rel") if img and not img.startswith("http") else f"static/og/{p['linea']}.png"
        p["og_abs"] = (img if (img.startswith("http") and not graficos)
                       else f"{cfg['url_base']}/{p['og_rel']}")


# --------------------------------------------------------------------------- piezas HTML

def estilos_lineas(cfg):
    reglas = [f".l-{k}{{--c:{v['color']}}}" for k, v in cfg["lineas"].items()]
    return "<style>" + "".join(reglas) + "</style>"


def cabeza(cfg, titulo, descripcion, url, imagen, raiz, tipo="website", extra="", dims=True):
    img_tags = ""
    if imagen:
        tam = ('<meta property="og:image:width" content="1200">'
               '<meta property="og:image:height" content="630">') if dims else ""
        img_tags = (f'<meta property="og:image" content="{esc(imagen)}">{tam}'
                    f'<meta property="og:image:alt" content="{esc(titulo)}">'
                    f'<meta name="twitter:image" content="{esc(imagen)}">')
    return f"""<!DOCTYPE html>
<html lang="es-CO">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(titulo)}</title>
<meta name="description" content="{esc(descripcion)}">
<link rel="canonical" href="{esc(url)}">
<meta property="og:type" content="{tipo}">
<meta property="og:site_name" content="{esc(cfg['sitio'])}">
<meta property="og:locale" content="es_CO">
<meta property="og:title" content="{esc(titulo)}">
<meta property="og:description" content="{esc(descripcion)}">
<meta property="og:url" content="{esc(url)}">
{img_tags}
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(titulo)}">
<meta name="twitter:description" content="{esc(descripcion)}">
<meta name="theme-color" content="#1d5fa8">
<link rel="icon" href="{raiz}static/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="{raiz}static/estilos.css">
{estilos_lineas(cfg)}
{extra}
</head>
"""


def encabezado(cfg, raiz):
    return f"""<header class="sitio">
  <a class="marca" href="{raiz}index.html">
    <svg viewBox="0 0 64 40" aria-hidden="true"><path d="M0 40 L16 14 L26 28 L38 6 L64 40Z" fill="#2e7d32"/><path d="M0 40 L20 24 L30 34 L44 18 L64 40Z" fill="#7cb342"/></svg>
    <span><strong>{esc(cfg['sitio'])}</strong><small>{esc(cfg['institucion'])} · {esc(cfg['lugar'])}</small></span>
  </a>
</header>"""


def pie(cfg, raiz):
    fb = (f' · <a href="{esc(cfg["facebook_pagina"])}" rel="noopener">Página de Facebook</a>'
          if cfg.get("facebook_pagina") else "")
    return f"""<footer class="pie">
  <p>{esc(cfg['lema'])}.</p>
  <p><a href="{raiz}calendario.ics">Suscribirse al calendario</a> · <a href="{raiz}publicaciones.json">Datos (JSON)</a> · <a href="{raiz}embed/index.html">Widget</a>{fb} · <a href="{raiz}admin/index.html" rel="nofollow">Administrar</a></p>
</footer>"""


def chip(p, raiz, cfg, compacto=False):
    l = cfg["lineas"][p["linea"]]
    hora = "" if compacto else f'<span class="hora">{hora_12(p["hora"])}</span>'
    return (f'<a class="chip l-{p["linea"]}" href="{raiz}p/{p["id"]}/index.html" data-linea="{p["linea"]}" '
            f'data-formato="{esc(p["formato"])}" title="{esc(l["nombre"])} · {esc(p["formato"])} · {esc(p["titulo"])}">'
            f'{hora}<span class="fmt">{esc(p["formato"])}</span> {esc(p["titulo"])}</a>')


def mes_html(anio, mes, pubs, cfg):
    import calendar
    por_dia = {}
    for p in pubs:
        por_dia.setdefault(p["fecha"], []).append(p)
    semanas = calendar.Calendar(firstweekday=0).monthdatescalendar(anio, mes)
    celdas = []
    for semana in semanas:
        for d in semana:
            fuera = " fuera" if d.month != mes else ""
            items = "".join(chip(p, "", cfg) for p in por_dia.get(d, [])) if d.month == mes else ""
            celdas.append(f'<div class="dia{fuera}" data-fecha="{d.isoformat()}"><span class="num">{d.day}</span>{items}</div>')
    lista = []
    for d in sorted(k for k in por_dia if k.month == mes and k.year == anio):
        items = "".join(f"<li>{chip(p, '', cfg)}</li>" for p in por_dia[d])
        lista.append(f'<li class="grupo" data-fecha="{d.isoformat()}"><h3>{fecha_larga(d, con_anio=False).capitalize()}</h3><ul>{items}</ul></li>')
    cab = "".join(f"<div class=\"cab\">{d[:3]}</div>" for d in DIAS)
    return f"""<section class="mes" data-mes="{anio}-{mes:02d}" hidden>
  <h2>{MESES[mes - 1].capitalize()} de {anio}</h2>
  <div class="rejilla">{cab}{''.join(celdas)}</div>
  <ol class="lista">{''.join(lista)}</ol>
</section>"""


# --------------------------------------------------------------------------- páginas

def pagina_inicio(pubs, cfg):
    meses = sorted({(p["fecha"].year, p["fecha"].month) for p in pubs})
    filtros = "".join(
        f'<button type="button" class="filtro l-{k}" aria-pressed="true" data-linea="{k}" title="{esc(l["descripcion"])}">{esc(l["nombre"])}</button>'
        for k, l in cfg["lineas"].items())
    opciones = "".join(f'<option>{esc(f)}</option>' for f in cfg.get("formatos", []))
    secciones = "".join(mes_html(a, m, pubs, cfg) for a, m in meses) or "<p>Aún no hay publicaciones.</p>"
    leyenda = "".join(f'<li class="l-{k}"><strong>{esc(l["nombre"])}</strong> {esc(l["descripcion"])}</li>'
                      for k, l in cfg["lineas"].items())
    url = f"{cfg['url_base']}/"
    desc = f"Calendario editorial de {cfg['institucion']}: agenda escolar, aprendizajes, territorio, familias y momentos que dejan huella."
    og = f"{cfg['url_base']}/static/og/portada.png"
    return (cabeza(cfg, f"{cfg['sitio']} · Calendario editorial", desc, url, og, "") + f"""<body>
{encabezado(cfg, "")}
<main class="ancho">
  <div class="intro">
    <h1>Calendario editorial</h1>
    <p>{esc(cfg['lema'])}. Toca una publicación para verla completa y compartirla en cualquier red social.</p>
  </div>
  <div class="controles">
    <div class="nav-mes">
      <button type="button" id="anterior" aria-label="Mes anterior">‹</button>
      <span id="mes-actual" aria-live="polite"></span>
      <button type="button" id="siguiente" aria-label="Mes siguiente">›</button>
    </div>
    <div class="filtros" role="group" aria-label="Filtrar por línea">{filtros}</div>
    <label class="formato">Formato <select id="formato"><option value="">Todos</option>{opciones}</select></label>
  </div>
  {secciones}
  <details class="leyenda"><summary>Líneas de comunicación</summary><ul>{leyenda}</ul></details>
</main>
{pie(cfg, "")}
<script src="static/app.js" defer></script>
</body>
</html>
""")


def parrafos(texto):
    texto = esc(texto)
    texto = re.sub(r"(https?://[^\s<]+)", r'<a href="\1" rel="noopener">\1</a>', texto)
    return "".join(f"<p>{b.replace(chr(10), '<br>')}</p>" for b in re.split(r"\n\s*\n", texto) if b.strip())


def pagina_pub(p, anterior, siguiente, cfg):
    l = cfg["lineas"][p["linea"]]
    raiz = "../../"
    url = f"{cfg['url_base']}/p/{p['id']}/"
    desc = recortar(f"{fecha_larga(p['fecha'], con_anio=False).capitalize()} · {p['texto']}", 200)
    titulo = f"{p['titulo']} · {cfg['sitio']}"
    def fuente_img(x):
        return x if x.startswith("http") else raiz + x.lstrip("/")
    if len(p["imagenes"]) > 1:
        fotos = "".join(f'<img src="{esc(fuente_img(x))}" alt="{esc(p["titulo"])} ({i} de {len(p["imagenes"])})" loading="lazy">'
                        for i, x in enumerate(p["imagenes"], 1))
        img = (f'<div class="galeria" tabindex="0" aria-label="Carrusel de {len(p["imagenes"])} imágenes">{fotos}</div>'
               f'<p class="ayuda-galeria">Desliza para ver las {len(p["imagenes"])} imágenes →</p>')
    elif p["imagen"]:
        img = f'<img class="foto" src="{esc(fuente_img(p["imagen"]))}" alt="{esc(p["titulo"])}" loading="lazy">'
    else:
        img = f'<img class="foto tarjeta" src="{raiz}{esc(p["og_rel"])}" alt="" loading="lazy">'
    etiquetas = " ".join(f'<span class="tag">{esc(t)}</span>' for t in p["hashtags"])
    fb = (f'<p><a class="boton secundario" href="{esc(p["enlace"])}" rel="noopener">Ver la publicación en Facebook</a></p>'
          if p["enlace"] else "")
    texto_compartir = f"{p['titulo']} — {cfg['sitio']}"
    nav = '<nav class="vecinos">'
    nav += (f'<a href="{raiz}p/{anterior["id"]}/index.html">‹ {esc(recortar(anterior["titulo"], 40))}</a>'
            if anterior else "<span></span>")
    nav += (f'<a href="{raiz}p/{siguiente["id"]}/index.html">{esc(recortar(siguiente["titulo"], 40))} ›</a>'
            if siguiente else "<span></span>")
    nav += "</nav>"
    q = urllib.parse.quote
    return (cabeza(cfg, titulo, desc, url, p["og_abs"], raiz, "article",
                   f'<meta property="article:published_time" content="{p["inicio_iso"]}">'
                   f'<meta property="article:section" content="{esc(l["nombre"])}">', p["og_dims"]) + f"""<body>
{encabezado(cfg, raiz)}
<main class="ancho estrecho">
  <p class="migas"><a href="{raiz}index.html#{p['fecha'].strftime('%Y-%m')}">← Volver al calendario</a></p>
  <article class="pub l-{p['linea']}">
    <p class="meta"><span class="insignia">{esc(l['nombre'])}</span> <span>{esc(p['formato'])}</span></p>
    <h1>{esc(p['titulo'])}</h1>
    <p class="cuando"><time datetime="{p['inicio_iso']}">{fecha_larga(p['fecha']).capitalize()} · {hora_12(p['hora'])}</time></p>
    {img}
    <div class="texto">{parrafos(p['texto'])}</div>
    <p class="tags">{etiquetas}</p>
    {fb}
    <section class="compartir" aria-label="Compartir">
      <h2>Compartir</h2>
      <div class="botones" data-url="{esc(url)}" data-texto="{esc(texto_compartir)}">
        <a class="red fb" href="https://www.facebook.com/sharer/sharer.php?u={q(url)}" target="_blank" rel="noopener">Facebook</a>
        <a class="red wa" href="https://wa.me/?text={q(texto_compartir + ' ' + url)}" target="_blank" rel="noopener">WhatsApp</a>
        <a class="red x" href="https://twitter.com/intent/tweet?text={q(texto_compartir)}&amp;url={q(url)}" target="_blank" rel="noopener">X</a>
        <a class="red li" href="https://www.linkedin.com/sharing/share-offsite/?url={q(url)}" target="_blank" rel="noopener">LinkedIn</a>
        <a class="red tg" href="https://t.me/share/url?url={q(url)}&amp;text={q(texto_compartir)}" target="_blank" rel="noopener">Telegram</a>
        <button type="button" class="red copiar">Copiar enlace</button>
        <button type="button" class="red nativo" hidden>Más…</button>
      </div>
      <p class="extra"><a href="evento.ics" download>Agregar a mi calendario</a></p>
    </section>
  </article>
  {nav}
</main>
{pie(cfg, raiz)}
<script src="{raiz}static/app.js" defer></script>
</body>
</html>
""")


def pagina_embed(pubs, cfg):
    items = "".join(
        f'<li class="l-{p["linea"]}" data-fecha="{p["fecha"].isoformat()}" data-linea="{p["linea"]}">'
        f'<a href="../p/{p["id"]}/index.html" target="_blank" rel="noopener">'
        f'<span class="f">{p["fecha"].day} {MESES[p["fecha"].month - 1][:3]} · {hora_12(p["hora"])}</span>'
        f'<strong>{esc(p["titulo"])}</strong><span class="t">{esc(cfg["lineas"][p["linea"]]["nombre"])} · {esc(p["formato"])}</span></a></li>'
        for p in pubs)
    return f"""<!DOCTYPE html>
<html lang="es-CO"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Próximas publicaciones · {esc(cfg['sitio'])}</title><meta name="robots" content="noindex">
<link rel="stylesheet" href="../static/estilos.css">{estilos_lineas(cfg)}</head>
<body class="embed">
<h1>{esc(cfg['sitio'])}: próximas publicaciones</h1>
<ul id="proximas">{items}</ul>
<p class="vacio" hidden>No hay publicaciones próximas.</p>
<p class="mas"><a href="../index.html" target="_blank" rel="noopener">Ver el calendario completo</a></p>
<script src="../static/embed.js" defer></script>
</body></html>
"""


def pagina_admin(cfg):
    lineas = "".join(f'<option value="{k}">{esc(l["nombre"])}</option>' for k, l in cfg["lineas"].items())
    formatos = "".join(f"<option>{esc(f)}</option>" for f in cfg.get("formatos", []))
    conf = json.dumps({"api": cfg["apps_script_url"], "lineas": cfg["lineas"]}, ensure_ascii=False)
    return f"""<!DOCTYPE html>
<html lang="es-CO"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Administrar · {esc(cfg['sitio'])}</title><meta name="robots" content="noindex, nofollow">
<link rel="icon" href="../static/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="../static/estilos.css">{estilos_lineas(cfg)}</head>
<body>
{encabezado(cfg, "../")}
<main class="ancho admin">
  <h1>Administrar publicaciones</h1>
  <p id="sin-api" class="alerta" hidden>Falta conectar la hoja: escribe la dirección del Apps Script en <code>apps_script_url</code> (config.json) o en la variable <code>APPS_SCRIPT_URL</code> y vuelve a publicar el sitio.</p>
  <form id="acceso" class="tarjeta">
    <label>Clave de administración <input type="password" id="clave" autocomplete="current-password" required></label>
    <button class="boton">Entrar</button>
    <p class="estado" role="status"></p>
  </form>
  <div id="panel" hidden>
    <div class="barra"><button type="button" class="boton" id="nueva">+ Nueva publicación</button>
      <button type="button" class="boton secundario" id="recargar">Recargar</button>
      <button type="button" class="boton secundario" id="salir">Salir</button></div>
    <p class="estado global" role="status"></p>
    <div class="columnas">
      <section><h2>Publicaciones</h2><input type="search" id="buscar" placeholder="Buscar…"><ul id="listado" class="listado"></ul></section>
      <section>
        <h2 id="titulo-form">Nueva publicación</h2>
        <form id="editor" class="tarjeta">
          <input type="hidden" name="id">
          <div class="fila"><label>Fecha <input type="date" name="fecha" required></label>
            <label>Hora <input type="time" name="hora" value="18:30" required></label></div>
          <div class="fila"><label>Línea <select name="linea" required>{lineas}</select></label>
            <label>Formato <select name="formato" required>{formatos}</select></label></div>
          <label>Título <input name="titulo" maxlength="90" required></label>
          <label>Texto <textarea name="texto" rows="7" required></textarea><small class="contador"></small></label>
          <label>Hashtags <input name="hashtags" placeholder="#SumapazEnRed #EducaciónRural"></label>
          <label>Imagen (URL pública o ruta del sitio; para un carrusel, separe varias con |) <input name="imagen" placeholder="https://… o static/imagenes/…"></label>
          <label>Enlace de la publicación en Facebook (cuando ya esté publicada) <input name="enlace" type="url"></label>
          <div class="fila"><label>Estado <select name="estado"><option>programado</option><option>publicado</option><option>borrador</option></select></label>
            <label>Responsable <input name="responsable"></label></div>
          <div class="barra"><button class="boton">Guardar</button>
            <button type="button" class="boton peligro" id="eliminar" hidden>Eliminar</button></div>
          <p class="estado" role="status"></p>
        </form>
      </section>
    </div>
  </div>
</main>
<script>window.CONFIG = {conf};</script>
<script src="../static/admin.js" defer></script>
</body></html>
"""


def ics_texto(t):
    return str(t).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def ics_plegar(linea):
    datos = linea.encode("utf-8")
    if len(datos) <= 75:
        return linea
    partes, actual = [], b""
    for ch in linea:
        b = ch.encode("utf-8")
        if len(actual) + len(b) > (75 if not partes else 74):
            partes.append(actual.decode("utf-8"))
            actual = b""
        actual += b
    partes.append(actual.decode("utf-8"))
    return "\r\n ".join(partes)


def ics(pubs, cfg, nombre):
    host = re.sub(r"^https?://", "", cfg["url_base"]) or "sumapaz-en-red"
    ahora = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lineas = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Sumapaz en Red//Calendario editorial//ES",
              "CALSCALE:GREGORIAN", "METHOD:PUBLISH", f"X-WR-CALNAME:{ics_texto(nombre)}",
              f"X-WR-TIMEZONE:{cfg['zona_horaria']}"]
    for p in pubs:
        l = cfg["lineas"][p["linea"]]
        url = f"{cfg['url_base']}/p/{p['id']}/"
        lineas += ["BEGIN:VEVENT", f"UID:{p['id']}@{host}", f"DTSTAMP:{ahora}",
                   f"DTSTART:{p['inicio_utc'].strftime('%Y%m%dT%H%M%SZ')}",
                   f"DURATION:PT{int(cfg.get('duracion_minutos', 30))}M",
                   f"SUMMARY:{ics_texto('[' + l['nombre'] + '] ' + p['titulo'])}",
                   f"DESCRIPTION:{ics_texto(p['formato'] + ' · ' + p['texto'] + chr(10) + chr(10) + url)}",
                   f"CATEGORIES:{ics_texto(l['nombre'])}", f"URL:{url}", "END:VEVENT"]
    lineas.append("END:VCALENDAR")
    return "\r\n".join(ics_plegar(x) for x in lineas) + "\r\n"


# --------------------------------------------------------------------------- principal

def escribir(ruta, contenido, binario=False):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    (ruta.write_bytes if binario else lambda c: ruta.write_text(c, encoding="utf-8"))(contenido)


def main():
    cfg = cargar_config()
    tz = ZoneInfo(cfg["zona_horaria"]) if ZoneInfo else timezone(timedelta(hours=-5))
    pubs = normalizar(leer_fuente(cfg["fuente_datos"]), cfg)
    for p in pubs:
        hh, mm = map(int, p["hora"].split(":"))
        inicio = datetime(p["fecha"].year, p["fecha"].month, p["fecha"].day, hh, mm, tzinfo=tz)
        p["inicio_iso"] = inicio.isoformat()
        p["inicio_utc"] = inicio.astimezone(timezone.utc)

    if SALIDA.exists():
        shutil.rmtree(SALIDA)
    SALIDA.mkdir()
    shutil.copytree(RAIZ / "static", SALIDA / "static", ignore=shutil.ignore_patterns("fuentes"))
    preparar_imagenes(pubs, cfg)

    escribir(SALIDA / "index.html", pagina_inicio(pubs, cfg))
    for i, p in enumerate(pubs):
        ant = pubs[i - 1] if i > 0 else None
        sig = pubs[i + 1] if i + 1 < len(pubs) else None
        escribir(SALIDA / "p" / p["id"] / "index.html", pagina_pub(p, ant, sig, cfg))
        escribir(SALIDA / "p" / p["id"] / "evento.ics", ics([p], cfg, p["titulo"]))
    escribir(SALIDA / "embed" / "index.html", pagina_embed(pubs, cfg))
    escribir(SALIDA / "admin" / "index.html", pagina_admin(cfg))
    escribir(SALIDA / "calendario.ics", ics(pubs, cfg, f"{cfg['sitio']} · {cfg['institucion']}"))

    datos = {
        "sitio": cfg["sitio"], "institucion": cfg["institucion"], "url": cfg["url_base"] + "/",
        "generado": datetime.now(tz).isoformat(timespec="seconds"), "zona_horaria": cfg["zona_horaria"],
        "lineas": cfg["lineas"],
        "publicaciones": [{
            "id": p["id"], "fecha": p["fecha"].isoformat(), "hora": p["hora"], "inicio": p["inicio_iso"],
            "linea": p["linea"], "linea_nombre": cfg["lineas"][p["linea"]]["nombre"], "formato": p["formato"],
            "titulo": p["titulo"], "texto": p["texto"], "hashtags": p["hashtags"],
            "imagen": p.get("imagen_abs") or None,
            "imagenes": [x if x.startswith("http") else f"{cfg['url_base']}/{x.lstrip('/')}" for x in p["imagenes"]],
            "imagen_compartir": p["og_abs"],
            "url": f"{cfg['url_base']}/p/{p['id']}/", "enlace_facebook": p["enlace"] or None, "estado": p["estado"],
        } for p in pubs],
    }
    escribir(SALIDA / "publicaciones.json", json.dumps(datos, ensure_ascii=False, indent=1))

    escribir(SALIDA / "_headers", "\n".join([
        "/*", "  X-Content-Type-Options: nosniff", "  Referrer-Policy: strict-origin-when-cross-origin", "",
        "/publicaciones.json", "  Access-Control-Allow-Origin: *", "  Cache-Control: public, max-age=300", "",
        "/calendario.ics", "  Access-Control-Allow-Origin: *", "  Content-Type: text/calendar; charset=utf-8", "",
        "/admin/*", "  X-Robots-Tag: noindex, nofollow", ""]))
    escribir(SALIDA / "robots.txt", f"User-agent: *\nDisallow: /admin/\nSitemap: {cfg['url_base']}/sitemap.xml\n")
    urls = [f"{cfg['url_base']}/"] + [f"{cfg['url_base']}/p/{p['id']}/" for p in pubs]
    escribir(SALIDA / "sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
             + "".join(f"<url><loc>{esc(u)}</loc></url>" for u in urls) + "</urlset>\n")
    base = cfg["url_base"] + "/"
    escribir(SALIDA / "404.html", cabeza(cfg, "Página no encontrada", "", base, "", base)
             + f'<body>{encabezado(cfg, base)}<main class="ancho"><h1>No encontramos esa página</h1>'
               f'<p><a href="{esc(base)}">Volver al calendario</a></p></main></body></html>')

    print(f"Listo: {len(pubs)} publicaciones en {SALIDA.relative_to(RAIZ)}/"
          + (f" ({len(AVISOS)} avisos)" if AVISOS else ""))


if __name__ == "__main__":
    main()
