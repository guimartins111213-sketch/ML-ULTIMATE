/* Shared between the local Central and its isolated mobile demonstration. */
(function (root) {
  "use strict";
  function escape(value) {
    return String(value ?? "").replace(/[&<>"']/g, ch =>
      ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
  }

  function chronology(events) {
    const seen = new Set();
    return events.filter(event => {
      if (!event || !event.id || seen.has(event.id)) return false;
      seen.add(event.id);
      return true;
    }).sort((a, b) => String(b.date || "").localeCompare(String(a.date || "")));
  }

  function cover(match, label, image, destination) {
    if (!match) return "";
    const date = match.date.split("-").reverse().join("/");
    return '<section class="md-cover"><div class="md-visual" aria-hidden="true">' +
      (image ? '<img src="' + escape(image) + '" alt="">' : '') +
      '</div><div class="md-copy"><p class="md-kicker">' + escape(label) +
      '</p><p class="md-meta">Rodada ' + escape(match.round) + ' · ' + escape(date) +
      '</p><h2>' + escape(match.home) + '<span class="md-score">' + escape(match.homeGoals) +
      ' – ' + escape(match.awayGoals) + '</span>' + escape(match.away) +
      '</h2>' + (destination ? '<a class="md-link" href="' + escape(destination) +
      '">Abrir partida</a>' : '') + '</div></section>';
  }
  const api = Object.freeze({escape, chronology, cover});
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.MLUMatchday = api;
})(globalThis);
