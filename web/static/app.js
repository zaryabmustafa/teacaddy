"use strict";
var $ = function (id) { return document.getElementById(id); };
var esc = function (s) {
  return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
    return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
  });
};

/* ── Run backup now: inline confirm strip ─────────────────────────────── */
(function () {
  var btn = $("runNow"), cf = $("confirm");
  if (!btn || !cf) return;
  btn.addEventListener("click", function () { cf.hidden = false; $("cfYes").focus(); });
  $("cfNo").addEventListener("click", function () { cf.hidden = true; btn.focus(); });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && !cf.hidden) { cf.hidden = true; btn.focus(); }
  });
})();

/* ── Tape rack: filter, sort, paginate, detail drawer ─────────────────── */
(function () {
  var data = $("repoData");
  if (!data) return;
  var payload = JSON.parse(data.textContent);
  var R = payload.rows, KEEP = payload.retention || 5;
  var ST = { err: ["err", "i-x", "Failed last run"], "new": ["new", "i-up", "New archive"], ok: ["ok", "i-ok", "Unchanged"] };
  var ORDER = { err: 0, "new": 1, ok: 2 };
  var view = "rack", f = "all", sort = null, dir = 1, page = 1, per = 15;

  var fmt = function (b) {
    return b >= 1e9 ? (b / 1e9).toFixed(2) + " GB" : b >= 1e6 ? (b / 1e6).toFixed(1) + " MB" : b >= 1e3 ? (b / 1e3).toFixed(0) + " KB" : b + " B";
  };
  var ramp = function (b) { return [10e6, 100e6, 500e6, 1e9].filter(function (t) { return b >= t; }).length + 1; };
  var full = function (r) { return r.owner + "/" + r.name; };
  var stat = function (s) {
    var x = ST[s];
    return '<span class="st ' + x[0] + '"><svg class="i" aria-hidden="true"><use href="#' + x[1] + '"/></svg>' + x[2] + "</span>";
  };
  var KEYS = { name: full, date: function (r) { return r.latest_sort; }, size: function (r) { return r.size; } };

  function rows() {
    var q = $("q").value.toLowerCase();
    var list = R.filter(function (r) {
      var ok = f === "all" || (f === "err" ? r.status === "err" : r.status !== "ok");
      return ok && full(r).toLowerCase().indexOf(q) !== -1;
    });
    return list.sort(sort ? function (a, b) {
      var x = KEYS[sort](a), y = KEYS[sort](b);
      return (x > y ? 1 : x < y ? -1 : 0) * dir;
    } : function (a, b) { return ORDER[a.status] - ORDER[b.status] || (a.vol > b.vol ? 1 : -1); });
  }

  var HEAD = '<div class="rack-head" aria-hidden="true"><span>Slot</span><span>Repository</span><span>Retained archives, newest first</span><span>Size</span></div>';
  function slot(r) {
    var blocks = "";
    for (var k = 0; k < KEEP; k++) {
      var a = r.archives[k];
      blocks += a ? "<i>" + esc(a.label) + "</i>" : '<i class="o">—</i>';
    }
    return '<button type="button" class="slot ' + r.status + '" data-vol="' + r.vol + '" aria-label="Cartridge ' + r.vol + ", " + esc(full(r)) + ", " + ST[r.status][2] +
      (r.latest ? ", latest archive " + esc(r.latest) : ", no archives") + ", " + fmt(r.size) + ", " + r.archives.length + " of " + KEEP + ' archives kept">' +
      '<span class="no" aria-hidden="true">' + r.vol + "</span>" +
      '<span class="who" aria-hidden="true"><span class="nm"><span>' + esc(r.owner) + "/</span>" + esc(r.name) + "</span>" + stat(r.status) + "</span>" +
      '<span class="label" aria-hidden="true">' + blocks + "</span>" +
      '<span class="size" aria-hidden="true">' + (r.size ? fmt(r.size) : "—") + '<span class="ramp" title="Size step ' + ramp(r.size) + ' of 5"><i style="width:' + (r.size ? ramp(r.size) * 20 : 0) + '%"></i></span></span></button>';
  }
  function th(key, label, cls) {
    var on = sort === key;
    return '<th class="' + (cls || "") + '"' + (on ? ' aria-sort="' + (dir > 0 ? "ascending" : "descending") + '"' : "") + '><button type="button" data-sort="' + key + '">' + label + '<svg class="i" aria-hidden="true"><use href="#i-sort"/></svg></button></th>';
  }
  function pager(total) {
    var pages = Math.max(1, Math.ceil(total / per));
    if (page > pages) page = pages;
    var a = (page - 1) * per + 1, b = Math.min(page * per, total), nums = [], i;
    for (i = 1; i <= pages; i++) {
      if (i === 1 || i === pages || Math.abs(i - page) <= 1) nums.push(i);
      else if (nums[nums.length - 1] !== "…") nums.push("…");
    }
    var p = $("pager");
    p.hidden = !total;
    var opts = [15, 30, 0].map(function (n) {
      return '<option value="' + n + '"' + ((n || R.length) === per ? " selected" : "") + ">" + (n || "All") + "</option>";
    }).join("");
    p.innerHTML = '<span class="count" aria-live="polite">Showing <b>' + a + "–" + b + "</b> of <b>" + total + '</b> repos</span><label>Rows per page <select id="per">' + opts + '</select></label><span class="sp"></span>' +
      '<div class="pages"><button type="button" class="nav" data-page="' + (page - 1) + '"' + (page === 1 ? " disabled" : "") + ' aria-label="Previous page">Prev</button>' +
      nums.map(function (n) {
        return n === "…" ? '<span aria-hidden="true">…</span>' : '<button type="button" data-page="' + n + '"' + (n === page ? ' aria-current="page"' : "") + ' aria-label="Page ' + n + '">' + n + "</button>";
      }).join("") +
      '<button type="button" class="nav" data-page="' + (page + 1) + '"' + (page === pages ? " disabled" : "") + ' aria-label="Next page">Next</button></div>';
    $("per").onchange = function (e) { per = +e.target.value || R.length; page = 1; render(); };
  }
  function render() {
    var all = rows(), wall = $("wall"), tw = $("tablewrap");
    wall.hidden = view !== "rack"; tw.hidden = view !== "table";
    pager(all.length);
    if (!all.length) {
      wall.hidden = false; tw.hidden = true;
      wall.innerHTML = '<div class="empty">No repos match this filter. <button type="button" class="btn" data-reset>Clear filter</button></div>';
      return;
    }
    var list = all.slice((page - 1) * per, page * per);
    if (view === "rack") wall.innerHTML = HEAD + list.map(slot).join("");
    else tw.innerHTML = '<table><caption class="skip">Repositories, page ' + page + "</caption><thead><tr><th>Slot</th>" + th("name", "Repository") + "<th>Status</th>" + th("date", "Latest archive") + th("size", "Size", "r") + "<th>Kept</th></tr></thead><tbody>" +
      list.map(function (r) {
        return '<tr class="' + (r.status === "err" ? "err" : "") + '"><td><span class="no">' + r.vol + '</span></td><td><a href="#" data-vol="' + r.vol + '">' + esc(full(r)) + "</a></td><td>" + stat(r.status) + '</td><td class="mono">' + esc(r.latest || "—") + '</td><td class="r mono">' + (r.size ? fmt(r.size) : "—") + '</td><td class="mono">' + r.archives.length + " / " + KEEP + "</td></tr>";
      }).join("") + "</tbody></table>";
  }
  function reset() {
    $("q").value = ""; f = "all"; page = 1;
    document.querySelectorAll("[data-f]").forEach(function (b) { b.setAttribute("aria-pressed", b.dataset.f === "all"); });
    render();
  }

  $("q").addEventListener("input", function () { page = 1; render(); });
  document.querySelectorAll("[data-view]").forEach(function (b) {
    b.addEventListener("click", function () {
      view = b.dataset.view;
      document.querySelectorAll("[data-view]").forEach(function (x) { x.setAttribute("aria-pressed", x === b); });
      render();
    });
  });
  document.querySelectorAll("[data-f]").forEach(function (b) {
    b.addEventListener("click", function () {
      f = b.dataset.f; page = 1;
      document.querySelectorAll("[data-f]").forEach(function (x) { x.setAttribute("aria-pressed", x === b); });
      render();
    });
  });

  var dr = $("drawer"), opener = null;
  function openDrawer(t) {
    var r = R.filter(function (x) { return x.vol === t.dataset.vol; })[0];
    if (!r) return;
    opener = t;
    $("dNo").textContent = r.vol;
    $("dName").textContent = full(r);
    $("dStatus").innerHTML = stat(r.status) + (r.error ? '<p class="hint" style="margin-top:6px">' + esc(r.error) + ". The archives below are untouched.</p>" : "");
    $("dArch").innerHTML = r.archives.length ? r.archives.map(function (a, i) {
      return '<div class="' + (i ? "" : "lat") + '"><span>' + esc(a.when) + "</span><span>" + fmt(a.size) + "</span><span>" + (i ? "" : "latest") + "</span></div>";
    }).join("") : '<div><span>No archives on disk</span></div>';
    $("dKv").innerHTML = "<dt>Path</dt><dd>/backups/repositories/" + esc(full(r)) + "/</dd>" + (r.branch ? "<dt>Default branch</dt><dd>" + esc(r.branch) + "</dd>" : "") + "<dt>Kept</dt><dd>" + r.archives.length + " of " + KEEP + "</dd>";
    dr.inert = false; dr.classList.add("on"); $("closeDrawer").focus();
  }
  function closeDrawer() {
    if (!dr.classList.contains("on")) return;
    dr.classList.remove("on"); dr.inert = true;
    if (opener && document.body.contains(opener)) opener.focus();
  }
  $("closeDrawer").addEventListener("click", closeDrawer);
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") closeDrawer(); });
  document.addEventListener("click", function (e) {
    var t = e.target.closest("[data-vol]");
    if (t) { e.preventDefault(); openDrawer(t); return; }
    var pg = e.target.closest("[data-page]");
    if (pg && !pg.disabled) {
      page = +pg.dataset.page; render();
      (document.querySelector('[data-page="' + page + '"][aria-current]') || $("pager")).focus();
      $("wall").scrollIntoView({ block: "nearest" });
      return;
    }
    var so = e.target.closest("[data-sort]");
    if (so) {
      var k = so.dataset.sort; dir = sort === k ? -dir : 1; sort = k; page = 1; render();
      document.querySelector('[data-sort="' + k + '"]').focus();
      return;
    }
    if (e.target.closest("[data-reset]")) reset();
  });
  render();
})();

