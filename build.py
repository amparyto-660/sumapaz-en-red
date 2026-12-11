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
import hashlib
import shutil
import subprocess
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
            "imagen", "video", "enlace", "estado", "responsable"]
EXT_IMG = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
EXT_VID = {".mp4", ".m4v", ".mov", ".webm", ".3gp"}   # p. ej. los videos descargados de WhatsApp
YOUTUBE = re.compile(r"(?:youtu\.be/|youtube(?:-nocookie)?\.com/(?:watch\?(?:.*&)?v=|shorts/|live/|embed/))([A-Za-z0-9_-]{11})")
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
    cfg["fuente_datos"] = os.environ.get("FUENTE_DATOS") or cfg.get("fuente_datos") or "datos/publicaciones.xlsx"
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


def ver(rel):
    """«?v=…» según el contenido del archivo: cada actualización obliga al navegador a bajar la nueva versión."""
    try:
        return "?v=" + hashlib.md5((RAIZ / rel).read_bytes()).hexdigest()[:8]
    except OSError:
        return ""


def orden_natural(ruta):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", ruta.name)]


def es_video(v):
    return Path(urllib.parse.urlparse(v).path).suffix.lower() in EXT_VID


def expandir_imagenes(valores, pid):
    """Cada valor puede ser una URL, un archivo del sitio o una carpeta.
    De una carpeta se toman sus fotos y sus videos MP4, en orden de nombre."""
    lista, carpetas, videos = [], [], []
    for v in valores:
        if v.startswith("http"):
            (videos if es_video(v) else lista).append(v)
            continue
        rel = v.strip().lstrip("/").replace("\\", "/")
        ruta = RAIZ / rel
        if rel.endswith("/") or ruta.is_dir():
            base = rel.rstrip("/")
            carpetas.append(base + "/")
            if ruta.is_dir():
                archivos = sorted((x for x in ruta.iterdir() if x.is_file() and not x.name.startswith(".")),
                                  key=orden_natural)
                lista += [f"{base}/{x.name}" for x in archivos if x.suffix.lower() in EXT_IMG]
                videos += [f"{base}/{x.name}" for x in archivos if x.suffix.lower() in EXT_VID]
            continue
        if ruta.is_file():
            (videos if es_video(rel) else lista).append(rel)
        else:
            aviso(f"{pid}: no encuentro la imagen «{v}».")
    return lista, carpetas, videos


def videos_de(texto, pid):
    """Columna «video»: enlaces de YouTube y, también, rutas o URL de archivos MP4."""
    youtube, archivos = [], []
    for v in [x.strip() for x in re.split(r"[\s|]+", texto or "") if x.strip()]:
        m = YOUTUBE.search(v)
        if m:
            youtube.append(m.group(1))
        elif es_video(v):
            rel = v if v.startswith("http") else v.lstrip("/").replace("\\", "/")
            if rel.startswith("http") or (RAIZ / rel).is_file():
                archivos.append(rel)
            else:
                aviso(f"{pid}: no encuentro el video «{v}».")
        else:
            aviso(f"{pid}: «{v}» no es un enlace de YouTube ni un video MP4; se omite.")
    return youtube, archivos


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
        imagenes, carpetas, videos_carpeta = expandir_imagenes(
            [x.strip() for x in re.split(r"\s*\|\s*|\n", fila.get("imagen", "")) if x.strip()], pid)
        videos, videos_columna = videos_de(fila.get("video", ""), pid)
        pubs.append({
            "id": pid, "fecha": f, "hora": parse_hora(fila.get("hora")), "linea": linea,
            "formato": formato, "titulo": titulo, "texto": fila.get("texto", ""),
            "hashtags": etiquetas, "imagen": imagenes[0] if imagenes else "", "imagenes": imagenes,
            "carpetas": carpetas, "videos": videos,
            "archivos_video": list(dict.fromkeys(videos_columna + videos_carpeta)), "enlace": fila.get("enlace", ""),
            "estado": estado or "programado", "responsable": fila.get("responsable", ""),
        })
    pubs.sort(key=lambda p: (p["fecha"], p["hora"]))
    return pubs


# --------------------------------------------------------------------------- imágenes

def version_web(rel, Image, ImageOps):
    """Copia liviana para conexiones lentas: máx. 1600 px, JPEG progresivo; respeta la rotación del celular."""
    origen = RAIZ / rel
    if origen.suffix.lower() == ".gif" or (origen.suffix.lower() == ".png" and origen.stat().st_size <= 800_000):
        return rel
    destino = SALIDA / "media" / Path(rel).with_suffix(".jpg")
    destino.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(origen) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((1600, 1600), Image.LANCZOS)
        im.save(destino, "JPEG", quality=82, optimize=True, progressive=True)
    return destino.relative_to(SALIDA).as_posix()


def ffmpeg_exe():
    """ffmpeg de imageio-ffmpeg (viene con pip) o el del sistema; None si no hay."""
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return shutil.which("ffmpeg")


