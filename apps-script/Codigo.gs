/**
 * Sumapaz en Red — conexión entre la hoja de Google y el sitio.
 *
 * Pegue este código en Extensiones → Apps Script de la hoja de cálculo y siga el README:
 *  1. Ejecute la función configurar() una vez (crea la pestaña y el disparador).
 *  2. En Configuración del proyecto → Propiedades de la secuencia de comandos, cree:
 *       CLAVE_ADMIN      clave para el formulario de administración (larga y difícil de adivinar)
 *       DEPLOY_HOOK_URL  (Cloudflare Pages) URL del "deploy hook" del proyecto
 *     o, si publica en GitHub Pages:
 *       GITHUB_REPO      usuario/repositorio
 *       GITHUB_TOKEN     token con permiso "Contents: read and write" sobre ese repositorio
 *  3. Implementar → Nueva implementación → Aplicación web:
 *       Ejecutar como: Yo · Quién tiene acceso: Cualquier persona
 *     Copie la URL que termina en /exec: es APPS_SCRIPT_URL y FUENTE_DATOS (con ?accion=listar).
 */

var HOJA = 'Publicaciones';
var COLUMNAS = ['id', 'fecha', 'hora', 'linea', 'formato', 'titulo', 'texto', 'hashtags',
                'imagen', 'video', 'enlace', 'estado', 'responsable'];
var LINEAS = ['agenda', 'aprendemos', 'territorio', 'familias', 'momentos'];
var FORMATOS = ['Foto', 'Carrusel', 'Infografía', 'Reel', 'Video', 'Story', 'En vivo'];
var ESTADOS = ['programado', 'publicado', 'borrador'];

// ---------------------------------------------------------------- web

function doGet(e) {
  var accion = (e && e.parameter && e.parameter.accion) || 'listar';
  if (accion === 'listar') return json_({ ok: true, publicaciones: leer_() });
  if (accion === 'csv') {
    return ContentService.createTextOutput(csv_()).setMimeType(ContentService.MimeType.CSV);
  }
  return json_({ ok: false, error: 'Acción desconocida' });
}

function doPost(e) {
  var lock = LockService.getScriptLock();
  lock.waitLock(20000);
  try {
    var datos = JSON.parse((e && e.postData && e.postData.contents) || '{}');
    if (!claveValida_(datos.clave)) {
      Utilities.sleep(1500); // frena intentos repetidos
      return json_({ ok: false, error: 'Clave incorrecta' });
    }
    var res;
    if (datos.accion === 'verificar') return json_({ ok: true });
    else if (datos.accion === 'guardar') res = guardar_(datos.publicacion || {});
    else if (datos.accion === 'eliminar') res = eliminar_(datos.id);
    else res = { ok: false, error: 'Acción desconocida' };
    if (res.ok) {
      recordarHuella_();
      res.publicacion_sitio = publicar_();
    }
    return json_(res);
  } catch (err) {
    return json_({ ok: false, error: String(err && err.message || err) });
  } finally {
    lock.releaseLock();
  }
}

// ---------------------------------------------------------------- configuración

function configurar() {
  var libro = SpreadsheetApp.getActiveSpreadsheet();
  var hoja = libro.getSheetByName(HOJA) || libro.insertSheet(HOJA);
  if (hoja.getLastRow() === 0) hoja.appendRow(COLUMNAS);
  // Todo como texto: evita que Sheets convierta fechas y horas a otros formatos.
  hoja.getRange(1, 1, hoja.getMaxRows(), COLUMNAS.length).setNumberFormat('@');
  hoja.setFrozenRows(1);
  hoja.getRange(1, 1, 1, COLUMNAS.length).setFontWeight('bold').setBackground('#1d5fa8').setFontColor('#ffffff');
  var lista = function (valores) {
    return SpreadsheetApp.newDataValidation().requireValueInList(valores, true).setAllowInvalid(false).build();
  };
  hoja.getRange('D2:D').setDataValidation(lista(LINEAS));
  hoja.getRange('E2:E').setDataValidation(lista(FORMATOS));
  hoja.getRange('L2:L').setDataValidation(lista(ESTADOS));

  // Revisa cada 10 minutos si alguien editó la hoja a mano y, si cambió, actualiza el sitio.
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'revisarCambios') ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger('revisarCambios').timeBased().everyMinutes(10).create();
  recordarHuella_();
  return 'Listo';
}

