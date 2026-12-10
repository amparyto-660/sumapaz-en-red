"""Genera datos/publicaciones.xlsx (la hoja que alimenta el sitio) con el calendario de noviembre de 2026."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
COLUMNAS = ["id", "fecha", "hora", "linea", "formato", "titulo", "texto", "hashtags",
            "imagen", "video", "enlace", "estado", "responsable"]
VACIAS = {"de", "la", "el", "en", "y", "los", "las", "del", "para", "con", "su", "que", "es", "a", "al",
          "nuestros", "nuestras", "como", "lo", "ya", "tienen", "agenda", "semana", "este", "esta", "e"}

H = "#SumapazEnRed #GimnasioDelCampo"
P = [
    ("2026-11-01", "18:30", "agenda", "Foto", "Agenda escolar de noviembre",
     "¡Bienvenidos a nuestra agenda escolar de noviembre! 📌 Aquí encontrarán las fechas clave del mes: "
     "autoevaluación, entrega de informes, Día del Colegio, graduación y renovación de matrículas 2027. "
     "Guarden esta publicación y compártanla con otras familias de la vereda.",
     f"{H} #AgendaEscolar #EducaciónRural", "", "Comunicaciones"),
    ("2026-11-02", "10:00", "territorio", "Story", "Lunes festivo en familia",
     "Hoy es festivo 🌄 Las clases se retoman el martes 3 de noviembre. ¡Feliz puente en familia!",
     H, "", "Comunicaciones"),
    ("2026-11-03", "18:30", "agenda", "Infografía", "Semana de autoevaluación (3 al 6 de noviembre)",
     "Esta semana nuestros estudiantes hacen su autoevaluación académica ✍️ Familias, pregunten en casa: "
     "¿qué aprendiste este periodo?, ¿qué te costó más?, ¿qué vas a mejorar?",
     f"{H} #AgendaEscolar #Autoevaluación", "", "Coordinación académica"),
    ("2026-11-04", "18:30", "aprendemos", "Carrusel", "¿Cómo reconocemos nuestros aprendizajes?",
     "Autoevaluarse también es aprender 📚 En este carrusel, nuestros estudiantes comparten en una frase "
     "el logro del que se sienten más orgullosos este año. ¿Cuál fue el de sus hijos?",
     f"{H} #AprendemosJuntos #EducaciónRural", "", "Docentes de aula"),
    ("2026-11-06", "18:30", "territorio", "Foto", "El páramo también enseña",
     "Somos Sumapaz 💚 El páramo es nuestra aula más grande: agua, frailejones y memoria campesina. "
     "Pregunta para las familias: ¿qué planta o animal del páramo conocen sus hijos? Respondan en los comentarios.",
     f"{H} #SomosSumapaz #Páramo #IdentidadCampesina", "", "Docente de Ciencias"),
    ("2026-11-09", "18:30", "agenda", "Foto", "Agenda de la semana: Consejo Académico e informes",
     "Hoy sesiona el Consejo Académico y cerramos notas en la plataforma. Del 10 al 13 de noviembre entregamos "
     "los informes académicos: revisen el horario asignado a su curso. 📅",
     f"{H} #AgendaEscolar #EntregaDeInformes", "", "Coordinación académica"),
    ("2026-11-10", "19:00", "familias", "En vivo", "En vivo: ¿cómo leer el informe académico?",
     "Transmisión en vivo de 20 minutos con docentes del colegio: qué significa cada nivel de desempeño, "
     "cómo acompañar desde casa y a quién acudir. Dejen sus preguntas en los comentarios. 🎥",
     f"{H} #FamiliasQueParticipan #EnVivo", "", "Coordinación y docentes"),
    ("2026-11-11", "18:30", "familias", "Foto", "Aprender también es convivir",
     "Aprender también es convivir, escuchar y respetar 🤝 Gracias a las familias que acompañan cada día "
     "la convivencia de nuestros estudiantes, en el colegio y en la vereda.",
     f"{H} #Convivencia #FamiliasQueParticipan", "", "Orientación escolar"),
    ("2026-11-12", "07:00", "agenda", "Story", "Recordatorio: entrega de informes",
     "Hoy y mañana continúa la entrega de informes académicos. ¡Los esperamos en el colegio!",
     H, "", "Comunicaciones"),
    ("2026-11-13", "18:30", "territorio", "Reel", "Así llegamos al colegio",
     "Reel de 30 segundos: caminos, rutas y paisajes que recorren nuestros estudiantes desde las veredas "
     "para llegar a clase. Cada día, el territorio nos acompaña. 🚶‍♀️🌄",
     f"{H} #SomosSumapaz #EducaciónRural", "", "Docente de Tecnología"),
    ("2026-11-16", "10:00", "agenda", "Story", "Festivo: mañana retomamos",
     "Hoy es festivo por la Independencia de Cartagena. Mañana martes retomamos con la entrega de banderas.",
     H, "", "Comunicaciones"),
    ("2026-11-17", "18:30", "momentos", "Carrusel", "Entrega de banderas y despedida de grado undécimo",
     "Hoy nuestros estudiantes de grado undécimo entregaron las banderas institucionales a quienes "
     "asumen el relevo 🇨🇴 Un momento de orgullo y gratitud para toda la comunidad.",
     f"{H} #MomentosQueDejanHuella #Promoción2026", "", "Rectoría"),
    ("2026-11-18", "18:30", "aprendemos", "Carrusel", "Cosecha de saberes",
     "En la Cosecha de saberes cada grado compartió lo que aprendió este año 🌱 Proyectos de ciencia, "
     "tecnología, lectura y arte hechos con y para el territorio.",
     f"{H} #CosechaDeSaberes #AprendemosJuntos", "", "Docentes de aula"),
    ("2026-11-19", "18:30", "aprendemos", "Reel", "English Day en Sumapaz",
     "🎤 English Day en Sumapaz! Hoy nuestros estudiantes se atrevieron a hablar en inglés con canciones, "
     "presentaciones y juegos de vocabulario sobre el territorio. From the páramo to the world! 🌄 "
     "¿Qué palabra en inglés aprendieron hoy en casa? Cuéntennos en los comentarios 👇",
     "#EnglishDay #AprendemosJuntos #SumapazEnRed #BilingüismoRural #EducaciónRural",
     "static/imagenes/english-day-portada.png", "Docente de Inglés"),
    ("2026-11-20", "08:00", "territorio", "Foto", "Día del Colegio: Juan de la Cruz Varela",
     "Hoy celebramos el Día del Colegio y recordamos el natalicio de Juan de la Cruz Varela, líder campesino "
     "que da nombre a nuestra institución. Memoria, territorio y escuela. 💚",
     f"{H} #DíaDelColegio #MemoriaCampesina", "", "Rectoría"),
    ("2026-11-20", "12:00", "momentos", "Story", "Así celebramos el Día del Colegio",
     "Historias en tiempo real de la celebración: actos culturales, música y encuentro de la comunidad.",
     H, "", "Comunicaciones"),
    ("2026-11-22", "18:00", "familias", "Story", "Esta semana: graduación y matrículas",
     "Semana especial: el martes 24 es la graduación y el miércoles 25 inicia la campaña de renovación "
     "de matrículas 2027. ¡Atentos a nuestras publicaciones!",
     H, "", "Comunicaciones"),
    ("2026-11-23", "18:30", "agenda", "Foto", "Agenda de la semana: graduación, matrículas y evaluación",
     "Agenda de la semana 📅 Martes 24: graduación. Miércoles 25: renovación de matrículas 2027. "
     "Jueves 26: evaluación institucional. Viernes 27: cuidado de recursos y espacios.",
     f"{H} #AgendaEscolar", "", "Comunicaciones"),
    ("2026-11-23", "15:00", "momentos", "Story", "Detrás de cámaras: preparamos la graduación",
     "Así organizamos y decoramos el teatro para la ceremonia de mañana ✨",
     H, "", "Comunicaciones"),
    ("2026-11-24", "10:00", "momentos", "En vivo", "Ceremonia de graduación 2026 en vivo",
     "Transmisión en vivo de la ceremonia de graduación de grado undécimo, para que las familias que no "
     "pueden asistir la acompañen desde su vereda. 🎓",
     f"{H} #Graduación2026 #MomentosQueDejanHuella", "", "Docente de Tecnología"),
    ("2026-11-25", "18:30", "familias", "Carrusel", "¡Familias de Sumapaz, renovemos la matrícula 2027!",
     "📢 ¡Familias de Sumapaz, renovemos la matrícula 2027! La educación de nuestros niños, niñas y jóvenes "
     "continúa en su territorio. Acérquense al colegio para formalizar la renovación o diligenciar la prematrícula.\n\n"
     "📄 Documentos: documento de identidad del estudiante, certificado de afiliación a salud, recibo de un "
     "servicio público y documentos del padre, madre o acudiente. Para preescolar: carné de vacunas y control "
     "de crecimiento y desarrollo.\n\n"
     "✅ Paso a paso: 1) Acérquense a la sede. 2) Diligencien y firmen la prematrícula o la renovación. "
     "3) Actualicen datos de contacto y documentos.\n\n"
     "Cada estudiante cuenta. Cada familia es importante. 💚 ¿Dudas? Escríbanlas en los comentarios o por Messenger.",
     "#Matrículas2027 #SumapazEnRed #EducaciónRural #FamiliasQueParticipan #GimnasioDelCampo",
     " | ".join(f"static/imagenes/matriculas-2027-{i}.png" for i in range(1, 5)), "Secretaría académica"),
    ("2026-11-26", "18:30", "familias", "Foto", "Evaluación institucional: su opinión cuenta",
     "Hoy hacemos la evaluación institucional del año. 🗳️ Encuesta para las familias: ¿qué fue lo que más "
     "les gustó del colegio este año? Respondan en los comentarios: sus ideas nos ayudan a mejorar.",
     f"{H} #FamiliasQueParticipan #EvaluaciónInstitucional", "", "Rectoría"),
    ("2026-11-27", "07:00", "familias", "Story", "Matrícula 2027: ¿ya tienen los documentos?",
     "Recordatorio: alisten los documentos para la renovación de matrícula 2027. ¡Los esperamos!",
     "#Matrículas2027 #SumapazEnRed", "", "Secretaría académica"),
    ("2026-11-27", "18:30", "territorio", "Foto", "Cuidamos lo que es de todos",
     "Los recursos y espacios del colegio son de toda la comunidad 🌿 Hoy los estudiantes se comprometieron "
     "a cuidar aulas, equipos y zonas verdes para recibir el 2027.",
     f"{H} #SomosSumapaz #CuidadoDeLoPúblico", "", "Docentes de aula"),
    ("2026-11-30", "18:30", "aprendemos", "Carrusel", "Escuelas Corazón de Vereda",
     "Presentamos los proyectos transversales de nuestras escuelas Corazón de Vereda: experiencias que "
     "unen el aula con la vida de cada vereda. 🏫💚",
     f"{H} #CorazónDeVereda #AprendemosJuntos", "", "Coordinación académica"),
    ("2026-11-30", "19:30", "momentos", "Video", "Lo mejor de noviembre",
     "Un mes lleno de aprendizajes, celebraciones y despedidas. 🎬 Gracias, familias de Sumapaz, por "
     "acompañarnos. ¡Nos vemos en la agenda de diciembre!",
     f"{H} #MomentosQueDejanHuella", "", "Docente de Tecnología"),
]


def slug(fecha, titulo):
    import re, unicodedata
    t = unicodedata.normalize("NFD", titulo.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"[^a-z0-9]+", "-", t).strip("-")
    if len(t) > 60:
        t = t[:60].rsplit("-", 1)[0]
    return f"{fecha}-{t}"


def carpeta(fecha, titulo):
    import re, unicodedata
    t = unicodedata.normalize("NFD", titulo.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    palabras = [w for w in re.findall(r"[a-z0-9]+", t) if w not in VACIAS][:3]
    return f"static/imagenes/{fecha[5:]}-{'-'.join(palabras)}/"


filas = []
for fecha, hora, linea, formato, titulo, texto, hashtags, imagen, resp in P:
    filas.append({"id": slug(fecha, titulo), "fecha": fecha, "hora": hora, "linea": linea,
                  "formato": formato, "titulo": titulo, "texto": texto, "hashtags": hashtags,
                  "imagen": imagen or carpeta(fecha, titulo), "video": "", "enlace": "",
                  "estado": "programado", "responsable": resp})

(RAIZ / "datos").mkdir(exist_ok=True)

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.worksheet.datavalidation import DataValidation

wb = Workbook()
ws = wb.active
ws.title = "Publicaciones"
ws.append(COLUMNAS)
for fila in filas:
    ws.append([fila[c] for c in COLUMNAS])
for c in ws[1]:
    c.font = Font(bold=True, color="FFFFFF")
    c.fill = PatternFill("solid", fgColor="1E3A2C")
anchos = [34, 12, 7, 12, 11, 38, 70, 40, 44, 40, 24, 12, 22]
for i, a in enumerate(anchos):
    ws.column_dimensions[chr(65 + i)].width = a
for fila in ws.iter_rows(min_row=2, max_row=1000):
    for c in fila:
        c.alignment = Alignment(wrap_text=True, vertical="top")
for col in "BC":  # fecha y hora como texto: Excel no las convierte
    for fila in range(2, 1001):
        ws[f"{col}{fila}"].number_format = "@"
validaciones = {
    "D": '"agenda,aprendemos,territorio,familias,momentos"',
    "E": '"Foto,Carrusel,Infografía,Reel,Video,Story,En vivo"',
    "L": '"borrador,programado,publicado"',
}
for col, lista in validaciones.items():
    dv = DataValidation(type="list", formula1=lista, allow_blank=False)
    ws.add_data_validation(dv)
    dv.add(f"{col}2:{col}1000")
ws.freeze_panes = "B2"

ayuda = wb.create_sheet("Instrucciones")
for linea in [
    ["Columna", "Qué poner"],
    ["id", "Opcional. Si queda vacío se crea con la fecha y el título. No lo cambies después de publicar: es parte del enlace."],
    ["fecha", "AAAA-MM-DD, por ejemplo 2026-12-03 (también sirve 03/12/2026)."],
    ["hora", "HH:MM en hora de Colombia, por ejemplo 18:30."],
    ["linea", "agenda · aprendemos · territorio · familias · momentos"],
    ["formato", "Foto · Carrusel · Infografía · Reel · Video · Story · En vivo"],
    ["titulo", "Corto: aparece en la tarjeta al compartir."],
    ["texto", "El texto de la publicación."],
    ["hashtags", "Separados por espacios."],
    ["imagen", "Una carpeta del sitio terminada en / (todas sus fotos forman el carrusel, en orden de nombre: 01.jpg, 02.jpg…; "
               "los videos MP4 de esa carpeta, como los de WhatsApp, también se muestran), o rutas/URL de imágenes "
               "separadas con |. Vacío = tarjeta automática."],
    ["video", "Enlace de YouTube (normal, youtu.be o Shorts), o ruta/URL de un video MP4. Varios, separados con |. "
              "Los MP4 que estén en la carpeta de la publicación se agregan solos: no hace falta escribirlos aquí."],
    ["enlace", "Opcional: enlace a la publicación real en Facebook cuando ya esté publicada."],
    ["estado", "borrador (no se muestra) · programado · publicado"],
    ["responsable", "Persona o cargo encargado."],
]:
    ayuda.append(linea)
ayuda.column_dimensions["A"].width = 14
ayuda.column_dimensions["B"].width = 110
for c in ayuda[1]:
    c.font = Font(bold=True)
wb.save(RAIZ / "datos" / "publicaciones.xlsx")
print(len(filas), "publicaciones")
for f in filas:
    print(f["fecha"], f["formato"].ljust(10), f["imagen"])
