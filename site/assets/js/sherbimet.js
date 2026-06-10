// Nails Keta — Services page rendered live from the database (/api/services).
// Whatever the admin adds/edits/deletes shows here; bookings never remove a service.
(function () {
  "use strict";
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }
  // thousands separated by a non-breaking space to match the site: "1 000 L"
  function price(p) { return String(p).replace(/\B(?=(\d{3})+(?!\d))/g, " ") + " L"; }

  function render(services) {
    var box = document.getElementById("nk-services-list");
    box.textContent = "";
    if (!services.length) {
      box.appendChild(el("p", "nk-muted", "Shërbimet do të shfaqen së shpejti."));
      return;
    }
    var cats = [], byCat = {};
    services.forEach(function (s) {
      if (!byCat[s.category]) { byCat[s.category] = []; cats.push(s.category); }
      byCat[s.category].push(s);
    });
    cats.forEach(function (cat) {
      var col = el("div", "nk-svc-cat");
      col.appendChild(el("h2", "heading-41", cat));
      byCat[cat].forEach(function (s) {
        var row = el("div", "div-block-24");
        row.appendChild(el("h3", "heading-32", s.name));
        row.appendChild(el("div", "div-block-23"));
        row.appendChild(el("h3", "heading-33", price(s.price_lek)));
        col.appendChild(row);
        var desc = el("div", "nk-svc-desc");
        if (s.description) desc.appendChild(el("h4", "heading-34", s.description));
        desc.appendChild(el("h5", "heading-36", "Kohëzgjatja: " + s.duration_min + " min."));
        col.appendChild(desc);
      });
      box.appendChild(col);
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    fetch("/api/services")
      .then(function (r) { if (!r.ok) throw new Error("bad"); return r.json(); })
      .then(render)
      .catch(function () {
        document.getElementById("nk-services-list").textContent =
          "Shërbimet nuk mund të ngarkohen tani. Provoni përsëri ose na shkruani në WhatsApp.";
      });
  });
})();