function revisarCambios() {
  var props = PropertiesService.getScriptProperties();
  var actual = huella_();
  if (actual !== props.getProperty('HUELLA')) {
    props.setProperty('HUELLA', actual);
    publicar_();
  }
}

/** Ejecútela a mano para probar que el sitio se vuelve a publicar. */
function probarPublicacion() {
  Logger.log(publicar_());
}

// ---------------------------------------------------------------- datos

function hoja_() {
  var hoja = SpreadsheetApp.getActiveSpreadsheet().getSheetByName(HOJA);
  if (!hoja) throw new Error('No existe la pestaña "' + HOJA + '". Ejecute configurar().');
  return hoja;
}

function leer_() {
  var hoja = hoja_();
  var valores = hoja.getDataRange().getDisplayValues();
  if (valores.length < 2) return [];
  var cab = valores[0].map(function (c) { return String(c).trim().toLowerCase(); });
  return valores.slice(1).filter(function (f) { return f.join('').trim() !== ''; }).map(function (f) {
    var o = {};
    COLUMNAS.forEach(function (c) {
      var i = cab.indexOf(c);
      o[c] = i >= 0 ? String(f[i]).trim() : '';
    });
    return o;
  });
}

function csv_() {
  var filas = [COLUMNAS].concat(leer_().map(function (o) { return COLUMNAS.map(function (c) { return o[c]; }); }));
  return filas.map(function (f) {
    return f.map(function (v) { return '"' + String(v).replace(/"/g, '""') + '"'; }).join(',');
  }).join('\r\n');
}

function slug_(t) {
  return String(t).toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '')
    .replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 70).replace(/-+$/, '');
}

function validar_(p) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(p.fecha || '')) return 'La fecha debe tener el formato AAAA-MM-DD.';
  if (!/^\d{2}:\d{2}$/.test(p.hora || '')) return 'La hora debe tener el formato HH:MM.';
  if (LINEAS.indexOf(p.linea) < 0) return 'Línea no válida.';
  if (FORMATOS.indexOf(p.formato) < 0) return 'Formato no válido.';
  if (!p.titulo) return 'Falta el título.';
  if (!p.texto) return 'Falta el texto.';
  if (p.estado && ESTADOS.indexOf(p.estado) < 0) return 'Estado no válido.';
  var imagenes = p.imagen ? p.imagen.split('|').map(function (x) { return x.trim(); }).filter(String) : [];
  for (var i = 0; i < imagenes.length; i++) {
    if (!/^(https?:\/\/|static\/)/.test(imagenes[i])) return 'Cada imagen debe ser una URL (https://…) o una ruta static/…';
  }
  var videos = p.video ? p.video.split(/[|\s]+/).filter(String) : [];
  for (var j = 0; j < videos.length; j++) {
    if (!/(youtu\.be\/|youtube\.com\/(watch\?|shorts\/|live\/|embed\/))/.test(videos[j]) &&
        !/\.(mp4|m4v|mov|webm|3gp)(\?|$)/i.test(videos[j])) return 'El video debe ser un enlace de YouTube o un archivo MP4.';
  }
  if (p.enlace && !/^https?:\/\//.test(p.enlace)) return 'El enlace debe empezar por https://';
  return '';
}

function cabecera_(hoja) {
  var cab = hoja.getRange(1, 1, 1, hoja.getLastColumn()).getDisplayValues()[0]
    .map(function (c) { return String(c).trim().toLowerCase(); });
  COLUMNAS.forEach(function (c) {           // agrega columnas nuevas (p. ej. «video») al final
    if (cab.indexOf(c) < 0) { cab.push(c); hoja.getRange(1, cab.length).setValue(c).setNumberFormat('@'); }
  });
  return cab;
}

