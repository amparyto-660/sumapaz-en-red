# Sumapaz en Red · Calendario editorial

Calendario editorial del Gimnasio del Campo Juan de la Cruz Varela IED (Sumapaz, Bogotá).
Las publicaciones se cargan en una **hoja de cálculo** o desde un **formulario web con clave**, y el
sitio se genera solo:

- **Calendario mensual** con filtros por línea de comunicación y por formato.
- **Una página por publicación** con etiquetas **Open Graph**: al pegar el enlace en Facebook,
  WhatsApp, X, LinkedIn o Telegram aparece una tarjeta con imagen, título y fecha.
- **`publicaciones.json`** para usar los datos desde cualquier sitio o aplicación.
- **`calendario.ics`** para suscribirse desde Google Calendar, Outlook o el celular.
- **Widget** (`embed/`) para incrustar las próximas publicaciones en la web del colegio o en Google Sites.

El sitio es estático y liviano, pensado para conexiones rurales lentas: no carga librerías externas y usa la
tipografía Atkinson Hyperlegible (Braille Institute, licencia OFL) alojada en el mismo sitio, unos 35 KB.
Cumple las pautas WCAG 2.2 AA verificadas con axe: contraste, foco visible, botones de 44 px y nombres accesibles.

## Cómo funciona

```
Hoja de Google  ←→  Apps Script (API + clave)  ←  Formulario /admin/
      │                    │ avisa al guardar o cada 10 min si la hoja cambió
      ▼                    ▼
  build.py  ───────►  Cloudflare Pages  o  GitHub Pages  ───►  enlaces con vista previa
```

`build.py` lee los datos (CSV, Excel, JSON o la URL del Apps Script), genera `public/` y dibuja una
tarjeta de 1200×630 por publicación con Pillow. Si Pillow no está disponible, usa tarjetas por línea.

## Estructura

| Ruta | Para qué |
|---|---|
| `config.json` | Nombre, dirección pública (`url_base`), líneas, colores, formatos, fuente de datos |
| `datos/publicaciones.xlsx` | Calendario de noviembre de 2026 en Excel, con listas desplegables. Es la fuente del sitio y se puede importar a Google Sheets |
| `static/imagenes/<fecha-tema>/` | Una carpeta por publicación para sus fotos |
| `build.py` | Genera el sitio en `public/` |
| `graficos.py` | Dibuja las tarjetas para compartir y las piezas; comprueba que ningún texto se salga de su caja ni choque con otro elemento |
| `static/` | Estilos, scripts, imágenes de las publicaciones y tarjetas por defecto |
| `apps-script/Codigo.gs` | Conecta la hoja con el formulario y con la publicación automática |
| `.github/workflows/publicar.yml` | Publicación en GitHub Pages |
| `herramientas/` | Scripts que generaron los datos y las piezas gráficas de noviembre |

## Probarlo en tu computador

```bash
pip install -r requirements.txt     # Pillow, opcional
python build.py
cd public && python -m http.server 8000
# abrir http://localhost:8000
```

## Publicarlo

### 1. Hoja de cálculo y Apps Script

1. Crea una hoja de Google e importa `datos/publicaciones.xlsx` (Archivo → Importar).
   Renombra la pestaña a **Publicaciones** si hace falta.
2. En la hoja: **Extensiones → Apps Script**. Pega el contenido de `apps-script/Codigo.gs` y guarda.
3. Ejecuta la función **`configurar`** una vez y acepta los permisos. Deja las columnas como texto,
   agrega listas desplegables y programa la revisión de cambios cada 10 minutos.
4. En **Configuración del proyecto → Propiedades de la secuencia de comandos** crea `CLAVE_ADMIN`
   con una clave larga. Las propiedades para publicar se agregan en el paso 2 o 3.
5. **Implementar → Nueva implementación → Aplicación web**: *Ejecutar como: yo* y
   *Quién tiene acceso: cualquier persona*. Copia la URL que termina en `/exec`.

### 2a. Cloudflare Pages (recomendado)

1. Sube esta carpeta a un repositorio de GitHub.
2. En Cloudflare: **Workers & Pages → Crear → Pages → Conectar con Git** y elige el repositorio.
   - Comando de compilación: `pip install -r requirements.txt && python build.py`
   - Directorio de salida: `public`
   - Variables de entorno:
     - `URL_BASE` = `https://<tu-proyecto>.pages.dev` (o tu dominio)
     - `FUENTE_DATOS` = `<URL del Apps Script>?accion=listar`
     - `APPS_SCRIPT_URL` = `<URL del Apps Script>`
3. En el proyecto: **Configuración → Compilaciones → Deploy hooks**, crea un hook y pégalo en el
   Apps Script como propiedad `DEPLOY_HOOK_URL`. Ejecuta `probarPublicacion` para comprobarlo.

### 2b. GitHub Pages

1. Sube la carpeta a un repositorio de GitHub. En **Settings → Pages**, elige *Source: GitHub Actions*.
2. En **Settings → Secrets and variables → Actions → Variables**, crea `URL_BASE`
   (`https://<usuario>.github.io/<repositorio>`), `FUENTE_DATOS` y `APPS_SCRIPT_URL`.
3. Crea un token *fine-grained* con permiso **Contents: Read and write** solo para ese repositorio. Guárdalo
   en el Apps Script como `GITHUB_TOKEN`, junto con `GITHUB_REPO` = `usuario/repositorio`.
4. El flujo `publicar.yml` se ejecuta al subir cambios, cuando el Apps Script avisa y cada hora.

## Uso diario