def version_video(rel, ffmpeg, Image):
    """Deja el video listo para el celular: MP4 (H.264 + AAC) que empieza a reproducirse mientras
    descarga, máximo 1280 px, y una imagen de portada tomada del propio video."""
    origen = RAIZ / rel
    destino = SALIDA / "media" / Path(rel).with_suffix(".mp4")
    destino.parent.mkdir(parents=True, exist_ok=True)
    info = {"src": destino.relative_to(SALIDA).as_posix(), "poster": None, "seg": 0, "bytes": 0, "ancho": 0, "alto": 0}
    if not ffmpeg:
        destino = destino.with_suffix(origen.suffix.lower())
        shutil.copy2(origen, destino)
        info.update(src=destino.relative_to(SALIDA).as_posix(), bytes=destino.stat().st_size)
        return info
    sonda = subprocess.run([ffmpeg, "-hide_banner", "-i", str(origen)], capture_output=True, text=True).stderr
    vcod = re.search(r"Video: (\w+)", sonda)
    if not vcod:
        raise ValueError("el archivo no tiene video")
    acod = re.search(r"Audio: (\w+)", sonda)
    dur = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", sonda)
    if dur:
        info["seg"] = round(int(dur.group(1)) * 3600 + int(dur.group(2)) * 60 + float(dur.group(3)))
    cmd = [ffmpeg, "-y", "-v", "error", "-i", str(origen), "-map", "0:v:0", "-map", "0:a:0?"]
    if vcod.group(1) == "h264" and (not acod or acod.group(1) == "aac"):
        cmd += ["-c", "copy"]                      # WhatsApp ya lo entrega así: solo se reordena
    else:
        cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "27", "-pix_fmt", "yuv420p",
                "-vf", "scale='min(1280,iw)':'min(1280,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2",
                "-c:a", "aac", "-b:a", "96k"]
    subprocess.run(cmd + ["-movflags", "+faststart", str(destino)], check=True, capture_output=True)
    info["bytes"] = destino.stat().st_size
    poster = destino.with_name(destino.stem + "-portada.jpg")   # no choca con una foto 01.jpg junto a 01.mp4
    for inicio in ("0.5", "0"):
        r = subprocess.run([ffmpeg, "-y", "-v", "error", "-ss", inicio, "-i", str(destino), "-frames:v", "1",
                            "-vf", "scale='min(960,iw)':-2", "-q:v", "4", str(poster)], capture_output=True)
        if r.returncode == 0 and poster.exists() and poster.stat().st_size:
            info["poster"] = poster.relative_to(SALIDA).as_posix()
            if Image:
                with Image.open(poster) as im:
                    info["ancho"], info["alto"] = im.size
            break
    if info["seg"] > 180:
        aviso(f"«{rel}» dura más de 3 minutos: para videos largos conviene YouTube.")
    return info


def preparar_videos(pubs):
    """Videos MP4 propios (carpeta de la publicación o columna «video»)."""
    if not any(p["archivos_video"] for p in pubs):
        for p in pubs:
            p["videos_web"] = []
        return
    ffmpeg = ffmpeg_exe()
    if not ffmpeg:
        aviso("No encontré ffmpeg (pip install imageio-ffmpeg): los videos se copian sin optimizar y sin portada.")
    try:
        from PIL import Image
    except Exception:
        Image = None
    for p in pubs:
        p["videos_web"] = []
        for v in p["archivos_video"]:
            if v.startswith("http"):
                p["videos_web"].append({"src": v, "poster": None, "seg": 0, "bytes": 0, "ancho": 0, "alto": 0})
                continue
            try:
                p["videos_web"].append(version_video(v, ffmpeg, Image))
            except Exception as e:
                aviso(f"{p['id']}: no pude preparar el video «{v}» ({e}); se omite.")


def preparar_imagenes(pubs, cfg):
    """Versiones web de las fotos y una tarjeta og/<id>.png por publicación (con Pillow)."""
    destino = SALIDA / "og"
    destino.mkdir(parents=True, exist_ok=True)
    try:
        sys.path.insert(0, str(RAIZ))
        import graficos
        from PIL import Image, ImageOps
    except Exception:
        graficos = Image = ImageOps = None
        aviso("Pillow no está instalado: se usan las fotos originales y las tarjetas genéricas por línea.")
    for p in pubs:
        l = cfg["lineas"][p["linea"]]
        web = []
        for img in p["imagenes"]:
            if img.startswith("http") or not Image:
                web.append(img)
                continue
            try:
                web.append(version_web(img, Image, ImageOps))
            except Exception as e:
                aviso(f"{p['id']}: no pude procesar «{img}» ({e}); se omite.")
        p["imagenes_web"] = web
        img = p["imagen"]
        p["imagen_abs"] = (img if img.startswith("http") else f"{cfg['url_base']}/{web[0]}") if web else ""
        if graficos:
            fondo = None
            portada = next((v["poster"] for v in p.get("videos_web", []) if v["poster"]), None)
            fuente = img or (f"https://i.ytimg.com/vi/{p['videos'][0]}/hqdefault.jpg" if p["videos"] else "")
            if not img and portada:
                fuente = str(SALIDA / portada)
            if fuente:
                try:
                    if fuente.startswith(str(SALIDA)):
                        fondo = Image.open(fuente)
                    elif fuente.startswith("http"):
                        req = urllib.request.Request(fuente, headers={"User-Agent": "sumapaz-en-red/1.0"})
                        with urllib.request.urlopen(req, timeout=30) as r:
                            fondo = Image.open(io.BytesIO(r.read()))
                    else:
                        fondo = Image.open(RAIZ / fuente)
                    fondo.load()
                    fondo = ImageOps.exif_transpose(fondo)
                except Exception as e:
                    aviso(f"{p['id']}: no pude abrir la imagen para la tarjeta ({e}); se usa la tarjeta sin foto.")
                    fondo = None
            detalle = f"{fecha_larga(p['fecha'], con_anio=False).capitalize()} · {p['formato']}"
            try:
                graficos.tarjeta_og(destino / f"{p['id']}.png", p["titulo"], detalle, l["nombre"], l["color"],
                                    cfg.get("firma_corta") or cfg["sitio"], fondo)
                p["og_rel"] = f"og/{p['id']}.png"
            except graficos.Choque as e:
                aviso(f"{p['id']}: la tarjeta no se pudo componer ({e}); se usa la de la línea.")
                p["og_rel"] = f"static/og/{p['linea']}.png"
            p["og_dims"] = True
        else:
            p["og_dims"] = not img
            p["og_rel"] = web[0] if web and not img.startswith("http") else f"static/og/{p['linea']}.png"
        p["og_abs"] = (img if (img.startswith("http") and not graficos)
                       else f"{cfg['url_base']}/{p['og_rel']}")


def faltantes(p):
    """Qué le falta a una publicación según su formato."""
    fmt, n = sin_tildes(p["formato"]), len(p["imagenes"])
    con_video = bool(p["videos"] or p.get("archivos_video"))
    if fmt in ("reel", "video") and not con_video:
        return "Falta el video: enlace de YouTube o MP4 en su carpeta"
    if fmt == "en vivo" and not con_video:
        return "Después de la transmisión, pega el enlace del video"
    if fmt == "carrusel" and n < 2:
        return f"Faltan fotos: tiene {n}, necesita al menos 2"
    if fmt in ("foto", "infografia", "story") and n < 1:
        return "Falta la foto"
    return ""


