// Nails Keta admin — vanilla JS, Albanian UI. DOM is built with createElement only.
(function () {
  "use strict";

  var DAYS = ["E hënë", "E martë", "E mërkurë", "E enjte", "E premte", "E shtunë", "E diel"];
  var DAYS_SHORT = ["Hën", "Mar", "Mër", "Enj", "Pre", "Sht", "Die"];
  var MONTHS = ["Janar", "Shkurt", "Mars", "Prill", "Maj", "Qershor",
    "Korrik", "Gusht", "Shtator", "Tetor", "Nëntor", "Dhjetor"];
  var CAL_START = 8 * 60, CAL_END = 21 * 60, HOUR_PX = 48;

  var state = { weekStart: null, services: [], hours: {} };

  function $(id) { return document.getElementById(id); }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }
  function pad(n) { return (n < 10 ? "0" : "") + n; }
  function fmtMin(m) { return pad(Math.floor(m / 60)) + ":" + pad(m % 60); }
  function hhmmToMin(v) {
    var p = (v || "").split(":");
    return parseInt(p[0], 10) * 60 + parseInt(p[1] || "0", 10);
  }
  function isoDate(d) {
    return d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate());
  }
  function api(method, path, body) {
    var opts = { method: method, headers: {} };
    if (body !== undefined) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
    return fetch(path, opts).then(function (r) {
      if (r.status === 401) { showLogin(); throw new Error("401"); }
      if (!r.ok) {
        return r.json().catch(function () { return {}; }).then(function (j) {
          throw new Error(j.detail || ("HTTP " + r.status));
        });
      }
      return r.json();
    });
  }

  // ---------------------------------------------------------------- auth
  function showLogin() {
    $("view-login").style.display = "flex";
    $("view-app").style.display = "none";
  }
  var _wired = false;
  function showApp() {
    $("view-login").style.display = "none";
    $("view-app").style.display = "block";
    if (!_wired) { wireGalleryUpload(); _wired = true; }
    initWeek();
    loadServices().then(renderCalendar);
    refreshBadges();
  }

  $("login-form").addEventListener("submit", function (e) {
    e.preventDefault();
    var err = $("login-err");
    err.style.display = "none";
    api("POST", "/api/admin/login", {
      username: $("login-user").value,
      password: $("login-pass").value
    }).then(showApp).catch(function (ex) {
      err.textContent = ex.message === "401" ? "Kredenciale të gabuara" : ex.message;
      err.style.display = "block";
    });
  });
  $("logout").addEventListener("click", function () {
    api("POST", "/api/admin/logout").then(showLogin).catch(showLogin);
  });

  // ---------------------------------------------------------------- tabs
  var tabBtns = document.querySelectorAll("#tabs button");
  for (var ti = 0; ti < tabBtns.length; ti++) {
    tabBtns[ti].addEventListener("click", function () {
      for (var i = 0; i < tabBtns.length; i++) tabBtns[i].classList.remove("on");
      this.classList.add("on");
      var tabs = document.querySelectorAll(".tab");
      for (var j = 0; j < tabs.length; j++) tabs[j].style.display = "none";
      var name = this.getAttribute("data-tab");
      $("tab-" + name).style.display = "block";
      closePanel();
      if (name === "cal") renderCalendar();
      if (name === "bookings") loadBookings();
      if (name === "messages") loadMessages();
      if (name === "services") renderServicesTab();
      if (name === "gallery") renderGalleryTab();
      if (name === "hours") renderHoursTab();
    });
  }

  function refreshBadges() {
    api("GET", "/api/admin/bookings?status=new").then(function (rows) {
      var b = $("badge-new");
      b.style.display = rows.length ? "inline-block" : "none";
      b.textContent = rows.length;
    }).catch(function () {});
    api("GET", "/api/admin/messages").then(function (rows) {
      var unread = rows.filter(function (m) { return !m.read; }).length;
      var b = $("badge-msg");
      b.style.display = unread ? "inline-block" : "none";
      b.textContent = unread;
    }).catch(function () {});
  }

  // ---------------------------------------------------------------- calendar
  function initWeek() {
    var now = new Date();
    var monday = new Date(now);
    monday.setDate(now.getDate() - ((now.getDay() + 6) % 7));
    monday.setHours(0, 0, 0, 0);
    state.weekStart = monday;
  }
  $("cal-prev").addEventListener("click", function () { shiftWeek(-7); });
  $("cal-next").addEventListener("click", function () { shiftWeek(7); });
  $("cal-today").addEventListener("click", function () { initWeek(); renderCalendar(); });
  function shiftWeek(days) {
    state.weekStart = new Date(state.weekStart.getTime() + days * 86400000);
    renderCalendar();
  }

  function renderCalendar() {
    var ws = state.weekStart;
    var we = new Date(ws.getTime() + 6 * 86400000);
    $("cal-label").textContent = ws.getDate() + " " + MONTHS[ws.getMonth()] +
      " - " + we.getDate() + " " + MONTHS[we.getMonth()] + " " + we.getFullYear();
    Promise.all([
      api("GET", "/api/admin/agenda?from=" + isoDate(ws) + "&to=" + isoDate(we)),
      api("GET", "/api/admin/hours")
    ]).then(function (res) {
      state.hours = res[1];
      drawGrid(res[0]);
    }).catch(function () {});
  }

  function drawGrid(agenda) {
    var grid = $("cal-grid");
    grid.textContent = "";
    grid.appendChild(el("div", "cal-corner", ""));
    var todayKey = isoDate(new Date());
    var d;
    for (d = 0; d < 7; d++) {
      var day = new Date(state.weekStart.getTime() + d * 86400000);
      var head = el("div", "cal-dayhead", DAYS_SHORT[d] + " " + day.getDate() + "/" + (day.getMonth() + 1));
      if (isoDate(day) === todayKey) head.classList.add("today");
      grid.appendChild(head);
    }
    var colH = (CAL_END - CAL_START) / 60 * HOUR_PX;
    var gutter = el("div", "cal-gutter");
    gutter.style.height = colH + "px";
    for (var h = CAL_START; h <= CAL_END; h += 60) {
      var lbl = el("div", "hour", fmtMin(h));
      lbl.style.top = ((h - CAL_START) / 60 * HOUR_PX) + "px";
      gutter.appendChild(lbl);
    }
    grid.appendChild(gutter);

    var byDay = {};
    agenda.bookings.forEach(function (b) {
      if (b.status === "cancelled") return;
      (byDay[b.date] = byDay[b.date] || []).push({ kind: "booking", data: b });
    });
    agenda.blocks.forEach(function (bl) {
      (byDay[bl.date] = byDay[bl.date] || []).push({ kind: "block", data: bl });
    });

    for (d = 0; d < 7; d++) {
      var dayDate = new Date(state.weekStart.getTime() + d * 86400000);
      var key = isoDate(dayDate);
      var col = el("div", "cal-col");
      col.style.height = colH + "px";
      var wh = state.hours[String(d)];
      if (!wh) col.classList.add("closed");
      for (var hh = CAL_START + 60; hh < CAL_END; hh += 60) {
        var line = el("div", "hline");
        line.style.top = ((hh - CAL_START) / 60 * HOUR_PX) + "px";
        col.appendChild(line);
      }
      (byDay[key] || []).forEach(function (ev) {
        var b = ev.data;
        var top = (Math.max(b.start_min, CAL_START) - CAL_START) / 60 * HOUR_PX;
        var height = (Math.min(b.end_min, CAL_END) - Math.max(b.start_min, CAL_START)) / 60 * HOUR_PX;
        if (height <= 0) return;
        var box = el("div", "cal-ev " + (ev.kind === "block" ? "block" : b.status));
        box.style.top = top + "px";
        box.style.height = Math.max(height - 2, 14) + "px";
        if (ev.kind === "block") {
          box.appendChild(el("div", null, b.label || "E zënë"));
        } else {
          box.appendChild(el("div", null, b.customer_name));
        }
        var sm = el("small", null, fmtMin(b.start_min) + " - " + fmtMin(b.end_min));
        box.appendChild(sm);
        box.addEventListener("click", function (e) {
          e.stopPropagation();
          if (ev.kind === "block") showBlockPanel(b);
          else showBookingPanel(b);
        });
        col.appendChild(box);
      });
      (function (k, c) {
        c.addEventListener("click", function (e) {
          var rect = c.getBoundingClientRect();
          var min = CAL_START + Math.floor((e.clientY - rect.top) / HOUR_PX * 60 / 30) * 30;
          showCreatePanel(k, min);
        });
      })(key, col);
      grid.appendChild(col);
    }
  }

  // ---------------------------------------------------------------- panel
  function openPanel(title) {
    $("panel").style.display = "block";
    $("panel-title").textContent = title;
    var body = $("panel-body");
    body.textContent = "";
    return body;
  }
  function closePanel() { $("panel").style.display = "none"; }
  $("panel-close").addEventListener("click", closePanel);

  function dl(body, pairs) {
    var list = el("dl");
    pairs.forEach(function (p) {
      if (!p[1]) return;
      list.appendChild(el("dt", null, p[0]));
      list.appendChild(el("dd", null, p[1]));
    });
    body.appendChild(list);
  }

  function showBookingPanel(b) {
    var body = openPanel("Rezervim #" + b.id);
    var st = el("span", "status " + b.status,
      b.status === "new" ? "I ri" : b.status === "confirmed" ? "I konfirmuar" : "I anuluar");
    body.appendChild(st);
    dl(body, [
      ["Klientja", b.customer_name],
      ["Telefoni", b.phone],
      ["Email", b.email],
      ["Data", b.date],
      ["Ora", fmtMin(b.start_min) + " - " + fmtMin(b.end_min)],
      ["Kohëzgjatja", b.total_duration ? b.total_duration + " min" : ""],
      ["Shërbimet", (b.service_names || []).join(", ")],
      ["Çmimi", b.total_price ? b.total_price + " L" : ""],
      ["Shënim", b.note],
      ["Burimi", b.source === "web" ? "Rezervim online" : "Shtuar manualisht"],
      ["Krijuar", b.created_at]
    ]);
    var actions = el("div", "actions");
    if (b.status === "new") {
      var ok = el("button", null, "Konfirmo");
      ok.addEventListener("click", function () { patchBooking(b.id, "confirmed"); });
      actions.appendChild(ok);
    }
    if (b.status !== "cancelled") {
      var no = el("button", "ghost", "Anulo rezervimin");
      no.addEventListener("click", function () { patchBooking(b.id, "cancelled"); });
      actions.appendChild(no);
    } else {
      var re = el("button", "ghost", "Rikthe si të ri");
      re.addEventListener("click", function () { patchBooking(b.id, "new"); });
      actions.appendChild(re);
    }
    if (b.phone) {
      var wa = el("a", null, "Hap në WhatsApp");
      wa.href = "https://wa.me/" + b.phone.replace(/[^0-9]/g, "");
      wa.target = "_blank";
      wa.rel = "noopener";
      actions.appendChild(wa);
    }
    body.appendChild(actions);
  }

  function patchBooking(id, status) {
    api("PATCH", "/api/admin/bookings/" + id, { status: status }).then(function () {
      closePanel();
      renderCalendar();
      loadBookings();
      refreshBadges();
    }).catch(function (ex) { alert(ex.message); });
  }

  function showBlockPanel(bl) {
    var body = openPanel("Bllokim");
    dl(body, [
      ["Etiketa", bl.label || "E zënë"],
      ["Data", bl.date],
      ["Ora", fmtMin(bl.start_min) + " - " + fmtMin(bl.end_min)]
    ]);
    var actions = el("div", "actions");
    var del = el("button", "ghost", "Fshi bllokimin");
    del.addEventListener("click", function () {
      api("DELETE", "/api/admin/blocks/" + bl.id).then(function () {
        closePanel();
        renderCalendar();
      }).catch(function (ex) { alert(ex.message); });
    });
    actions.appendChild(del);
    body.appendChild(actions);
  }

  function field(body, labelText, input) {
    var f = el("div", "field");
    var lab = el("label", null, labelText);
    f.appendChild(lab);
    f.appendChild(input);
    body.appendChild(f);
    return input;
  }

  function showCreatePanel(dateStr, startMin) {
    var body = openPanel("Shto në kalendar");
    startMin = Math.max(CAL_START, Math.min(startMin || CAL_START, CAL_END - 30));

    var typeSel = document.createElement("select");
    typeSel.appendChild(new Option("Bllokim (e zënë)", "block"));
    typeSel.appendChild(new Option("Rezervim manual (klient nga WhatsApp)", "booking"));
    field(body, "Lloji", typeSel);

    var dateIn = document.createElement("input");
    dateIn.type = "date";
    dateIn.value = dateStr;
    field(body, "Data", dateIn);

    var startIn = document.createElement("input");
    startIn.type = "time";
    startIn.step = 1800;
    startIn.value = fmtMin(startMin);
    field(body, "Ora e fillimit", startIn);

    // block-only
    var blockBox = el("div");
    var endIn = document.createElement("input");
    endIn.type = "time";
    endIn.step = 1800;
    endIn.value = fmtMin(Math.min(startMin + 60, CAL_END));
    field(blockBox, "Ora e mbarimit", endIn);
    var labelIn = document.createElement("input");
    labelIn.type = "text";
    labelIn.placeholder = "p.sh. Pushim, Klient privat…";
    field(blockBox, "Etiketa (opsionale)", labelIn);
    body.appendChild(blockBox);

    // booking-only
    var bookBox = el("div");
    bookBox.style.display = "none";
    var nameIn = document.createElement("input");
    nameIn.type = "text";
    field(bookBox, "Emri i klientes *", nameIn);
    var phoneIn = document.createElement("input");
    phoneIn.type = "tel";
    field(bookBox, "Telefoni (opsionale)", phoneIn);
    var pick = el("div", "svc-pick");
    state.services.forEach(function (s) {
      var lab = el("label");
      var cb = document.createElement("input");
      cb.type = "checkbox";
      cb.value = s.id;
      lab.appendChild(cb);
      lab.appendChild(document.createTextNode(s.name + " (" + s.duration_min + " min)"));
      pick.appendChild(lab);
    });
    var f2 = el("div", "field");
    f2.appendChild(el("label", null, "Shërbimet"));
    f2.appendChild(pick);
    bookBox.appendChild(f2);
    var durIn = document.createElement("input");
    durIn.type = "number";
    durIn.min = 15;
    durIn.step = 15;
    durIn.placeholder = "automatike nga shërbimet";
    field(bookBox, "Kohëzgjatja në minuta (opsionale)", durIn);
    var noteIn = document.createElement("input");
    noteIn.type = "text";
    field(bookBox, "Shënim (opsionale)", noteIn);
    body.appendChild(bookBox);

    typeSel.addEventListener("change", function () {
      var isBlock = typeSel.value === "block";
      blockBox.style.display = isBlock ? "block" : "none";
      bookBox.style.display = isBlock ? "none" : "block";
    });

    var errP = el("p", "err", "");
    errP.style.display = "none";
    var actions = el("div", "actions");
    var save = el("button", null, "Ruaj");
    save.addEventListener("click", function () {
      errP.style.display = "none";
      var start = hhmmToMin(startIn.value);
      var p;
      if (typeSel.value === "block") {
        p = api("POST", "/api/admin/blocks", {
          date: dateIn.value, start_min: start,
          end_min: hhmmToMin(endIn.value), label: labelIn.value.trim()
        });
      } else {
        var ids = [];
        var cbs = pick.querySelectorAll("input:checked");
        for (var i = 0; i < cbs.length; i++) ids.push(parseInt(cbs[i].value, 10));
        p = api("POST", "/api/admin/bookings", {
          services: ids,
          duration_min: durIn.value ? parseInt(durIn.value, 10) : null,
          date: dateIn.value, start_min: start,
          name: nameIn.value.trim(), phone: phoneIn.value.trim(),
          note: noteIn.value.trim()
        });
      }
      p.then(function () {
        closePanel();
        renderCalendar();
        refreshBadges();
      }).catch(function (ex) {
        errP.textContent = ex.message;
        errP.style.display = "block";
      });
    });
    actions.appendChild(save);
    body.appendChild(actions);
    body.appendChild(errP);
  }

  // ---------------------------------------------------------------- bookings tab
  $("bk-filter").addEventListener("change", loadBookings);
  function loadBookings() {
    var status = $("bk-filter").value;
    api("GET", "/api/admin/bookings" + (status ? "?status=" + status : ""))
      .then(function (rows) {
        var list = $("bk-list");
        list.textContent = "";
        if (!rows.length) {
          list.appendChild(el("p", "muted", "Nuk ka rezervime."));
          return;
        }
        rows.forEach(function (b) {
          var card = el("div", "card");
          var grow = el("div", "grow");
          grow.appendChild(el("h4", null, b.customer_name + " — " + b.date + " " +
            fmtMin(b.start_min) + "-" + fmtMin(b.end_min)));
          var meta = el("div", "meta");
          meta.appendChild(el("div", null, "Shërbimet: " + (b.service_names || []).join(", ")));
          meta.appendChild(el("div", null, "Tel: " + (b.phone || "-") +
            (b.email ? " • Email: " + b.email : "") + " • Çmimi: " + b.total_price + " L"));
          if (b.note) meta.appendChild(el("div", null, "Shënim: " + b.note));
          meta.appendChild(el("div", null,
            (b.source === "web" ? "Online" : "Manual") + " • krijuar " + b.created_at));
          grow.appendChild(meta);
          card.appendChild(grow);
          card.appendChild(el("span", "status " + b.status,
            b.status === "new" ? "I ri" : b.status === "confirmed" ? "I konfirmuar" : "I anuluar"));
          var act = el("div", "row-actions");
          if (b.status === "new") {
            var ok = el("button", null, "Konfirmo");
            ok.addEventListener("click", function () { patchBooking(b.id, "confirmed"); });
            act.appendChild(ok);
          }
          if (b.status !== "cancelled") {
            var no = el("button", "ghost", "Anulo");
            no.addEventListener("click", function () { patchBooking(b.id, "cancelled"); });
            act.appendChild(no);
          }
          card.appendChild(act);
          list.appendChild(card);
        });
      }).catch(function () {});
  }

  // ---------------------------------------------------------------- messages tab
  function loadMessages() {
    api("GET", "/api/admin/messages").then(function (rows) {
      var list = $("msg-list");
      list.textContent = "";
      if (!rows.length) {
        list.appendChild(el("p", "muted", "Nuk ka mesazhe."));
        return;
      }
      rows.forEach(function (m) {
        var card = el("div", "card" + (m.read ? "" : " unread"));
        var grow = el("div", "grow");
        grow.appendChild(el("h4", null, m.name + " <" + m.email + ">"));
        grow.appendChild(el("div", "meta", m.message));
        grow.appendChild(el("div", "meta", m.created_at));
        card.appendChild(grow);
        if (!m.read) {
          var btn = el("button", "ghost", "Shëno si të lexuar");
          btn.addEventListener("click", function () {
            api("PATCH", "/api/admin/messages/" + m.id, { read: true })
              .then(function () { loadMessages(); refreshBadges(); })
              .catch(function (ex) { alert(ex.message); });
          });
          card.appendChild(btn);
        }
        list.appendChild(card);
      });
    }).catch(function () {});
  }

  // ---------------------------------------------------------------- services tab
  function loadServices() {
    return api("GET", "/api/admin/services").then(function (rows) {
      state.services = rows;
      return rows;
    }).catch(function () { return []; });
  }

  function svcHeader() {
    var head = el("div", "svc-row head");
    ["Emri", "Kategoria", "Minuta", "Çmimi (L)", "Aktiv", "", ""].forEach(function (t) {
      head.appendChild(el("div", null, t));
    });
    return head;
  }

  function renderServicesTab() {
    loadServices().then(function (rows) {
      var list = $("svc-list");
      list.textContent = "";
      list.appendChild(svcHeader());
      rows.forEach(function (s) {
        var row = el("div", "svc-row");
        var name = document.createElement("input"); name.type = "text"; name.value = s.name;
        var cat = document.createElement("input"); cat.type = "text"; cat.value = s.category;
        var dur = document.createElement("input"); dur.type = "number"; dur.min = 5; dur.value = s.duration_min;
        var price = document.createElement("input"); price.type = "number"; price.min = 0; price.value = s.price_lek;
        var swLab = el("label", "sw");
        var sw = document.createElement("input"); sw.type = "checkbox"; sw.checked = !!s.active;
        swLab.appendChild(sw);
        var save = el("button", null, "Ruaj");
        save.addEventListener("click", function () {
          api("PATCH", "/api/admin/services/" + s.id, {
            name: name.value.trim(), category: cat.value.trim(),
            duration_min: parseInt(dur.value, 10), price_lek: parseInt(price.value, 10),
            active: sw.checked
          }).then(function () {
            save.textContent = "U ruajt ✓";
            setTimeout(function () { save.textContent = "Ruaj"; }, 1500);
          }).catch(function (ex) { alert(ex.message); });
        });
        var del = el("button", "ghost danger", "Fshi");
        del.addEventListener("click", function () {
          if (!confirm("Të fshihet shërbimi \"" + s.name + "\"? Rezervimet ekzistuese nuk preken.")) return;
          api("DELETE", "/api/admin/services/" + s.id)
            .then(renderServicesTab)
            .catch(function (ex) { alert(ex.message); });
        });
        [name, cat, dur, price].forEach(function (i) { row.appendChild(i); });
        row.appendChild(swLab);
        row.appendChild(save);
        row.appendChild(del);
        list.appendChild(row);
      });

      var nw = $("svc-new");
      nw.textContent = "";
      var row = el("div", "svc-row");
      var name = document.createElement("input"); name.type = "text"; name.placeholder = "Emri";
      var cat = document.createElement("input"); cat.type = "text"; cat.placeholder = "Kategoria";
      var dur = document.createElement("input"); dur.type = "number"; dur.placeholder = "min"; dur.min = 5;
      var price = document.createElement("input"); price.type = "number"; price.placeholder = "lekë"; price.min = 0;
      var spacer = el("div");
      var add = el("button", null, "Shto");
      add.addEventListener("click", function () {
        api("POST", "/api/admin/services", {
          name: name.value.trim(), category: cat.value.trim() || "Të tjera",
          duration_min: parseInt(dur.value, 10) || 30,
          price_lek: parseInt(price.value, 10) || 0
        }).then(renderServicesTab).catch(function (ex) { alert(ex.message); });
      });
      [name, cat, dur, price].forEach(function (i) { row.appendChild(i); });
      row.appendChild(spacer);
      row.appendChild(add);
      row.appendChild(el("div"));
      nw.appendChild(row);
    });
  }

  // ---------------------------------------------------------------- gallery tab
  function renderGalleryTab() {
    api("GET", "/api/admin/gallery").then(function (items) {
      var grid = $("gal-grid");
      grid.textContent = "";
      if (!items.length) {
        grid.appendChild(el("p", "muted", "Ende pa foto. Ngarkoni të parën më sipër."));
        return;
      }
      items.forEach(function (it) {
        var cell = el("div", "gal-cell");
        var img = document.createElement("img");
        img.src = it.url;
        img.alt = it.caption || "";
        img.loading = "lazy";
        cell.appendChild(img);
        if (it.caption) cell.appendChild(el("div", "gal-cap", it.caption));
        var del = el("button", "ghost danger", "Fshi");
        del.addEventListener("click", function () {
          if (!confirm("Të fshihet kjo foto nga galeria?")) return;
          api("DELETE", "/api/admin/gallery/" + it.id)
            .then(renderGalleryTab)
            .catch(function (ex) { alert(ex.message); });
        });
        cell.appendChild(del);
        grid.appendChild(cell);
      });
    }).catch(function () {});
  }

  function wireGalleryUpload() {
    var fileInput = $("gal-file");
    var label = document.querySelector("label[for='gal-file']");
    fileInput.addEventListener("change", function () {
      label.textContent = fileInput.files.length
        ? fileInput.files.length + " foto të zgjedhura" : "Zgjidh foto…";
    });
    $("gal-upload").addEventListener("click", function () {
      var files = fileInput.files;
      if (!files.length) { alert("Zgjidhni të paktën një foto."); return; }
      var caption = $("gal-caption").value;
      var status = $("gal-status");
      var btn = $("gal-upload");
      btn.disabled = true;
      var done = 0, failed = 0;
      var queue = Array.prototype.slice.call(files);
      function next() {
        if (!queue.length) {
          btn.disabled = false;
          status.textContent = "U ngarkuan " + done + (failed ? " (" + failed + " dështuan)" : "");
          fileInput.value = ""; $("gal-caption").value = "";
          label.textContent = "Zgjidh foto…";
          renderGalleryTab();
          return;
        }
        var f = queue.shift();
        status.textContent = "Duke ngarkuar… (" + (done + failed + 1) + "/" + files.length + ")";
        var fd = new FormData();
        fd.append("file", f);
        fd.append("caption", caption);
        fetch("/api/admin/gallery", { method: "POST", body: fd })
          .then(function (r) { if (!r.ok) throw new Error(); done++; })
          .catch(function () { failed++; })
          .then(next);
      }
      next();
    });
  }

  // ---------------------------------------------------------------- hours tab
  function renderHoursTab() {
    api("GET", "/api/admin/hours").then(function (hours) {
      state.hours = hours;
      var box = $("hours-form");
      box.textContent = "";
      var inputs = {};
      for (var d = 0; d < 7; d++) {
        var row = el("div", "hours-row");
        row.appendChild(el("strong", null, DAYS[d]));
        var closedLab = el("label", "sw");
        var closed = document.createElement("input");
        closed.type = "checkbox";
        var entry = hours[String(d)];
        closed.checked = !entry;
        closedLab.appendChild(closed);
        closedLab.appendChild(document.createTextNode(" Mbyllur"));
        var openIn = document.createElement("input");
        openIn.type = "time";
        openIn.value = entry ? fmtMin(entry.open) : "09:00";
        var closeIn = document.createElement("input");
        closeIn.type = "time";
        closeIn.value = entry ? fmtMin(entry.close) : "19:00";
        (function (o, c, cl) {
          function sync() { o.disabled = c.disabled = cl.checked; }
          cl.addEventListener("change", sync);
          sync();
        })(openIn, closeIn, closed);
        row.appendChild(closedLab);
        row.appendChild(openIn);
        row.appendChild(closeIn);
        box.appendChild(row);
        inputs[d] = { closed: closed, open: openIn, close: closeIn };
      }
      $("hours-save").onclick = function () {
        var payload = {};
        for (var d2 = 0; d2 < 7; d2++) {
          var i = inputs[d2];
          payload[String(d2)] = i.closed.checked ? null :
            { open: hhmmToMin(i.open.value), close: hhmmToMin(i.close.value) };
        }
        api("PUT", "/api/admin/hours", { hours: payload }).then(function () {
          var ok = $("hours-ok");
          ok.style.display = "inline";
          setTimeout(function () { ok.style.display = "none"; }, 2000);
        }).catch(function (ex) { alert(ex.message); });
      };
    }).catch(function () {});
  }

  // ---------------------------------------------------------------- boot
  api("GET", "/api/admin/me").then(function (r) {
    if (r.authed) showApp(); else showLogin();
  }).catch(showLogin);
})();
