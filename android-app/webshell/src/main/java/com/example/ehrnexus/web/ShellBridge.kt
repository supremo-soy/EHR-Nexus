package com.example.ehrnexus.web

/**
 * Script injected into the EHR Nexus website only (origin-restricted). The website opens
 * PDFs and exports as in-browser blob files in a new tab or through a download link, which a
 * WebView cannot show. This script catches those and sends the file to the app, which hands
 * it to the phone's viewer. "EhrNexusApp" exists only on the website's own origin.
 */
object ShellBridge {
    const val NAME = "EhrNexusApp"

    val SCRIPT = """
(function () {
  if (window.__ehrNexusShell) return;
  window.__ehrNexusShell = true;
  var bridge = window.$NAME;
  if (!bridge || typeof bridge.postMessage !== 'function') return;
  function send(message) { try { bridge.postMessage(JSON.stringify(message)); } catch (e) {} }
  function isFile(href) { return href.indexOf('blob:') === 0 || href.indexOf('data:') === 0; }
  function handle(url, name) {
    if (!url) return;
    url = String(url);
    if (url === 'about:blank') return;
    if (isFile(url)) {
      fetch(url).then(function (r) { return r.blob(); }).then(function (blob) {
        var reader = new FileReader();
        reader.onload = function () {
          var text = String(reader.result || '');
          send({ type: 'file', name: name || '', mime: blob.type || 'application/octet-stream', data: text.slice(text.indexOf(',') + 1) });
        };
        reader.onerror = function () { send({ type: 'error' }); };
        reader.readAsDataURL(blob);
      }).catch(function () { send({ type: 'error' }); });
      return;
    }
    try { send({ type: 'open', url: new URL(url, location.href).href }); } catch (e) {}
  }
  // A placeholder "tab": the website reserves a tab, then points it at the file.
  window.open = function (url) {
    var tab = { closed: false, opener: null, focus: function () {}, close: function () { tab.closed = true; } };
    var location = {
      replace: function (u) { if (!tab.closed) handle(u); },
      assign: function (u) { location.replace(u); }
    };
    Object.defineProperty(location, 'href', { get: function () { return 'about:blank'; }, set: function (u) { location.replace(u); } });
    tab.location = location;
    if (url && String(url) !== 'about:blank') handle(url);
    return tab;
  };
  var nativeClick = HTMLAnchorElement.prototype.click;
  HTMLAnchorElement.prototype.click = function () {
    var href = this.href || '';
    if (isFile(href) || this.hasAttribute('download')) { handle(href, this.getAttribute('download') || ''); return; }
    return nativeClick.call(this);
  };
  document.addEventListener('click', function (event) {
    var link = event.target && event.target.closest ? event.target.closest('a[href]') : null;
    if (!link) return;
    var href = link.href || '';
    if (isFile(href) || link.hasAttribute('download')) { event.preventDefault(); handle(href, link.getAttribute('download') || ''); }
    else if (link.target === '_blank') { event.preventDefault(); handle(href); }
  }, true);
})();
""".trimIndent()
}