# --------------------------------------------------------------------------- piezas HTML

ICONOS = {
    "calendario": '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3.5" y="5" width="17" height="15" rx="2.5" fill="none" stroke="currentColor" stroke-width="2"/><path d="M3.5 10h17M8 3v4M16 3v4" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
    "copiar": '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="8" y="8" width="12" height="12" rx="2" fill="none" stroke="currentColor" stroke-width="2"/><path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2" fill="none" stroke="currentColor" stroke-width="2"/></svg>',
    "enlace": '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
    "compartir": '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="18" cy="5" r="2.5" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="6" cy="12" r="2.5" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="18" cy="19" r="2.5" fill="none" stroke="currentColor" stroke-width="2"/><path d="M8.2 10.8l7.6-4.4M8.2 13.2l7.6 4.4" stroke="currentColor" stroke-width="2"/></svg>',
    "izq": '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 5l-7 7 7 7" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    "der": '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5l7 7-7 7" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    "camara": '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8h3l2-3h6l2 3h3v11H4z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/><circle cx="12" cy="13" r="3.2" fill="none" stroke="currentColor" stroke-width="2"/></svg>',
    "play": '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="3" fill="none" stroke="currentColor" stroke-width="2"/><path d="M10 9l5 3-5 3z" fill="currentColor"/></svg>',
    "mapa": '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0C18.5 15.4 12 21 12 21z" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="12" cy="10" r="2.4" fill="currentColor"/></svg>',
}

MONTANAS = ('<svg class="horizonte" viewBox="0 0 1200 90" preserveAspectRatio="none" aria-hidden="true">'
            '<path d="M0 90V52l90-30 70 24 110-40 120 46 90-20 140 34 110-50 130 44 90-18 120 26 130-30v102z" fill="#98AFB4"/>'
            '<path d="M0 90V66l120-18 100 22 140-30 110 30 150-22 120 24 140-28 110 22 110-12 100 16v40z" fill="#76987E"/>'
            '<path d="M0 90V78l160-10 140 12 170-14 150 12 160-10 140 10 140-8 140 8v12z" fill="#46704F"/></svg>')

MARCA = ('<svg class="marca-icono" viewBox="0 0 40 26" aria-hidden="true">'
         '<path d="M0 26 11 8l7 10 9-18 13 26z" fill="#1E3A2C"/><path d="M0 26 14 15l7 7 9-10 10 14z" fill="#5B8C5A"/>'
         '<circle cx="33" cy="5" r="3" fill="#E9B62B"/></svg>')


def estilos_lineas(cfg):
    return "<style>" + "".join(f".l-{k}{{--c:{v['color']}}}" for k, v in cfg["lineas"].items()) + "</style>"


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
<meta name="theme-color" content="#1E3A2C">
<link rel="icon" href="{raiz}static/favicon.svg" type="image/svg+xml">
<link rel="preload" href="{raiz}static/fuentes-web/atkinson-400.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="{raiz}static/fuentes-web/atkinson-700.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{raiz}static/estilos.css{ver('static/estilos.css')}">
{estilos_lineas(cfg)}
{extra}
</head>
"""


def encabezado(cfg, raiz):
    return f"""<a class="saltar" href="#contenido">Saltar al contenido</a>
<header class="sitio">
  <div class="sitio-barra">
    <a class="marca" href="{raiz}index.html">{MARCA}
      <span class="marca-texto"><strong>{esc(cfg['sitio'])}</strong><span>{esc(cfg['institucion'])}</span></span>
    </a>
    <a class="boton boton-claro suscribir" href="{raiz}calendario.ics" aria-label="Suscribirse al calendario">{ICONOS['calendario']}<span>Suscribirse</span></a>
  </div>
</header>"""


def pie(cfg, raiz):
    fb = (f'<li><a href="{esc(cfg["facebook_pagina"])}" rel="noopener">Página de Facebook del colegio</a></li>'
          if cfg.get("facebook_pagina") else "")
    return f"""<footer class="pie">
  {MONTANAS}
  <div class="pie-contenido">
    <p class="pie-lema"><strong>{esc(cfg['sitio'])}</strong>. {esc(cfg['lema'])}.</p>
    <p>{esc(cfg['institucion'])}, {esc(cfg['lugar'])}.</p>
    <ul class="pie-enlaces">
      {f'<li><a href="{esc(enlaces_mapa(cfg)[1])}" target="_blank" rel="noopener">Cómo llegar al colegio</a></li>' if cfg.get("ubicacion") else ""}
      <li><a href="{raiz}calendario.ics">Agregar todo el calendario a Google Calendar u Outlook</a></li>
      <li><a href="{raiz}embed/index.html">Mostrar las próximas publicaciones en otra página</a></li>
      <li><a href="{raiz}publicaciones.json">Datos abiertos (JSON)</a></li>
      {fb}
      <li><a href="{raiz}admin/index.html" rel="nofollow">Administrar publicaciones</a> · <a href="{raiz}admin/contenido.html" rel="nofollow">Qué fotos y videos faltan</a></li>
    </ul>
  </div>
