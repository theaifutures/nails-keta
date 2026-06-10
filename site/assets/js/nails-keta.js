// Nails Keta — shared site behaviour: sticky nav, WhatsApp links, floating button, contact form.
(function () {
  var NK = window.NK || {};
  var waHref = "https://wa.me/" + NK.whatsapp + "?text=" + encodeURIComponent(NK.waText || "");

  // Always-visible sticky navigation, injected on every page (the template's own
  // top navbar is display:none and its only links sit below a 100vh hero).
  var NAV_LINKS = [
    { href: "index.html", label: "Kreu" },
    { href: "rreth-nesh.html", label: "Rreth Nesh" },
    { href: "sherbimet.html", label: "Shërbimet" },
    { href: "galeria.html", label: "Galeria" },
    { href: "kontakt.html", label: "Kontakt" }
  ];

  function currentPage() {
    var p = location.pathname.split("/").pop();
    return p === "" ? "index.html" : p;
  }

  function buildNav() {
    var here = currentPage();
    var header = document.createElement("header");
    header.className = "nk-nav";

    var brand = document.createElement("a");
    brand.className = "nk-nav-brand";
    brand.href = "index.html";
    brand.setAttribute("aria-label", "Nails Keta — Kreu");
    var brandImg = document.createElement("img");
    brandImg.src = "assets/img/favicon.svg";
    brandImg.alt = "";
    brandImg.className = "nk-nav-logo";
    var brandTxt = document.createElement("span");
    brandTxt.textContent = "Nails Keta";
    brand.appendChild(brandImg);
    brand.appendChild(brandTxt);

    var toggle = document.createElement("button");
    toggle.className = "nk-nav-toggle";
    toggle.setAttribute("aria-label", "Hap menunë");
    toggle.innerHTML = "<span></span><span></span><span></span>";

    var nav = document.createElement("nav");
    nav.className = "nk-nav-links";
    NAV_LINKS.forEach(function (l) {
      var a = document.createElement("a");
      a.href = l.href;
      a.textContent = l.label;
      if (l.href === here) a.className = "active";
      nav.appendChild(a);
    });
    var cta = document.createElement("a");
    cta.href = "rezervo.html";
    cta.textContent = "Rezervo";
    cta.className = "nk-nav-cta" + (here === "rezervo.html" ? " active" : "");
    nav.appendChild(cta);

    toggle.addEventListener("click", function () {
      header.classList.toggle("open");
    });
    nav.addEventListener("click", function () { header.classList.remove("open"); });

    header.appendChild(brand);
    header.appendChild(nav);
    header.appendChild(toggle);
    document.body.insertBefore(header, document.body.firstChild);
  }

  document.addEventListener("DOMContentLoaded", function () {
    buildNav();

    // any <a data-wa> becomes a WhatsApp deep link
    var links = document.querySelectorAll("a[data-wa]");
    for (var i = 0; i < links.length; i++) {
      links[i].setAttribute("href", waHref);
      links[i].setAttribute("target", "_blank");
      links[i].setAttribute("rel", "noopener");
    }

    // floating WhatsApp button on every page
    var fab = document.createElement("a");
    fab.href = waHref;
    fab.target = "_blank";
    fab.rel = "noopener";
    fab.className = "nk-wa-fab";
    fab.setAttribute("aria-label", "Na shkruani në WhatsApp");
    fab.innerHTML =
      '<svg viewBox="0 0 32 32" width="30" height="30" fill="#fff" aria-hidden="true">' +
      '<path d="M16 3C9.4 3 4 8.3 4 14.9c0 2.6.8 5 2.3 7L4 29l7.3-2.3c1.5.8 3.1 1.2 4.7 1.2 6.6 0 12-5.3 12-11.9S22.6 3 16 3zm0 21.8c-1.5 0-3-.4-4.3-1.1l-.3-.2-4.3 1.4 1.4-4.2-.2-.3c-1.3-1.6-2-3.6-2-5.6 0-5.4 4.4-9.8 9.8-9.8s9.8 4.4 9.8 9.8-4.5 10-9.9 10zm5.4-7.3c-.3-.1-1.7-.9-2-1s-.5-.1-.7.1-.8 1-.9 1.2-.3.2-.6.1c-.3-.1-1.2-.5-2.4-1.5-.9-.8-1.5-1.8-1.7-2.1s0-.5.1-.6l.4-.5c.1-.2.2-.3.3-.5s0-.4 0-.5-.7-1.6-.9-2.2c-.2-.6-.5-.5-.7-.5h-.6c-.2 0-.5.1-.8.4s-1.1 1-1.1 2.5 1.1 2.9 1.3 3.1c.2.2 2.2 3.4 5.4 4.8.8.3 1.4.5 1.8.7.8.2 1.5.2 2 .1.6-.1 1.7-.7 2-1.4.2-.7.2-1.3.2-1.4-.1-.2-.3-.2-.6-.4z"/></svg>';
    document.body.appendChild(fab);

    // phone links get the configured number
    var tels = document.querySelectorAll("a[data-tel]");
    for (var j = 0; j < tels.length; j++) {
      tels[j].setAttribute("href", "tel:" + NK.phoneHref);
      if (tels[j].getAttribute("data-tel") === "text") tels[j].textContent = NK.phoneDisplay;
    }

    // contact form -> our backend (the template form is a static Webflow form)
    var form = document.getElementById("nk-contact-form");
    if (form) {
      form.addEventListener("submit", function (e) {
        e.preventDefault();
        var wrapper = form.closest(".w-form");
        var payload = {
          name: (form.querySelector("#contact-name") || {}).value || "",
          email: (form.querySelector("#contact-email") || {}).value || "",
          message: (form.querySelector("#contact-message") || {}).value || "",
          website: (form.querySelector("#nk-hp") || {}).value || ""
        };
        fetch("/api/contact", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload)
        })
          .then(function (r) { if (!r.ok) throw new Error("bad status"); return r.json(); })
          .then(function () {
            form.style.display = "none";
            wrapper.querySelector(".w-form-done").style.display = "block";
          })
          .catch(function () {
            wrapper.querySelector(".w-form-fail").style.display = "block";
          });
      });
    }
  });
})();
