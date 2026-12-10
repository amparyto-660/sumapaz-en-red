// Sumapaz en Red — navegación por meses, filtros y botones para compartir.
(function () {
  'use strict';
  var ZONA = 'America/Bogota';

  function hoyISO() {
    try {
      return new Intl.DateTimeFormat('en-CA', { timeZone: ZONA, year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());
    } catch (e) { return new Date().toISOString().slice(0, 10); }
  }

  // ----- Calendario
  var meses = Array.prototype.slice.call(document.querySelectorAll('.mes'));
  if (meses.length) {
    var hoy = hoyISO();
    var claveHoy = hoy.slice(0, 7);
    var etiqueta = document.getElementById('mes-actual');
    var btnAnt = document.getElementById('anterior');
    var btnSig = document.getElementById('siguiente');
    var claves = meses.map(function (m) { return m.dataset.mes; });

    var celda = document.querySelector('.dia[data-fecha="' + hoy + '"]');
    if (celda) celda.classList.add('hoy');

    function elegirInicial() {
      var pedido = (location.hash || '').replace('#', '');
      if (claves.indexOf(pedido) >= 0) return claves.indexOf(pedido);
      if (claves.indexOf(claveHoy) >= 0) return claves.indexOf(claveHoy);
      for (var i = 0; i < claves.length; i++) if (claves[i] > claveHoy) return i;
      return claves.length - 1;
    }
    var actual = elegirInicial();

    function mostrar(i) {
      actual = Math.max(0, Math.min(claves.length - 1, i));
      meses.forEach(function (m, k) { m.hidden = k !== actual; });
      etiqueta.textContent = meses[actual].querySelector('h2').textContent;
      btnAnt.disabled = actual === 0;
      btnSig.disabled = actual === claves.length - 1;
      if (history.replaceState) history.replaceState(null, '', '#' + claves[actual]);
    }
    btnAnt.addEventListener('click', function () { mostrar(actual - 1); });
    btnSig.addEventListener('click', function () { mostrar(actual + 1); });
    mostrar(actual);

    // Filtros por línea y formato
    var botones = Array.prototype.slice.call(document.querySelectorAll('.filtro'));
    var selFormato = document.getElementById('formato');
    function aplicar() {
      var activas = botones.filter(function (b) { return b.getAttribute('aria-pressed') === 'true'; })
        .map(function (b) { return b.dataset.linea; });
      var fmt = selFormato.value;
      document.querySelectorAll('.chip').forEach(function (c) {
        var ver = activas.indexOf(c.dataset.linea) >= 0 && (!fmt || c.dataset.formato === fmt);
        c.classList.toggle('oculto', !ver);
      });
      document.querySelectorAll('.grupo').forEach(function (g) {
        g.classList.toggle('oculto', !g.querySelector('.chip:not(.oculto)'));
      });
    }
    botones.forEach(function (b) {
      b.addEventListener('click', function () {
        b.setAttribute('aria-pressed', b.getAttribute('aria-pressed') === 'true' ? 'false' : 'true');
        aplicar();
      });
    });
    selFormato.addEventListener('change', aplicar);
  }

  // ----- Compartir
  var caja = document.querySelector('.botones[data-url]');
  if (caja) {
    var url = caja.dataset.url, texto = caja.dataset.texto;
    var copiar = caja.querySelector('.copiar');
    copiar.addEventListener('click', function () {
      function listo() { copiar.textContent = '¡Enlace copiado!'; setTimeout(function () { copiar.textContent = 'Copiar enlace'; }, 2500); }
      function respaldo() {
        var t = document.createElement('textarea'); t.value = url; document.body.appendChild(t); t.select();
        try { document.execCommand('copy'); listo(); } catch (e) { /* sin acceso al portapapeles */ }
        document.body.removeChild(t);
      }
      if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(url).then(listo, respaldo);
      else respaldo();
    });
    var nativo = caja.querySelector('.nativo');
    if (navigator.share) {
      nativo.hidden = false;
      nativo.addEventListener('click', function () { navigator.share({ title: texto, url: url }).catch(function () {}); });
    }
  }
})();