</footer>"""


def material(p):
    """Fotos y videos que ya tiene la publicación (no el formato planeado)."""
    fotos = len(p.get("imagenes_web") or p.get("imagenes") or [])
    videos = len(p.get("videos") or []) + len(p.get("videos_web") or [])
    clases = " ".join(x for x, n in (("fotos", fotos), ("video", videos)) if n)
    partes = ([f"{fotos} foto" + ("s" if fotos != 1 else "")] if fotos else []) + \
             ([f"{videos} video" + ("s" if videos != 1 else "")] if videos else [])
    return fotos, videos, clases, ", ".join(partes)


def iconos_material(p):
    fotos, videos, _, texto = material(p)
    if not texto:
        return ""
    return (f'<span class="mat" aria-hidden="true">'
            + (f'{ICONOS["camara"]}{fotos}' if fotos else "") + (f'{ICONOS["play"]}{videos}' if videos else "")
            + f'</span><span class="sr">, {texto}</span>')


def evento(p, cfg, raiz=""):
    l = cfg["lineas"][p["linea"]]
    return (f'<a class="evento l-{p["linea"]}" href="{raiz}p/{p["id"]}/index.html" data-linea="{p["linea"]}" '
            f'data-formato="{esc(p["formato"])}" data-material="{material(p)[2]}">'
            f'<span class="evento-meta">{hora_12(p["hora"])} · {esc(p["formato"])}{iconos_material(p)}</span>'
            f'<span class="evento-titulo">{esc(p["titulo"])}</span>'
            f'<span class="sr">, línea {esc(l["nombre"])}</span></a>')


def tarjeta_lista(p, cfg, raiz=""):
    l = cfg["lineas"][p["linea"]]
    return (f'<li><a class="fila-evento l-{p["linea"]}" href="{raiz}p/{p["id"]}/index.html" data-linea="{p["linea"]}" '
            f'data-formato="{esc(p["formato"])}" data-material="{material(p)[2]}">'
            f'<span class="fila-hora">{hora_12(p["hora"])}</span>'
            f'<span class="fila-cuerpo"><span class="fila-titulo">{esc(p["titulo"])}</span>'
            f'<span class="fila-meta"><span class="punto"></span>{esc(l["nombre"])} <span class="sep">/</span> {esc(p["formato"])}'
            + (f' <span class="sep">/</span> <span class="fila-mat">{esc(material(p)[3])}</span>' if material(p)[3] else "") + '</span></span>'
            f'{ICONOS["der"]}</a></li>')


def mes_html(anio, mes, pubs, cfg):
    import calendar
    por_dia = {}
    for p in pubs:
        por_dia.setdefault(p["fecha"], []).append(p)
    semanas = calendar.Calendar(firstweekday=0).monthdatescalendar(anio, mes)
    celdas = []
    for semana in semanas:
        for d in semana:
            if d.month != mes:
                celdas.append('<div class="dia fuera" aria-hidden="true"></div>')
                continue
            items = por_dia.get(d, [])
            finde = " finde" if d.weekday() >= 5 else ""
            etiqueta = f"{fecha_larga(d, con_anio=False)}: " + (
                f"{len(items)} publicación" + ("es" if len(items) != 1 else "") if items else "sin publicaciones")
            numero = (f'<a class="num" href="#d-{d.isoformat()}" aria-label="{esc(etiqueta)}" '
                      f'data-dia="{esc(fecha_larga(d, con_anio=False))}">{d.day}</a>' if items
                      else f'<span class="num" aria-label="{esc(etiqueta)}">{d.day}</span>')
            puntos = "".join(f'<span class="punto l-{p["linea"]}" data-linea="{p["linea"]}" data-formato="{esc(p["formato"])}" '
                             f'data-material="{material(p)[2]}"></span>'
                             for p in items[:4])
            eventos = "".join(f"<li>{evento(p, cfg)}</li>" for p in items)
            celdas.append(f'<div class="dia{finde}" data-fecha="{d.isoformat()}">{numero}'
                          f'<span class="puntos" aria-hidden="true">{puntos}</span>'
                          f'<ul class="eventos">{eventos}</ul></div>')
    cab = "".join(f'<div class="cab{" finde" if i >= 5 else ""}" aria-hidden="true"><span class="largo">{d}</span><span class="corto">{d[:3]}</span></div>'
                  for i, d in enumerate(DIAS))
    grupos = []
    for d in sorted(k for k in por_dia if k.month == mes and k.year == anio):
        items = "".join(tarjeta_lista(p, cfg) for p in por_dia[d])
        grupos.append(f'<section class="dia-lista" id="d-{d.isoformat()}" data-fecha="{d.isoformat()}">'
                      f'<h3><span class="dl-num">{d.day}</span><span class="dl-dia">{DIAS[d.weekday()]}</span></h3>'
                      f'<ul>{items}</ul></section>')
    del_mes = [p for p in pubs if p["fecha"].year == anio and p["fecha"].month == mes]
    vivos = sum(1 for p in del_mes if sin_tildes(p["formato"]) == "en vivo")
    resumen = f"{len(del_mes)} publicaciones" + (f", {vivos} transmisiones en vivo" if vivos else "")
    return f"""<section class="mes" data-mes="{anio}-{mes:02d}" data-nombre="{MESES[mes - 1].capitalize()}" data-anio="{anio}" data-resumen="{esc(resumen)}" hidden>
  <h2 class="sr">{MESES[mes - 1].capitalize()} de {anio}</h2>
  <div class="tablero">
    <div class="rejilla">{cab}{''.join(celdas)}</div>
  </div>
  <div class="agenda">{''.join(grupos)}</div>
  <p class="sin-resultados" hidden>No hay publicaciones con estos filtros. <button type="button" class="enlace limpiar">Mostrar todas</button></p>