- **Desde la hoja:** escribe o edita filas. En máximo unos 10 minutos el sitio se actualiza.
- **Desde el formulario:** abre `/admin/`, entra con la clave y crea o edita publicaciones.
- **Estado `borrador`:** la publicación no aparece en el sitio.
- **Compartir:** abre la publicación y usa los botones, o copia su enlace en cualquier red social.
  Si Facebook muestra una vista previa vieja, pasa el enlace por el
  [Depurador de contenido compartido](https://developers.facebook.com/tools/debug/) y pulsa *Volver a extraer*.

## Actualizar fotos, videos y ubicación

La página **`/admin/contenido.html`** muestra qué le falta a cada publicación y trae el enlace
directo para subir sus fotos. Se actualiza cada vez que se publica el sitio.

### Fotos y carruseles

1. Cada publicación tiene su carpeta en `static/imagenes/`, por ejemplo
   `static/imagenes/11-18-cosecha-saberes/`. La ruta está en la columna **imagen** de la hoja.
2. En GitHub abre la carpeta (o usa el enlace de `/admin/contenido.html`), pulsa
   **Add file → Upload files**, arrastra las fotos (y los videos MP4, si hay) y pulsa **Commit changes**.
3. Las fotos salen en orden de nombre: llámalas `01.jpg`, `02.jpg`, `03.jpg`… La primera es la portada
   y la imagen que se ve al compartir el enlace.
4. Un **Carrusel** necesita al menos 2 fotos; **Foto**, **Infografía** y **Story**, al menos 1.
5. Sirven las fotos tal como salen del celular (JPG, PNG, WebP o GIF). El sitio las endereza, las
   reduce a 1600 px y las comprime. Si una foto pesa más de 25 MB, GitHub no la recibe por la web.

También se puede escribir en la columna **imagen** una URL pública o varias rutas separadas con `|`.
Las carpetas de Google Drive no funcionan: Drive no entrega las fotos con una dirección directa.

### Videos de YouTube

1. Sube el video a YouTube como **público** u **oculto** (no privado).
2. Copia el enlace (**Compartir → Copiar**). Sirven `youtu.be/…`, `youtube.com/watch?v=…`, Shorts y transmisiones.
3. Pégalo en la columna **video** de la publicación. Si son varios, sepáralos con `|`.
   - Con la hoja de Google conectada: escríbelo en la hoja o en el formulario `/admin/`.
   - Sin la hoja: descarga `datos/publicaciones.xlsx` desde GitHub, edítalo en Excel y súbelo de nuevo
     a la carpeta `datos/` con **Upload files** (reemplaza al anterior).
4. Para un **En vivo**, pega el enlace de la transmisión cuando termine.

La página de la publicación muestra la miniatura del video y solo lo carga cuando alguien pulsa
reproducir, para no gastar datos. Si la publicación no tiene fotos, la miniatura del video se usa
como imagen al compartir.

### Videos cortos de WhatsApp (MP4)

1. Descarga el video de WhatsApp al celular o al computador. Queda como `VID-…-WA….mp4`.
2. Súbelo a la **misma carpeta de la publicación**, junto a sus fotos (el enlace «Subir fotos y videos a…» de
   `/admin/contenido.html` lleva a esa carpeta). No hace falta escribir nada en la hoja: el sitio lo encuentra solo.
3. Cada video debe pesar menos de **25 MB**, el límite de GitHub para subir archivos desde el navegador. Un video de
   WhatsApp de un minuto suele pesar menos. Para videos más largos, usa YouTube.

Al publicar, el sitio prepara el video para el celular: lo deja en MP4 (H.264), hace que empiece a reproducirse
mientras descarga, lo reduce a 1280 px si es más grande y toma una imagen del propio video como portada. Los
videos de iPhone (`.mov`) se convierten a MP4. La página muestra la portada con la duración y el peso, y el video
solo se descarga cuando alguien pulsa reproducir. Si la publicación no tiene fotos, la portada del video es la
imagen que se ve al compartir el enlace.

Un **Reel** o un **Video** queda completo con un enlace de YouTube o con un MP4 en su carpeta.

### Ubicación del colegio

En `config.json`, dentro de `ubicacion`:

- `enlace_maps`: el enlace de Google Maps del colegio (**Compartir → Copiar vínculo**). Lo usa el
  botón *Abrir en Google Maps*.
- `consulta_mapa`: lo que busca el mapa de la página y el botón *Cómo llegar*. Para que marque el
  punto exacto, escribe las coordenadas, por ejemplo `4.0123,-74.2345` (en Google Maps, clic derecho
  sobre el colegio y clic en los números).

El mapa no se carga hasta que la persona pulsa *Mostrar el mapa aquí*.

### Después de cambiar algo

El sitio se vuelve a publicar solo en uno o dos minutos (pestaña **Actions** del repositorio). Si
Facebook sigue mostrando la imagen anterior de un enlace, pásalo por el
[Depurador de contenido compartido](https://developers.facebook.com/tools/debug/) y pulsa *Volver a extraer*.

## Incrustar o reutilizar los datos

```html
<!-- Próximas 5 publicaciones; ?linea=familias para filtrar -->
<iframe src="https://<tu-sitio>/embed/?n=5" width="360" height="460" style="border:0"></iframe>
```

- Datos: `https://<tu-sitio>/publicaciones.json`
- Suscripción de calendario: `https://<tu-sitio>/calendario.ics`

## Cuidados

- Publica fotos y videos de estudiantes solo con la **autorización firmada** de sus acudientes
  (Ley 1581 de 2012 de protección de datos personales).
- La clave del formulario protege la escritura. Cámbiala en `CLAVE_ADMIN` si se comparte con más
  personas de las necesarias.
- `url_base` debe ser la dirección pública real: las redes sociales solo leen imágenes con dirección completa.
