// Administración: crea, edita y elimina publicaciones en la hoja de Google mediante el Apps Script.
(function () {
  'use strict';
  var CFG = window.CONFIG || {};
  var API = CFG.api;
  var $ = function (s) { return document.querySelector(s); };
  var acceso = $('#acceso'), panel = $('#panel'), editor = $('#editor');
  var publicaciones = [], clave = sessionStorage.getItem('clave_sumapaz') || '';

  if (!API) { $('#sin-api').hidden = false; acceso.hidden = true; return; }

  function estado(el, texto, tipo) {
    el.textContent = texto;
    el.classList.remove('ok', 'error');
    if (tipo) el.classList.add(tipo);
  }

  // Petición "simple" (text/plain) para que el Apps Script responda sin pedir permisos CORS previos.
  function post(datos) {
    datos.clave = clave;
    return fetch(API, { method: 'POST', body: JSON.stringify(datos) }).then(function (r) { return r.json(); });
  }
  function listar() {
    return fetch(API + (API.indexOf('?') >= 0 ? '&' : '?') + 'accion=listar&t=' + Date.now())
      .then(function (r) { return r.json(); })
      .then(function (d) {
        if (!d.ok) throw new Error(d.error || 'Error al leer la hoja');
        publicaciones = d.publicaciones || [];
        pintarLista();
      });
  }

  function hoy() {
    try { return new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Bogota' }).format(new Date()); }
    catch (e) { return new Date().toISOString().slice(0, 10); }
  }

  function pintarLista() {
    var filtro = ($('#buscar').value || '').toLowerCase();
    var ul = $('#listado');
    ul.innerHTML = '';
    publicaciones.slice().sort(function (a, b) { return (a.fecha + a.hora).localeCompare(b.fecha + b.hora); })
      .filter(function (p) { return !filtro || (p.titulo + ' ' + p.texto + ' ' + p.fecha).toLowerCase().indexOf(filtro) >= 0; })
      .forEach(function (p) {
        var li = document.createElement('li');
        var b = document.createElement('button');
        b.type = 'button';
        b.className = 'l-' + p.linea;
        b.dataset.id = p.id;
        var linea = (CFG.lineas[p.linea] || {}).nombre || p.linea;
        b.innerHTML = '<strong></strong><small></small>';
        b.querySelector('strong').textContent = p.titulo;
        b.querySelector('small').textContent = p.fecha + ' · ' + p.hora + ' · ' + linea + ' · ' + p.formato +
          (p.estado === 'borrador' ? ' · borrador' : '');
        b.addEventListener('click', function () { cargar(p); });
        li.appendChild(b);
        ul.appendChild(li);
      });
  }

  function cargar(p) {
    editor.reset();
    Object.keys(p).forEach(function (k) { if (editor.elements[k]) editor.elements[k].value = p[k] || ''; });
    $('#titulo-form').textContent = p.id ? 'Editar publicación' : 'Nueva publicación';
    $('#eliminar').hidden = !p.id;
    document.querySelectorAll('#listado button').forEach(function (b) {
      b.setAttribute('aria-current', b.dataset.id === p.id ? 'true' : 'false');
    });
    contar();
    estado(editor.querySelector('.estado'), '');
    editor.elements.titulo.focus();
  }

  function nueva() { cargar({ id: '', fecha: hoy(), hora: '18:30', linea: 'agenda', formato: 'Foto', estado: 'programado' }); }

  function contar() {
    var n = editor.elements.texto.value.length;
    editor.querySelector('.contador').textContent = n + ' caracteres' + (n > 600 ? ' · conviene acortarlo' : '');
  }

  function entrar() {
    panel.hidden = false;
    acceso.hidden = true;
    estado($('.estado.global'), 'Cargando publicaciones…');
    listar().then(function () { estado($('.estado.global'), ''); nueva(); })
      .catch(function (e) { estado($('.estado.global'), e.message, 'error'); });
  }

  acceso.addEventListener('submit', function (ev) {
    ev.preventDefault();
    clave = $('#clave').value;
    var st = acceso.querySelector('.estado');
    estado(st, 'Verificando…');
    post({ accion: 'verificar' }).then(function (r) {
      if (!r.ok) throw new Error(r.error || 'Clave incorrecta');
      sessionStorage.setItem('clave_sumapaz', clave);
      entrar();
    }).catch(function (e) { estado(st, e.message, 'error'); });
  });

  editor.addEventListener('submit', function (ev) {
    ev.preventDefault();
    var p = {};
    Array.prototype.forEach.call(editor.elements, function (el) { if (el.name) p[el.name] = el.value.trim(); });
    var st = editor.querySelector('.estado');
    estado(st, 'Guardando…');
    post({ accion: 'guardar', publicacion: p }).then(function (r) {
      if (!r.ok) throw new Error(r.error || 'No se pudo guardar');
      estado(st, 'Guardado. El sitio se actualiza en unos minutos.', 'ok');
      return listar().then(function () {
        var guardada = publicaciones.filter(function (x) { return x.id === r.id; })[0];
        if (guardada) { cargar(guardada); estado(st, 'Guardado. El sitio se actualiza en unos minutos.', 'ok'); }
      });
    }).catch(function (e) { estado(st, e.message, 'error'); });
  });

  $('#eliminar').addEventListener('click', function () {
    var id = editor.elements.id.value;
    if (!id || !window.confirm('¿Eliminar esta publicación? Esta acción no se puede deshacer.')) return;
    var st = editor.querySelector('.estado');
    estado(st, 'Eliminando…');
    post({ accion: 'eliminar', id: id }).then(function (r) {
      if (!r.ok) throw new Error(r.error || 'No se pudo eliminar');
      return listar().then(function () { nueva(); estado(st, 'Eliminada.', 'ok'); });
    }).catch(function (e) { estado(st, e.message, 'error'); });
  });

  $('#nueva').addEventListener('click', nueva);
  $('#recargar').addEventListener('click', function () { listar().catch(function (e) { estado($('.estado.global'), e.message, 'error'); }); });
  $('#salir').addEventListener('click', function () { sessionStorage.removeItem('clave_sumapaz'); location.reload(); });
  $('#buscar').addEventListener('input', pintarLista);
  editor.elements.texto.addEventListener('input', contar);

  if (clave) {
    post({ accion: 'verificar' }).then(function (r) { if (r.ok) entrar(); else sessionStorage.removeItem('clave_sumapaz'); })
      .catch(function () {});
  }
})();