</section>"""


def enlaces_mapa(cfg):
    u = cfg.get("ubicacion") or {}
    consulta = u.get("consulta_mapa") or u.get("nombre") or ""
    q = urllib.parse.quote(consulta)
    abrir = u.get("enlace_maps") or f"https://www.google.com/maps/search/?api=1&query={q}"
    llegar = f"https://www.google.com/maps/dir/?api=1&destination={q}"
    incrustar = f"https://maps.google.com/maps?q={q}&z=14&output=embed"
    return abrir, llegar, incrustar


def seccion_ubicacion(cfg):
    u = cfg.get("ubicacion")
    if not u:
        return ""
    abrir, llegar, incrustar = enlaces_mapa(cfg)
    return f"""<section class="ubicacion" id="ubicacion" aria-labelledby="ubicacion-titulo">
      <div class="ubicacion-texto">
        <h2 id="ubicacion-titulo">Dónde estamos</h2>
        <p><strong>{esc(u.get('nombre', ''))}</strong></p>
        <p>{esc(u.get('detalle', ''))}</p>
        <div class="acciones">
          <a class="boton boton-principal" href="{esc(llegar)}" target="_blank" rel="noopener">{ICONOS['mapa']}<span>Cómo llegar</span></a>
          <a class="boton boton-claro" href="{esc(abrir)}" target="_blank" rel="noopener"><span>Abrir en Google Maps</span></a>
        </div>
      </div>
      <div class="mapa" data-src="{esc(incrustar)}">
        <button type="button" class="mapa-cargar">{ICONOS['mapa']}<span>Mostrar el mapa aquí</span><small>Usa datos móviles: cárgalo solo si lo necesitas.</small></button>
      </div>
    </section>"""


# --------------------------------------------------------------------------- páginas

def pagina_inicio(pubs, cfg):
    meses = sorted({(p["fecha"].year, p["fecha"].month) for p in pubs})
    cuenta = {k: sum(1 for p in pubs if p["linea"] == k) for k in cfg["lineas"]}
    filtros = "".join(
        f'<button type="button" class="filtro l-{k}" aria-pressed="true" data-linea="{k}">'
        f'<span class="punto"></span>{esc(l["nombre"])}<span class="cuenta" aria-hidden="true">{cuenta[k]}</span></button>'
        for k, l in cfg["lineas"].items())
    opciones = "".join(f'<option>{esc(f)}</option>' for f in cfg.get("formatos", []))
    secciones = "".join(mes_html(a, m, pubs, cfg) for a, m in meses) or "<p>Aún no hay publicaciones.</p>"
    leyenda = "".join(f'<li class="l-{k}"><span class="punto"></span><span><strong>{esc(l["nombre"])}.</strong> '
                      f'{esc(l["descripcion"].split(": ", 1)[-1].capitalize())}</span></li>'
                      for k, l in cfg["lineas"].items())
    datos = json.dumps([{"id": p["id"], "f": p["fecha"].isoformat(), "h": p["hora"], "t": p["titulo"],
                         "l": p["linea"], "fo": p["formato"], "m": material(p)[2]} for p in pubs], ensure_ascii=False)
    primero = meses[0] if meses else (date.today().year, date.today().month)
    url = f"{cfg['url_base']}/"
    desc = f"Calendario editorial de {cfg['institucion']}: agenda escolar, aprendizajes, territorio, familias y momentos que dejan huella."
    og = f"{cfg['url_base']}/static/og/portada.png"
    return (cabeza(cfg, f"{cfg['sitio']}: calendario editorial", desc, url, og, "") + f"""<body>
{encabezado(cfg, "")}
<main id="contenido">
  <section class="portada">
    <div class="ancho portada-grid">
      <div class="portada-mes">
        <p class="portada-intro">Lo que el colegio publica en Facebook, día por día.</p>
        <h1 id="titulo-mes"><span class="mes-nombre">{MESES[primero[1] - 1].capitalize()}</span> <span class="mes-anio">{primero[0]}</span></h1>
        <div class="nav-mes">
          <button type="button" class="boton-icono" id="anterior" aria-label="Mes anterior">{ICONOS['izq']}</button>
          <button type="button" class="boton-icono" id="siguiente" aria-label="Mes siguiente">{ICONOS['der']}</button>
          <p class="mes-resumen" aria-live="polite"></p>
        </div>
      </div>
      <aside class="proximo" aria-labelledby="proximo-titulo">
        <h2 id="proximo-titulo">Lo próximo</h2>
        <ol class="proximo-lista"></ol>
        <p class="proximo-vacio" hidden>No hay publicaciones con estos filtros.</p>
      </aside>
    </div>
    {MONTANAS}
  </section>
  <div class="ancho">
    <div class="controles" role="group" aria-label="Filtrar publicaciones">
      <div class="filtros">{filtros}</div>
      <div class="controles-der">
        <label class="campo-formato">Formato <select id="formato"><option value="">Todos</option>{opciones}</select></label>
        <label class="campo-formato">Material <select id="material"><option value="">Todo</option>
          <option value="fotos">Con fotos</option><option value="video">Con video</option>
          <option value="sin">Sin fotos ni video</option></select></label>
        <div class="vista" role="group" aria-label="Vista">
          <button type="button" data-vista="calendario" aria-pressed="true">Calendario</button>
          <button type="button" data-vista="lista" aria-pressed="false">Lista</button>
        </div>
      </div>
    </div>
    {secciones}
    {seccion_ubicacion(cfg)}
    <section class="leyenda" aria-labelledby="leyenda-titulo">
      <h2 id="leyenda-titulo">Las cinco líneas de comunicación</h2>
      <ul>{leyenda}</ul>
    </section>
  </div>
