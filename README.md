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
| `datos/publicaciones.csv` | Calendario de noviembre de 2026 (punto de partida) |
| `datos/plantilla-publicaciones.xlsx` | La misma información en Excel, con listas desplegables, para importar a Google Sheets |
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

1. Crea una hoja de Google e importa `datos/plantilla-publicaciones.xlsx` (Archivo → Importar).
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
- **Imágenes:** pon una URL pública o súbelas a `static/imagenes/` y escribe la ruta. Para un
  carrusel, separa varias imágenes con `|`. Si no hay imagen, se dibuja una tarjeta con el título.
- **Estado `borrador`:** la publicación no aparece en el sitio.
- **Compartir:** abre la publicación y usa los botones, o copia su enlace en cualquier red social.
  Si Facebook muestra una vista previa vieja, pasa el enlace por el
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
