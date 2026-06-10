// Nails Keta — Gallery rendered live from the database (/api/gallery).
// The admin uploads/removes images; this page reflects it. Click = lightbox.
(function () {
  "use strict";

  function buildLightbox() {
    var lb = document.createElement("div");
    lb.className = "nk-lightbox";
    var close = document.createElement("button");
    close.className = "nk-lb-close";
    close.setAttribute("aria-label", "Mbyll");
    close.textContent = "×";
    var img = document.createElement("img");
    var cap = document.createElement("div");
    cap.className = "nk-lb-cap";
    lb.appendChild(close);
    lb.appendChild(img);
    lb.appendChild(cap);
    document.body.appendChild(lb);
    function hide() { lb.classList.remove("open"); }
    close.addEventListener("click", hide);
    lb.addEventListener("click", function (e) { if (e.target === lb) hide(); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape") hide(); });
    return {
      open: function (url, caption) {
        img.src = url;
        img.alt = caption || "";
        cap.textContent = caption || "";
        lb.classList.add("open");
      }
    };
  }

  document.addEventListener("DOMContentLoaded", function () {
    var box = document.getElementById("nk-gallery");
    var lb = buildLightbox();
    fetch("/api/gallery")
      .then(function (r) { if (!r.ok) throw new Error("bad"); return r.json(); })
      .then(function (items) {
        box.textContent = "";
        if (!items.length) {
          var p = document.createElement("p");
          p.className = "nk-muted nk-gallery-empty";
          p.textContent = "Galeria do të mbushet së shpejti me dizajnet tona.";
          box.appendChild(p);
          return;
        }
        items.forEach(function (it) {
          var a = document.createElement("a");
          a.href = "#";
          a.className = "gallery-lightbox w-inline-block";
          var img = document.createElement("img");
          img.src = it.url;
          img.alt = it.caption || "";
          img.loading = "lazy";
          img.className = "gallery-thumbnail";
          a.appendChild(img);
          a.addEventListener("click", function (e) {
            e.preventDefault();
            lb.open(it.url, it.caption);
          });
          box.appendChild(a);
        });
      })
      .catch(function () {
        box.textContent = "";
        var p = document.createElement("p");
        p.className = "nk-muted nk-gallery-empty";
        p.textContent = "Galeria nuk mund të ngarkohet tani.";
        box.appendChild(p);
      });
  });
})();