</main>
{pie(cfg, "")}
<script type="application/json" id="datos">{datos}</script>
<script src="static/app.js{ver('static/app.js')}" defer></script>
</body>
</html>
""")


def parrafos(texto):
    texto = esc(texto)
    texto = re.sub(r"(https?://[^\s<]+)", r'<a href="\1" rel="noopener">\1</a>', texto)
    return "".join(f"<p>{b.replace(chr(10), '<br>')}</p>" for b in re.split(r"\n\s*\n", texto) if b.strip())


def duracion(seg):
    return f"{seg // 60}:{seg % 60:02d}" if seg else ""


def megas(n):
    return f"{n / 1_000_000:.1f} MB".replace(".", ",") if n else ""


def pagina_pub(p, anterior, siguiente, cfg):
    l = cfg["lineas"][p["linea"]]
    raiz = "../../"
    url = f"{cfg['url_base']}/p/{p['id']}/"
    desc = recortar(f"{fecha_larga(p['fecha'], con_anio=False).capitalize()}. {p['texto']}", 200)
    titulo = f"{p['titulo']} | {cfg['sitio']}"

    def fuente_img(x):
        return x if x.startswith("http") else raiz + x.lstrip("/")

    fotos_web = p.get("imagenes_web") or []
    bloques = []
    total_videos = len(p["videos"]) + len(p.get("videos_web", []))
    for k, vid in enumerate(p["videos"], 1):
        rotulo = "Ver el video" + (f" {k}" if total_videos > 1 else "")
        bloques.append(
            f'<div class="video" data-youtube="{vid}" data-titulo="{esc(p["titulo"])}">'
            f'<a class="video-enlace" href="https://www.youtube.com/watch?v={vid}" target="_blank" rel="noopener">'
            f'<img src="https://i.ytimg.com/vi/{vid}/hqdefault.jpg" alt="" loading="lazy">'
            f'<span class="video-play" aria-hidden="true"><svg viewBox="0 0 68 48"><rect width="68" height="48" rx="12" fill="#1E3A2C" fill-opacity=".88"/><path d="M27 14l18 10-18 10z" fill="#fff"/></svg></span>'
            f'<span class="video-rotulo">{rotulo}</span></a></div>')
    for k, v in enumerate(p.get("videos_web", []), len(p["videos"]) + 1):
        detalle = [x for x in (duracion(v["seg"]), megas(v["bytes"])) if x]
        rotulo = ("Ver el video" + (f" {k}" if total_videos > 1 else "")
                  + (f" ({', '.join(detalle)})" if detalle else ""))
        src = fuente_img(v["src"])
        portada = (fuente_img(v["poster"]) if v["poster"]
                   else fuente_img(fotos_web[0]) if fotos_web else raiz + p["og_rel"])
        vertical = v["alto"] > v["ancho"] > 0
        forma = (f' style="aspect-ratio: {v["ancho"]} / {v["alto"]}'
                 + (f'; --r: {v["ancho"] / v["alto"]:.4f}' if vertical else "") + '"') if v["ancho"] else ""
        bloques.append(
            f'<div class="video video-archivo{" video-vertical" if vertical else ""}"{forma} '
            f'data-src="{esc(src)}" data-poster="{esc(portada)}" data-titulo="{esc(p["titulo"])}">'
            f'<a class="video-enlace" href="{esc(src)}">'
            f'<img src="{esc(portada)}" alt="" loading="lazy">'
            f'<span class="video-play" aria-hidden="true"><svg viewBox="0 0 68 48"><rect width="68" height="48" rx="12" fill="#1E3A2C" fill-opacity=".88"/><path d="M27 14l18 10-18 10z" fill="#fff"/></svg></span>'
            f'<span class="video-rotulo">{esc(rotulo)}</span></a></div>')
    if len(fotos_web) > 1:
        n = len(fotos_web)
        fotos = "".join(f'<li class="diapo" aria-roledescription="diapositiva" aria-label="{i} de {n}">'
                        f'<img src="{esc(fuente_img(x))}" alt="{esc(p["titulo"])}, imagen {i} de {n}" '
                        f'loading="{"eager" if i == 1 and not bloques else "lazy"}"></li>'
                        for i, x in enumerate(fotos_web, 1))
        puntos = "".join(f'<button type="button" class="carrusel-punto" aria-label="Ver imagen {i}" '
                         f'aria-current="{"true" if i == 1 else "false"}" data-i="{i - 1}"></button>' for i in range(1, n + 1))
        bloques.append(f'<div class="carrusel" aria-roledescription="carrusel" aria-label="Imágenes de la publicación">'
                       f'<ul class="carrusel-pista" tabindex="0">{fotos}</ul>'
                       f'<div class="carrusel-controles">'
                       f'<button type="button" class="boton-icono carrusel-ant" aria-label="Imagen anterior">{ICONOS["izq"]}</button>'
                       f'<span class="carrusel-contador" aria-live="polite">1 de {n}</span>'
                       f'<div class="carrusel-puntos">{puntos}</div>'
                       f'<button type="button" class="boton-icono carrusel-sig" aria-label="Imagen siguiente">{ICONOS["der"]}</button>'
                       f'</div></div>')
    elif fotos_web:
        bloques.append(f'<figure class="foto"><img src="{esc(fuente_img(fotos_web[0]))}" alt="{esc(p["titulo"])}"></figure>')
    if not bloques:
        bloques.append(f'<figure class="foto tarjeta"><img src="{raiz}{esc(p["og_rel"])}" alt=""></figure>')
    media = "".join(bloques)

    etiquetas = "".join(f'<li>{esc(t)}</li>' for t in p["hashtags"])
    texto_fb = p["texto"] + ("\n\n" + " ".join(p["hashtags"]) if p["hashtags"] else "")
    fb_real = (f'<a class="boton boton-claro" href="{esc(p["enlace"])}" rel="noopener">Ver en Facebook</a>'
               if p["enlace"] else "")
    q = urllib.parse.quote
    compartir_txt = f"{p['titulo']}: {cfg['sitio']}"

    def vecino(v, clase, rotulo):
        if not v:
            return '<span></span>'
        return (f'<a class="vecino {clase} l-{v["linea"]}" href="{raiz}p/{v["id"]}/index.html">'
                f'<span class="vecino-rotulo">{rotulo}</span>'
                f'<span class="vecino-fecha">{fecha_larga(v["fecha"], con_anio=False).capitalize()}</span>'
                f'<span class="vecino-titulo">{esc(v["titulo"])}</span></a>')

    return (cabeza(cfg, titulo, desc, url, p["og_abs"], raiz, "article",
                   f'<meta property="article:published_time" content="{p["inicio_iso"]}">'
                   f'<meta property="article:section" content="{esc(l["nombre"])}">', p["og_dims"]) + f"""<body>
{encabezado(cfg, raiz)}
<main id="contenido" class="ancho">
  <nav class="migas" aria-label="Ruta"><a href="{raiz}index.html#{p['fecha'].strftime('%Y-%m')}">{ICONOS['izq']}{MESES[p['fecha'].month - 1].capitalize()} de {p['fecha'].year}</a></nav>
  <article class="pub l-{p['linea']}">
    <div class="pub-media">{media}</div>
    <div class="pub-cuerpo">
      <p class="pub-linea"><span class="pastilla"><span class="punto"></span>{esc(l['nombre'])}</span><span class="pub-formato">{esc(p['formato'])}</span></p>
      <h1>{esc(p['titulo'])}</h1>
      <div class="cuando">
        <span class="fecha-tile" aria-hidden="true"><span class="ft-dia">{p['fecha'].day}</span><span class="ft-mes">{MESES[p['fecha'].month - 1][:3]}</span></span>
        <p><time datetime="{p['inicio_iso']}"><strong>{fecha_larga(p['fecha']).capitalize()}</strong><span>{hora_12(p['hora'])}</span></time></p>
      </div>
      <div class="texto">{parrafos(p['texto'])}</div>
      <ul class="tags" aria-label="Hashtags">{etiquetas}</ul>
      <div class="acciones">
        <button type="button" class="boton boton-principal copiar-texto">{ICONOS['copiar']}<span>Copiar texto para Facebook</span></button>
        <a class="boton boton-claro" href="evento.ics" download>{ICONOS['calendario']}<span>Agregar a mi calendario</span></a>
        {fb_real}
      </div>
      <p class="estado-copia" role="status"></p>
      <textarea class="texto-facebook" hidden>{esc(texto_fb)}</textarea>
      <section class="compartir" aria-labelledby="compartir-titulo" data-url="{esc(url)}" data-texto="{esc(compartir_txt)}">
        <h2 id="compartir-titulo">Compartir el enlace</h2>
        <p>Al pegarlo en cualquier red aparece una tarjeta con la imagen, el título y la fecha.</p>
        <div class="redes">
          <a class="red" href="https://www.facebook.com/sharer/sharer.php?u={q(url)}" target="_blank" rel="noopener">Facebook</a>
          <a class="red" href="https://wa.me/?text={q(compartir_txt + ' ' + url)}" target="_blank" rel="noopener">WhatsApp</a>
          <a class="red" href="https://t.me/share/url?url={q(url)}&amp;text={q(compartir_txt)}" target="_blank" rel="noopener">Telegram</a>
          <a class="red" href="https://twitter.com/intent/tweet?text={q(compartir_txt)}&amp;url={q(url)}" target="_blank" rel="noopener">X</a>
          <a class="red" href="https://www.linkedin.com/sharing/share-offsite/?url={q(url)}" target="_blank" rel="noopener">LinkedIn</a>
          <button type="button" class="red copiar-enlace">{ICONOS['enlace']}<span>Copiar enlace</span></button>
          <button type="button" class="red nativo" hidden>{ICONOS['compartir']}<span>Más opciones</span></button>
        </div>
      </section>
    </div>
  </article>
  <nav class="vecinos" aria-label="Otras publicaciones">{vecino(anterior, 'ant', 'Anterior')}{vecino(siguiente, 'sig', 'Siguiente')}</nav>