function fila_(cab, p) {
  return cab.map(function (c) { return COLUMNAS.indexOf(c) >= 0 ? p[c] : ''; });
}

function guardar_(p) {
  COLUMNAS.forEach(function (c) { p[c] = String(p[c] == null ? '' : p[c]).trim(); });
  p.estado = p.estado || 'programado';
  var error = validar_(p);
  if (error) return { ok: false, error: error };

  var hoja = hoja_();
  var cab = cabecera_(hoja);
  var col = cab.indexOf('id');
  var ids = hoja.getDataRange().getDisplayValues().slice(1).map(function (f) { return f[col]; });

  if (!p.id) {
    var base = p.fecha + '-' + slug_(p.titulo), id = base, n = 2;
    while (ids.indexOf(id) >= 0) id = base + '-' + (n++);
    p.id = id;
    var nueva = hoja.getLastRow() + 1;
    hoja.getRange(nueva, 1, 1, cab.length).setNumberFormat('@').setValues([fila_(cab, p)]);
    return { ok: true, id: p.id, creada: true };
  }
  var fila = ids.indexOf(p.id);
  if (fila < 0) return { ok: false, error: 'No encontré la publicación ' + p.id };
  var actual = hoja.getRange(fila + 2, 1, 1, cab.length).getDisplayValues()[0];
  var valores = cab.map(function (c, i) { return COLUMNAS.indexOf(c) >= 0 ? p[c] : actual[i]; });
  hoja.getRange(fila + 2, 1, 1, cab.length).setValues([valores]);
  return { ok: true, id: p.id, creada: false };
}

function eliminar_(id) {
  if (!id) return { ok: false, error: 'Falta el id' };
  var hoja = hoja_();
  var col = cabecera_(hoja).indexOf('id');
  var ids = hoja.getDataRange().getDisplayValues().slice(1).map(function (f) { return f[col]; });
  var fila = ids.indexOf(id);
  if (fila < 0) return { ok: false, error: 'No encontré la publicación ' + id };
  hoja.deleteRow(fila + 2);
  return { ok: true, id: id };
}

// ---------------------------------------------------------------- publicación del sitio

function huella_() {
  var texto = JSON.stringify(leer_());
  return Utilities.base64Encode(Utilities.computeDigest(Utilities.DigestAlgorithm.MD5, texto, Utilities.Charset.UTF_8));
}

function recordarHuella_() {
  PropertiesService.getScriptProperties().setProperty('HUELLA', huella_());
}

function publicar_() {
  var props = PropertiesService.getScriptProperties();
  var hook = props.getProperty('DEPLOY_HOOK_URL');
  var repo = props.getProperty('GITHUB_REPO');
  var token = props.getProperty('GITHUB_TOKEN');
  try {
    if (hook) {
      var r = UrlFetchApp.fetch(hook, { method: 'post', muteHttpExceptions: true });
      return 'Cloudflare: ' + r.getResponseCode();
    }
    if (repo && token) {
      var g = UrlFetchApp.fetch('https://api.github.com/repos/' + repo + '/dispatches', {
        method: 'post', contentType: 'application/json', muteHttpExceptions: true,
        headers: { Authorization: 'Bearer ' + token, Accept: 'application/vnd.github+json' },
        payload: JSON.stringify({ event_type: 'actualizar-calendario' })
      });
      return 'GitHub: ' + g.getResponseCode();
    }
    return 'Sin destino configurado (DEPLOY_HOOK_URL o GITHUB_REPO/GITHUB_TOKEN)';
  } catch (err) {
    return 'Error al publicar: ' + err;
  }
}

function claveValida_(clave) {
  var guardada = PropertiesService.getScriptProperties().getProperty('CLAVE_ADMIN');
  return !!guardada && !!clave && String(clave) === guardada;
}

function json_(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}