/* ── Run log: level colours, filter, and live tail ──────────────────────── */
(function () {
  var body = $("logBody");
  if (!body) return;
  var box = $("logSearch");
  var placeholder = body.dataset.placeholder === "true";
  var full = placeholder ? "" : body.textContent;
  var TS = /^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})(.*)$/;

  // Paint lines as text nodes only: log content is untrusted and never markup.
  function paint(text) {
    body.textContent = "";
    var lines = text.split(/\r?\n/);
    lines.forEach(function (line, i) {
      var row = document.createElement("span");
      if (/\bERROR\b/.test(line)) row.className = "e";
      else if (/\bWARN(ING)?\b/.test(line)) row.className = "w";
      var m = line.match(TS);
      if (m) {
        var t = document.createElement("span");
        t.className = "t"; t.textContent = m[1];
        row.append(t, m[2]);
      } else row.textContent = line;
      body.append(row, i < lines.length - 1 ? "\n" : "");
    });
  }
  function show() {
    var q = box ? box.value.trim().toLowerCase() : "";
    if (!full) { body.textContent = placeholder ? "No log captured for this run." : ""; return; }
    paint(!q ? full : full.split("\n").filter(function (l) {
      return l.toLowerCase().indexOf(q) !== -1;
    }).join("\n") || "No lines match.");
  }
  if (box) box.addEventListener("input", show);
  show();

  if (body.dataset.running !== "true") return;
  var run = body.dataset.run;
  // A job's FIRST run has no earlier record, so the page rendered with no run
  // selected and there is nothing to tail yet. Reload until the record appears.
  if (!run) { setTimeout(function () { location.reload(); }, 2000); return; }

  // Offset counts bytes of real log only: placeholder text is not log output.
  var offset = new TextEncoder().encode(full).length;
  var url = "/api/runs/" + encodeURIComponent(run) + "/log";
  setInterval(function () {
    fetch(url + "?offset=" + offset)
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        if (!d) return;
        if (d.text) {
          full += d.text; offset = d.offset; placeholder = false;
          show(); body.scrollTop = body.scrollHeight;
        }
        if (!d.running) location.reload();
      })
      .catch(function () { /* transient failure; next tick retries */ });
  }, 2000);
})();