</main>
{pie(cfg, raiz)}
<script src="{raiz}static/app.js{ver('static/app.js')}" defer></script>
</body>
</html>
""")


def pagina_embed(pubs, cfg):
    items = "".join(
        f'<li class="l-{p["linea"]}" data-fecha="{p["fecha"].isoformat()}" data-linea="{p["linea"]}">'
        f'<a href="../p/{p["id"]}/index.html" target="_blank" rel="noopener">'
        f'<span class="fecha-tile pequeña" aria-hidden="true"><span class="ft-dia">{p["fecha"].day}</span><span class="ft-mes">{MESES[p["fecha"].month - 1][:3]}</span></span>'
        f'<span class="emb-cuerpo"><strong>{esc(p["titulo"])}</strong>'
        f'<span>{hora_12(p["hora"])} / {esc(cfg["lineas"][p["linea"]]["nombre"])} / {esc(p["formato"])}</span></span></a></li>'
        for p in pubs)
    return f"""<!DOCTYPE html>
<html lang="es-CO"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Próximas publicaciones | {esc(cfg['sitio'])}</title><meta name="robots" content="noindex">
<link rel="stylesheet" href="../static/estilos.css{ver('static/estilos.css')}">{estilos_lineas(cfg)}</head>
<body class="embed">
<h1>{MARCA}<span>Próximas publicaciones</span></h1>
<ul id="proximas">{items}</ul>
<p class="vacio" hidden>No hay publicaciones próximas por ahora.</p>
<p class="mas"><a href="../index.html" target="_blank" rel="noopener">Ver el calendario completo de {esc(cfg['sitio'])}</a></p>
<script src="../static/embed.js{ver('static/embed.js')}" defer></script>
</body></html>
"""


def pagina_admin(cfg):
    lineas = "".join(f'<option value="{k}">{esc(l["nombre"])}</option>' for k, l in cfg["lineas"].items())
    formatos = "".join(f"<option>{esc(f)}</option>" for f in cfg.get("formatos", []))
    conf = json.dumps({"api": cfg["apps_script_url"], "lineas": cfg["lineas"]}, ensure_ascii=False)
    return (cabeza(cfg, f"Administrar | {cfg['sitio']}", "", cfg["url_base"] + "/admin/", "", "../",
                   extra='<meta name="robots" content="noindex, nofollow">') + f"""<body>
{encabezado(cfg, "../")}
<main id="contenido" class="ancho admin">
  <h1>Administrar publicaciones</h1>
  <p id="sin-api" class="alerta" hidden>Falta conectar la hoja de Google: escribe la dirección del Apps Script en <code>apps_script_url</code> (config.json) o en la variable <code>APPS_SCRIPT_URL</code> y vuelve a publicar el sitio. Los pasos están en el README.</p>
  <form id="acceso" class="tarjeta">
    <label>Clave de administración <input type="password" id="clave" autocomplete="current-password" required></label>
    <button class="boton boton-principal">Entrar</button>
    <p class="estado" role="status"></p>
  </form>
  <div id="panel" hidden>
    <div class="barra"><button type="button" class="boton boton-principal" id="nueva">Nueva publicación</button>
      <button type="button" class="boton boton-claro" id="recargar">Recargar</button>
      <button type="button" class="boton boton-claro" id="salir">Salir</button></div>
    <p class="estado global" role="status"></p>
    <div class="columnas">
      <section><h2>Publicaciones</h2><label class="sr" for="buscar">Buscar</label><input type="search" id="buscar" placeholder="Buscar por título, texto o fecha"><ul id="listado" class="listado"></ul></section>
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
          <label>Imágenes: una carpeta del sitio terminada en / (todas sus fotos), o rutas/URL separadas con | <input name="imagen" placeholder="static/imagenes/11-18-cosecha-saberes/"></label>
          <label>Video: enlace de YouTube. Los MP4 que subas a la carpeta de la publicación (por ejemplo, de WhatsApp) se agregan solos <input name="video" placeholder="https://youtu.be/…"></label>
          <label>Enlace a la publicación en Facebook, cuando ya esté publicada <input name="enlace" type="url"></label>
          <div class="fila"><label>Estado <select name="estado"><option>programado</option><option>publicado</option><option>borrador</option></select></label>
            <label>Responsable <input name="responsable"></label></div>
          <div class="barra"><button class="boton boton-principal">Guardar</button>
            <button type="button" class="boton boton-peligro" id="eliminar" hidden>Eliminar</button></div>
          <p class="estado" role="status"></p>
        </form>
      </section>
    </div>
  </div>
