// Nails Keta — booking wizard. All DOM built with createElement (no HTML injection).
(function () {
  "use strict";

  var MONTHS = ["Janar", "Shkurt", "Mars", "Prill", "Maj", "Qershor",
    "Korrik", "Gusht", "Shtator", "Tetor", "Nëntor", "Dhjetor"];
  var DOW = ["Hën", "Mar", "Mër", "Enj", "Pre", "Sht", "Die"];

  var state = {
    services: [],          // from API
    selected: {},          // id -> service
    duration: 0,
    price: 0,
    viewYear: 0, viewMonth: 0,   // displayed month
    dayInfo: {},           // date -> {open, has_slots}
    date: null,
    startMin: null,
    horizonDays: 60
  };

  function $(id) { return document.getElementById(id); }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }
  function pad(n) { return (n < 10 ? "0" : "") + n; }
  function fmtMin(m) { return pad(Math.floor(m / 60)) + ":" + pad(m % 60); }
  function fmtDur(m) {
    var h = Math.floor(m / 60), r = m % 60;
    if (h && r) return h + " orë " + r + " min";
    if (h) return h + (h === 1 ? " orë" : " orë");
    return r + " min";
  }
  // "1 000 L" with a non-breaking space, consistent across the whole site
  function fmtPrice(p) { return String(p).replace(/\B(?=(\d{3})+(?!\d))/g, " ") + " L"; }
  function isoDate(y, m, d) { return y + "-" + pad(m + 1) + "-" + pad(d); }
  function api(path) {
    return fetch(path).then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    });
  }

  // ----- step 1: services -----
  function renderServices() {
    var box = $("nk-services");
    box.textContent = "";
    var cats = [];
    var byCat = {};
    state.services.forEach(function (s) {
      if (!byCat[s.category]) { byCat[s.category] = []; cats.push(s.category); }
      byCat[s.category].push(s);
    });
    cats.forEach(function (cat) {
      box.appendChild(el("div", "nk-cat-title", cat));
      byCat[cat].forEach(function (s) {
        var row = el("label", "nk-svc");
        var cb = document.createElement("input");
        cb.type = "checkbox";
        cb.value = s.id;
        cb.addEventListener("change", function () {
          if (cb.checked) { state.selected[s.id] = s; row.classList.add("on"); }
          else { delete state.selected[s.id]; row.classList.remove("on"); }
          recompute();
        });
        row.appendChild(cb);
        row.appendChild(el("span", "nk-svc-name", s.name));
        row.appendChild(el("span", "nk-svc-meta", fmtDur(s.duration_min)));
        row.appendChild(el("span", "nk-svc-price", fmtPrice(s.price_lek)));
        box.appendChild(row);
      });
    });
  }

  function recompute() {
    var dur = 0, price = 0, n = 0;
    Object.keys(state.selected).forEach(function (k) {
      dur += state.selected[k].duration_min;
      price += state.selected[k].price_lek;
      n++;
    });
    // actual total time — start times stay on the 30-min grid (that's the buffer),
    // but a 45-min service must book exactly 45 min, not a padded hour
    state.duration = dur;
    state.price = price;
    var tot = $("nk-total");
    if (n > 0) {
      tot.style.display = "flex";
      $("nk-total-dur").textContent = "Kohëzgjatja gjithsej: " + fmtDur(state.duration);
      $("nk-total-price").textContent = "Çmimi gjithsej: " + fmtPrice(price);
      $("nk-step-day").style.display = "block";
      loadMonth();
    } else {
      tot.style.display = "none";
      $("nk-step-day").style.display = "none";
    }
    // any change resets later steps
    state.date = null; state.startMin = null;
    $("nk-step-slot").style.display = "none";
    $("nk-step-form").style.display = "none";
  }

  // ----- step 2: day grid -----
  function loadMonth() {
    var y = state.viewYear, m = state.viewMonth;
    $("nk-month-label").textContent = MONTHS[m] + " " + y;
    var first = new Date(y, m, 1);
    var last = new Date(y, m + 1, 0);
    var from = isoDate(y, m, 1);
    var to = isoDate(y, m, last.getDate());
    api("/api/availability/days?from=" + from + "&to=" + to + "&duration=" + state.duration)
      .then(function (days) {
        state.dayInfo = {};
        days.forEach(function (d) { state.dayInfo[d.date] = d; });
        renderDays(first, last);
      })
      .catch(function () { renderDays(first, last); });
    updateNavButtons();
  }

  function renderDays(first, last) {
    var grid = $("nk-days");
    grid.textContent = "";
    DOW.forEach(function (d) { grid.appendChild(el("div", "nk-day-head", d)); });
    var lead = (first.getDay() + 6) % 7; // Monday-first offset
    for (var i = 0; i < lead; i++) grid.appendChild(el("div", "nk-day off", ""));
    var today = new Date(); today.setHours(0, 0, 0, 0);
    var horizon = new Date(today.getTime() + state.horizonDays * 86400000);
    for (var d = 1; d <= last.getDate(); d++) {
      var dt = new Date(first.getFullYear(), first.getMonth(), d);
      var key = isoDate(dt.getFullYear(), dt.getMonth(), d);
      var cell = el("div", "nk-day", String(d));
      var info = state.dayInfo[key];
      var inRange = dt >= today && dt <= horizon;
      if (!inRange || !info || !info.open) cell.classList.add("closed");
      else if (!info.has_slots) cell.classList.add("full");
      else {
        (function (k, c) {
          c.addEventListener("click", function () { pickDay(k, c); });
        })(key, cell);
      }
      if (state.date === key) cell.classList.add("sel");
      grid.appendChild(cell);
    }
  }

  function updateNavButtons() {
    var now = new Date();
    var minY = now.getFullYear(), minM = now.getMonth();
    var horizon = new Date(now.getTime() + state.horizonDays * 86400000);
    $("nk-prev").disabled = (state.viewYear < minY) ||
      (state.viewYear === minY && state.viewMonth <= minM);
    $("nk-next").disabled = (state.viewYear > horizon.getFullYear()) ||
      (state.viewYear === horizon.getFullYear() && state.viewMonth >= horizon.getMonth());
  }

  function pickDay(dateStr, cell) {
    state.date = dateStr; state.startMin = null;
    var cells = document.querySelectorAll(".nk-day.sel");
    for (var i = 0; i < cells.length; i++) cells[i].classList.remove("sel");
    cell.classList.add("sel");
    $("nk-step-form").style.display = "none";
    $("nk-step-slot").style.display = "block";
    var parts = dateStr.split("-");
    $("nk-slot-hint").textContent = "Oraret e lira për " + parts[2] + " " +
      MONTHS[parseInt(parts[1], 10) - 1] + " " + parts[0] + ":";
    var slotBox = $("nk-slots");
    slotBox.textContent = "Duke kontrolluar oraret…";
    api("/api/availability/day?date=" + dateStr + "&duration=" + state.duration)
      .then(function (res) {
        slotBox.textContent = "";
        if (!res.slots.length) {
          slotBox.appendChild(el("p", "nk-muted", "Nuk ka orare të lira për këtë ditë."));
          return;
        }
        res.slots.forEach(function (m) {
          var chip = el("button", "nk-slot", fmtMin(m));
          chip.type = "button";
          chip.addEventListener("click", function () {
            state.startMin = m;
            var sels = slotBox.querySelectorAll(".nk-slot.sel");
            for (var i = 0; i < sels.length; i++) sels[i].classList.remove("sel");
            chip.classList.add("sel");
            $("nk-step-form").style.display = "block";
          });
          slotBox.appendChild(chip);
        });
      })
      .catch(function () {
        slotBox.textContent = "";
        slotBox.appendChild(el("p", "nk-msg-err", "Gabim gjatë ngarkimit të orareve. Provoni përsëri."));
      });
  }

  // ----- step 4: submit -----
  function submitBooking(e) {
    e.preventDefault();
    var err = $("nk-err");
    err.style.display = "none";
    if (!state.date || state.startMin === null || !Object.keys(state.selected).length) {
      err.textContent = "Ju lutemi zgjidhni shërbimet, ditën dhe orën.";
      err.style.display = "block";
      return;
    }
    var btn = $("nk-submit");
    btn.disabled = true;
    var payload = {
      services: Object.keys(state.selected).map(Number),
      date: state.date,
      start_min: state.startMin,
      name: $("nk-name").value.trim(),
      phone: $("nk-phone").value.trim(),
      email: $("nk-email").value.trim(),
      note: $("nk-note").value.trim(),
      website: $("nk-bhp").value
    };
    fetch("/api/bookings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    })
      .then(function (r) {
        if (r.status === 409) throw new Error("conflict");
        if (!r.ok) throw new Error("bad");
        return r.json();
      })
      .then(function (res) { showSuccess(res); })
      .catch(function (ex) {
        btn.disabled = false;
        if (ex.message === "conflict") {
          err.textContent = "Na vjen keq — ky orar sapo u zu. Ju lutemi zgjidhni një orar tjetër.";
          // refresh the day's slots
          var selCell = document.querySelector(".nk-day.sel");
          if (selCell) pickDay(state.date, selCell);
        } else {
          err.textContent = "Gabim gjatë rezervimit. Provoni përsëri ose na shkruani në WhatsApp.";
        }
        err.style.display = "block";
      });
  }

  function showSuccess(res) {
    $("nk-wizard").style.display = "none";
    $("nk-success").style.display = "block";
    var names = Object.keys(state.selected).map(function (k) { return state.selected[k].name; });
    var parts = state.date.split("-");
    var when = parts[2] + " " + MONTHS[parseInt(parts[1], 10) - 1] + " " + parts[0] +
      ", ora " + fmtMin(state.startMin);
    var sum = $("nk-summary");
    sum.textContent = "";
    sum.appendChild(el("div", null, "Shërbimet: " + names.join(", ")));
    sum.appendChild(el("div", null, "Data: " + when));
    sum.appendChild(el("div", null, "Kohëzgjatja: " + fmtDur(state.duration) +
      " • Çmimi: " + fmtPrice(state.price)));
    var NK = window.NK || {};
    var text = "Përshëndetje Nails Keta! Sapo rezervova online: " + names.join(", ") +
      " më " + when + ". Emri: " + $("nk-name").value.trim();
    $("nk-wa-confirm").href = "https://wa.me/" + NK.whatsapp + "?text=" + encodeURIComponent(text);
    window.scrollTo(0, 0);
  }

  // ----- init -----
  document.addEventListener("DOMContentLoaded", function () {
    var now = new Date();
    state.viewYear = now.getFullYear();
    state.viewMonth = now.getMonth();
    $("nk-prev").addEventListener("click", function () {
      state.viewMonth--; if (state.viewMonth < 0) { state.viewMonth = 11; state.viewYear--; }
      loadMonth();
    });
    $("nk-next").addEventListener("click", function () {
      state.viewMonth++; if (state.viewMonth > 11) { state.viewMonth = 0; state.viewYear++; }
      loadMonth();
    });
    $("nk-book-form").addEventListener("submit", submitBooking);
    api("/api/services")
      .then(function (services) { state.services = services; renderServices(); })
      .catch(function () {
        $("nk-services").textContent =
          "Rezervimi online nuk është i disponueshëm për momentin. Na shkruani në WhatsApp ose na telefononi.";
      });
  });
})();
