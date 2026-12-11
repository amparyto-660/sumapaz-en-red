// Sumapaz en Red: meses, filtros, vista, «Lo próximo», carrusel y botones de copiar/compartir.
(function () {
  'use strict';
  var ZONA = 'America/Bogota';
  var MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };

  function ahora() {
    try {
      var p = {};
      new Intl.DateTimeFormat('en-CA', { timeZone: ZONA, year: 'numeric', month: '2-digit', day: '2-digit',
        hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(new Date())
        .forEach(function (x) { p[x.type] = x.value; });
      return { fecha: p.year + '-' + p.month + '-' + p.day, hora: p.hour + ':' + p.minute };
    } catch (e) {
      var d = new Date().toISOString();
      return { fecha: d.slice(0, 10), hora: d.slice(11, 16) };
    }
  }
  function hora12(h) {
    var hh = +h.slice(0, 2), mm = h.slice(3, 5);
    return ((hh % 12) || 12) + ':' + mm + (hh < 12 ? ' a. m.' : ' p. m.');
  }
  function copiar(texto, listo) {
    function respaldo() {
      var t = document.createElement('textarea');
      t.value = texto; t.setAttribute('readonly', ''); t.style.position = 'fixed'; t.style.opacity = '0';
      document.body.appendChild(t); t.select();
      try { document.execCommand('copy'); listo(); } catch (e) { /* sin portapapeles */ }
      document.body.removeChild(t);
    }
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(texto).then(listo, respaldo);
    else respaldo();
  }

  // ================================================================ calendario
  var meses = $$('.mes');
  if (meses.length) {
    var hoy = ahora();
    var claves = meses.map(function (m) { return m.dataset.mes; });
    var nombre = $('#titulo-mes .mes-nombre'), anio = $('#titulo-mes .mes-anio'), resumen = $('.mes-resumen');
    var btnAnt = $('#anterior'), btnSig = $('#siguiente');
    $$('.dia[data-fecha="' + hoy.fecha + '"]').forEach(function (c) { c.classList.add('hoy'); });

    function inicial() {
      var pedido = (location.hash || '').slice(1, 8);
      if (claves.indexOf(pedido) >= 0) return claves.indexOf(pedido);
      var actual = hoy.fecha.slice(0, 7);
      if (claves.indexOf(actual) >= 0) return claves.indexOf(actual);
      for (var i = 0; i < claves.length; i++) if (claves[i] > actual) return i;
      return claves.length - 1;
    }
    var indice = inicial();
    function mostrar(i, conHash) {
      indice = Math.max(0, Math.min(claves.length - 1, i));
      meses.forEach(function (m, k) { m.hidden = k !== indice; });
      var m = meses[indice];
      nombre.textContent = m.dataset.nombre;
      anio.textContent = m.dataset.anio;
      resumen.textContent = m.dataset.resumen;
      btnAnt.disabled = indice === 0;
      btnSig.disabled = indice === claves.length - 1;
      if (conHash && history.replaceState) history.replaceState(null, '', '#' + claves[indice]);
      aplicar();
    }
    btnAnt.addEventListener('click', function () { mostrar(indice - 1, true); });
    btnSig.addEventListener('click', function () { mostrar(indice + 1, true); });

    // ----- filtros: línea, formato planeado y material subido (fotos / video)
    var filtros = $$('.filtro'), selFormato = $('#formato'), selMaterial = $('#material');
    var datos = [];
    try { datos = JSON.parse($('#datos').textContent); } catch (e) { /* sin datos */ }

    function lineasActivas() {
      return filtros.filter(function (b) { return b.getAttribute('aria-pressed') === 'true'; })
        .map(function (b) { return b.dataset.linea; });
    }
    // ¿pasa una publicación los filtros? (conLinea = false: ignora el filtro de línea, para los conteos)
    function pasa(linea, formato, mat, conLinea, activas) {
      var fmt = selFormato.value, pedido = selMaterial ? selMaterial.value : '';
      if (conLinea && activas.indexOf(linea) < 0) return false;
      if (fmt && formato !== fmt) return false;
      if (pedido === 'sin') return !mat;
      if (pedido && (' ' + (mat || '') + ' ').indexOf(' ' + pedido + ' ') < 0) return false;
      return true;
    }
    function hayFiltros(activas) {
      return !!selFormato.value || !!(selMaterial && selMaterial.value) || activas.length < filtros.length;
    }

    function aplicar() {
      var activas = lineasActivas();
      function visible(el) { return pasa(el.dataset.linea, el.dataset.formato, el.dataset.material, true, activas); }
      $$('.evento, .puntos .punto, .fila-evento').forEach(function (el) { el.classList.toggle('oculto', !visible(el)); });
      $$('.dia-lista').forEach(function (g) { g.classList.toggle('oculto', !$('.fila-evento:not(.oculto)', g)); });
      var mes = meses[indice];
      var filas = $$('.fila-evento', mes), vistas = filas.filter(function (f) { return !f.classList.contains('oculto'); });
      $('.sin-resultados', mes).hidden = !!vistas.length || !filas.length;

      // resumen del mes
      resumen.textContent = hayFiltros(activas) && filas.length
        ? vistas.length + ' de ' + filas.length + ' publicaciones con estos filtros'
        : mes.dataset.resumen;

      // cuántas hay en cada línea con el formato y el material elegidos
      filtros.forEach(function (b) {
        var n = filas.filter(function (f) {
          return f.dataset.linea === b.dataset.linea && pasa(f.dataset.linea, f.dataset.formato, f.dataset.material, false, activas);
        }).length;
        var c = $('.cuenta', b);
        if (c) c.textContent = n;
      });

      // días: el número solo lleva a la lista si quedan publicaciones visibles
      $$('.dia', mes).forEach(function (d) {
        var num = $('a.num', d);
        if (!num) return;
        var n = $$('.evento:not(.oculto)', d).length;
        d.classList.toggle('sin-visibles', !n);
        num.tabIndex = n ? 0 : -1;
        num.setAttribute('aria-label', num.dataset.dia + ': ' +
          (n ? n + (n === 1 ? ' publicación' : ' publicaciones') : 'sin publicaciones con estos filtros'));
      });
      pintarProximo(activas);
    }

    // ----- «Lo próximo» (o lo más reciente, si el calendario ya pasó), con los mismos filtros
    function pintarProximo(activas) {
      var ol = $('.proximo-lista'), vacio = $('.proximo-vacio');
      if (!ol) return;
      var marca = hoy.fecha + ' ' + hoy.hora;
      var elegibles = datos.filter(function (p) { return pasa(p.l, p.fo, p.m, true, activas); });
      var futuras = elegibles.filter(function (p) { return p.f + ' ' + p.h >= marca; });
      var lista = futuras.slice(0, 3), titulo = 'Lo próximo';
      if (!lista.length) { lista = elegibles.slice(-3).reverse(); titulo = 'Lo más reciente'; }
      $('#proximo-titulo').textContent = titulo;
      ol.innerHTML = '';
      lista.forEach(function (p) {
        var li = document.createElement('li');
        var d = p.f.split('-');
        li.innerHTML = '<a class="l-' + p.l + '" href="p/' + p.id + '/index.html">' +
          '<span class="fecha-tile" aria-hidden="true"><span class="ft-dia"></span><span class="ft-mes"></span></span>' +
          '<span><span class="px-titulo"></span><span class="px-meta"><span class="punto"></span><span class="px-txt"></span></span></span></a>';
        li.querySelector('.ft-dia').textContent = +d[2];
        li.querySelector('.ft-mes').textContent = MESES[+d[1] - 1].slice(0, 3);
        li.querySelector('.px-titulo').textContent = p.t;
        li.querySelector('.px-txt').textContent = +d[2] + ' de ' + MESES[+d[1] - 1] + ', ' + hora12(p.h) + ' · ' + p.fo;
        ol.appendChild(li);
      });
      ol.hidden = !lista.length;
      if (vacio) {
        vacio.hidden = !!lista.length;
        vacio.textContent = datos.length ? 'No hay publicaciones con estos filtros.' : 'Todavía no hay publicaciones cargadas.';
      }
    }

    filtros.forEach(function (b) {
      b.addEventListener('click', function () {
        b.setAttribute('aria-pressed', b.getAttribute('aria-pressed') === 'true' ? 'false' : 'true');
        aplicar();
      });
    });
    selFormato.addEventListener('change', aplicar);
    if (selMaterial) selMaterial.addEventListener('change', aplicar);
    $$('.limpiar').forEach(function (b) {
      b.addEventListener('click', function () {
        filtros.forEach(function (f) { f.setAttribute('aria-pressed', 'true'); });
        selFormato.value = '';
        if (selMaterial) selMaterial.value = '';
        aplicar();
      });
    });

    // ----- vista calendario / lista (escritorio)
    var botonesVista = $$('.vista button');
    function vista(v) {
      document.body.classList.toggle('vista-lista', v === 'lista');
      botonesVista.forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.vista === v ? 'true' : 'false'); });
      try { localStorage.setItem('vista_sumapaz', v); } catch (e) { /* almacenamiento no disponible */ }
    }
    botonesVista.forEach(function (b) { b.addEventListener('click', function () { vista(b.dataset.vista); }); });
    try { if (localStorage.getItem('vista_sumapaz') === 'lista') vista('lista'); } catch (e) { /* idem */ }

    // en la vista de calendario, el número del día lleva a la lista solo en el celular
    $$('a.num').forEach(function (a) {
      a.addEventListener('click', function (ev) {
        if (window.matchMedia('(min-width: 761px)').matches && !document.body.classList.contains('vista-lista')) {
          ev.preventDefault();
          var primero = a.closest('.dia').querySelector('.evento:not(.oculto)');
          if (primero) primero.focus();
        }
      });
    });

    mostrar(indice, false);

  }

  // ================================================================ página de publicación
  var botonTexto = $('.copiar-texto');
  if (botonTexto) {
    var estado = $('.estado-copia');
    botonTexto.addEventListener('click', function () {
      copiar($('.texto-facebook').value, function () {
        estado.textContent = 'Texto y hashtags copiados. Pégalos en Facebook.';
        setTimeout(function () { estado.textContent = ''; }, 4000);
      });
    });
  }
  var caja = $('.compartir[data-url]');
  if (caja) {
    var url = caja.dataset.url, texto = caja.dataset.texto;
    var botonEnlace = $('.copiar-enlace', caja), rotulo = $('span', botonEnlace);
    botonEnlace.addEventListener('click', function () {
      copiar(url, function () {
        rotulo.textContent = 'Enlace copiado';
        setTimeout(function () { rotulo.textContent = 'Copiar enlace'; }, 2500);
      });
    });
    var nativo = $('.nativo', caja);
    if (navigator.share) {
      nativo.hidden = false;
      nativo.addEventListener('click', function () { navigator.share({ title: texto, url: url }).catch(function () {}); });
    }
  }

  // ----- video de YouTube: se carga solo al tocarlo (ahorra datos)
  $$('.video[data-youtube]').forEach(function (v) {
    var enlace = $('.video-enlace', v);
    enlace.addEventListener('click', function (ev) {
      ev.preventDefault();
      var f = document.createElement('iframe');
      f.src = 'https://www.youtube-nocookie.com/embed/' + v.dataset.youtube + '?autoplay=1&rel=0';
      f.title = 'Video: ' + (v.dataset.titulo || 'publicación');
      f.allow = 'accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share';
      f.allowFullscreen = true;
      v.replaceChild(f, enlace);
      f.focus();
    });
  });

  // ----- video propio (MP4): se descarga solo al tocarlo
  $$('.video[data-src]').forEach(function (v) {
    var enlace = $('.video-enlace', v);
    enlace.addEventListener('click', function (ev) {
      ev.preventDefault();
      var video = document.createElement('video');
      video.controls = true;
      video.playsInline = true;
      video.setAttribute('playsinline', '');
      video.preload = 'auto';
      if (v.dataset.poster) video.poster = v.dataset.poster;
      video.src = v.dataset.src;
      video.setAttribute('aria-label', 'Video: ' + (v.dataset.titulo || 'publicación'));
      v.replaceChild(video, enlace);
      var intento = video.play();
      if (intento && intento.catch) intento.catch(function () {});
      video.focus();
    });
  });

  // ----- mapa: se carga solo si la persona lo pide
  $$('.mapa[data-src]').forEach(function (m) {
    var b = $('.mapa-cargar', m);
    if (!b) return;
    b.addEventListener('click', function () {
      var f = document.createElement('iframe');
      f.src = m.dataset.src;
      f.title = 'Mapa: ubicación del colegio';
      f.loading = 'lazy';
      f.referrerPolicy = 'no-referrer-when-downgrade';
      m.replaceChild(f, b);
    });
  });

  // ----- carrusel
  $$('.carrusel').forEach(function (c) {
    var pista = $('.carrusel-pista', c), diapos = $$('.diapo', c), puntos = $$('.carrusel-punto', c);
    var contador = $('.carrusel-contador', c), ant = $('.carrusel-ant', c), sig = $('.carrusel-sig', c);
    var actual = 0;
    function ir(i) {
      actual = Math.max(0, Math.min(diapos.length - 1, i));
      pista.scrollTo({ left: diapos[actual].offsetLeft - pista.offsetLeft, behavior: 'smooth' });
      pintar();
    }
    function pintar() {
      contador.textContent = (actual + 1) + ' de ' + diapos.length;
      puntos.forEach(function (p, k) { p.setAttribute('aria-current', k === actual ? 'true' : 'false'); });
      ant.disabled = actual === 0;
      sig.disabled = actual === diapos.length - 1;
    }
    var espera;
    pista.addEventListener('scroll', function () {
      clearTimeout(espera);
      espera = setTimeout(function () {
        var i = Math.round(pista.scrollLeft / pista.clientWidth);
        if (i !== actual) { actual = i; pintar(); }
      }, 80);
    });
    ant.addEventListener('click', function () { ir(actual - 1); });
    sig.addEventListener('click', function () { ir(actual + 1); });
    puntos.forEach(function (p) { p.addEventListener('click', function () { ir(+p.dataset.i); }); });
    pista.addEventListener('keydown', function (ev) {
      if (ev.key === 'ArrowRight') { ev.preventDefault(); ir(actual + 1); }
      if (ev.key === 'ArrowLeft') { ev.preventDefault(); ir(actual - 1); }
    });
    pintar();
  });
})();