</main>
<script>window.CONFIG = {conf};</script>
<script src="../static/admin.js{ver('static/admin.js')}" defer></script>
</body></html>
""")


def pagina_contenido(pubs, cfg):
    """Lista de control: qué fotos y videos faltan, con enlace directo para subirlos a GitHub."""
    repo = cfg.get("repositorio", "")
    filas, pendientes = [], 0
    for p in pubs:
        falta = faltantes(p)
        pendientes += bool(falta)
        carpeta = p["carpetas"][0] if p["carpetas"] else ""
        subir = (f'<a href="https://github.com/{esc(repo)}/upload/main/{esc(carpeta)}" target="_blank" rel="noopener">Subir fotos y videos a {esc(carpeta)}</a>'
                 if repo and carpeta else (f'<code>{esc(carpeta)}</code>' if carpeta else "—"))
        estado = (f'<span class="falta">{esc(falta)}</span>' if falta else '<span class="listo">Completa</span>')
        videos = ", ".join([f'<a href="https://youtu.be/{v}" target="_blank" rel="noopener">YouTube</a>' for v in p["videos"]]
                           + [f'<a href="{esc(v["src"] if v["src"].startswith("http") else "../" + v["src"])}">MP4'
                              f'{" " + duracion(v["seg"]) if v["seg"] else ""}</a>' for v in p.get("videos_web", [])]) or "—"
        filas.append(f'<tr class="l-{p["linea"]}"><td>{p["fecha"].day} {MESES[p["fecha"].month - 1][:3]}</td>'
                     f'<td><a href="../p/{p["id"]}/index.html">{esc(p["titulo"])}</a><small>{esc(p["formato"])}</small></td>'
                     f'<td class="num-c">{len(p["imagenes"])}</td><td>{videos}</td><td>{estado}</td><td>{subir}</td></tr>')
    editar = (f'<a class="boton boton-claro" href="https://github.com/{esc(repo)}/blob/main/{esc(cfg["fuente_datos"])}" target="_blank" rel="noopener">Ver la hoja en GitHub</a>'
              if repo and not cfg["fuente_datos"].startswith("http") else "")
    return (cabeza(cfg, f"Fotos y videos | {cfg['sitio']}", "", cfg["url_base"] + "/admin/contenido.html", "", "../",
                   extra='<meta name="robots" content="noindex, nofollow">') + f"""<body>
{encabezado(cfg, "../")}
<main id="contenido" class="ancho admin">
  <h1>Fotos y videos de cada publicación</h1>
  <p class="resumen-contenido">{pendientes} de {len(pubs)} publicaciones necesitan algo. La página se actualiza cada vez que se publica el sitio.</p>
  <div class="acciones">{editar}</div>
  <div class="tabla-envoltura" tabindex="0" role="region" aria-label="Estado del contenido">
  <table class="tabla-contenido">
    <thead><tr><th>Fecha</th><th>Publicación</th><th>Fotos</th><th>Video</th><th>Estado</th><th>Dónde subir</th></tr></thead>
    <tbody>{''.join(filas)}</tbody>
  </table>
  </div>
</main>
</body></html>
""")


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
                   f"CATEGORIES:{ics_texto(l['nombre'])}", f"URL:{url}"]
        if cfg.get("ubicacion"):
            lineas.append(f"LOCATION:{ics_texto(cfg['ubicacion'].get('nombre', ''))}")
        lineas.append("END:VEVENT")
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
    shutil.copytree(RAIZ / "static", SALIDA / "static",     # los videos se copian ya optimizados en media/
                    ignore=lambda d, nombres: [n for n in nombres if n == "fuentes" or Path(n).suffix.lower() in EXT_VID])
    preparar_videos(pubs)
    preparar_imagenes(pubs, cfg)

    escribir(SALIDA / "index.html", pagina_inicio(pubs, cfg))
    for i, p in enumerate(pubs):
        ant = pubs[i - 1] if i > 0 else None
        sig = pubs[i + 1] if i + 1 < len(pubs) else None
        escribir(SALIDA / "p" / p["id"] / "index.html", pagina_pub(p, ant, sig, cfg))
        escribir(SALIDA / "p" / p["id"] / "evento.ics", ics([p], cfg, p["titulo"]))
    escribir(SALIDA / "embed" / "index.html", pagina_embed(pubs, cfg))
    escribir(SALIDA / "admin" / "index.html", pagina_admin(cfg))
    escribir(SALIDA / "admin" / "contenido.html", pagina_contenido(pubs, cfg))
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
            "imagenes": [x if x.startswith("http") else f"{cfg['url_base']}/{x.lstrip('/')}" for x in p.get("imagenes_web", [])],
            "videos": [f"https://www.youtube.com/watch?v={v}" for v in p["videos"]]
                      + [v["src"] if v["src"].startswith("http") else f"{cfg['url_base']}/{v['src']}"
                         for v in p.get("videos_web", [])],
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
