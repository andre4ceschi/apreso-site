/* apreso.org: comportamenti della pagina. Senza JavaScript il sito resta completo e leggibile. */
(function () {
  "use strict";
  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var doc = document.documentElement;
  var desk = window.matchMedia("(min-width: 961px) and (hover: hover)");

  /* intestazione e barra di avanzamento */
  var head = document.querySelector(".site-head");
  var bar = document.querySelector(".progress");
  function onScroll() {
    var y = window.scrollY;
    if (head) head.classList.toggle("scrolled", y > 8);
    if (bar) {
      var max = doc.scrollHeight - window.innerHeight;
      bar.style.transform = "scaleX(" + (max > 0 ? Math.min(1, y / max) : 0) + ")";
    }
  }
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  /* menu con i pannelli di Ricerca e Public Engagement */
  var panels = [].slice.call(document.querySelectorAll(".has-panel"));
  function setOpen(li, open) {
    li.classList.toggle("open", open);
    li.querySelector(".nav-btn").setAttribute("aria-expanded", open ? "true" : "false");
    if (head) head.classList.toggle("panel-open", panels.some(function (p) { return p.classList.contains("open"); }));
  }
  function closeAll(except) { panels.forEach(function (li) { if (li !== except) setOpen(li, false); }); }
  panels.forEach(function (li) {
    var b = li.querySelector(".nav-btn"), timer;
    b.addEventListener("click", function () {
      var open = !li.classList.contains("open");
      closeAll(li);
      setOpen(li, open);
    });
    li.addEventListener("mouseenter", function () {
      if (!desk.matches) return;
      clearTimeout(timer);
      timer = setTimeout(function () { closeAll(li); setOpen(li, true); }, 80);
    });
    li.addEventListener("focusout", function (e) {
      if (desk.matches && !li.contains(e.relatedTarget)) setOpen(li, false);
    });
    li.addEventListener("mouseleave", function () {
      if (!desk.matches) return;
      clearTimeout(timer);
      timer = setTimeout(function () { setOpen(li, false); }, 200);
    });
  });
  document.addEventListener("click", function (e) { if (desk.matches && !e.target.closest(".has-panel")) closeAll(); });

  /* menu sugli schermi stretti */
  var btn = document.querySelector(".menu-button");
  if (btn) {
    btn.addEventListener("click", function () {
      var open = document.body.classList.toggle("menu-open");
      btn.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    var openLi = panels.filter(function (p) { return p.classList.contains("open"); })[0];
    if (openLi && desk.matches) { setOpen(openLi, false); openLi.querySelector(".nav-btn").focus(); return; }
    if (btn && document.body.classList.contains("menu-open")) {
      document.body.classList.remove("menu-open");
      btn.setAttribute("aria-expanded", "false");
      btn.focus();
    }
  });

  /* figure che si disegnano: le linee si tracciano, le parti piene compaiono */
  function prepare(svg) {
    if (!svg || svg.__ready || reduce) return;
    svg.__ready = true;
    svg.querySelectorAll(".d").forEach(function (el) {
      var len = 0;
      try { len = el.getTotalLength(); } catch (e) { len = 0; }
      if (!len) return;
      len = Math.ceil(len) + 2;
      el.style.strokeDasharray = len + " " + len;
      el.style.strokeDashoffset = len;
    });
    svg.classList.add("pre");
  }
  function draw(svg) {
    if (!svg || reduce) return;
    prepare(svg);
    svg.classList.remove("reset");
    requestAnimationFrame(function () { requestAnimationFrame(function () { svg.classList.add("on"); }); });
  }
  function undraw(svg) {
    if (!svg || reduce || !svg.__ready) return;
    svg.classList.add("reset");
    svg.classList.remove("on");
  }

  /* tavola nell'intestazione delle pagine di area */
  document.querySelectorAll(".ph-fig .fig").forEach(function (svg) {
    prepare(svg);
    setTimeout(function () { draw(svg); }, 150);
  });

  /* tavole che si disegnano quando entrano nello schermo */
  if ("IntersectionObserver" in window) {
    var ioView = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) { draw(en.target); ioView.unobserve(en.target); }
      });
    }, { threshold: 0.3 });
    document.querySelectorAll(".on-view .fig").forEach(function (svg) { prepare(svg); ioView.observe(svg); });
  }

  /* home: le aree scorrono, la tavola a sinistra cambia e si ridisegna */
  var stage = document.querySelectorAll(".stage-fig");
  var steps = document.querySelectorAll(".step");
  if (stage.length && "IntersectionObserver" in window) {
    stage.forEach(function (s) { prepare(s.querySelector(".fig")); });
    var current = -1;
    var activate = function (i) {
      if (i === current) return;
      current = i;
      stage.forEach(function (s) {
        var on = +s.dataset.i === i;
        s.classList.toggle("on", on);
        if (on) draw(s.querySelector(".fig")); else undraw(s.querySelector(".fig"));
      });
    };
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { if (en.isIntersecting) activate(+en.target.dataset.i); });
    }, { rootMargin: "-45% 0px -50% 0px" });
    steps.forEach(function (st) { io.observe(st); });
    activate(0);
    var io2 = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) { draw(en.target); io2.unobserve(en.target); }
      });
    }, { threshold: 0.35 });
    document.querySelectorAll(".fig-inline").forEach(function (svg) {
      if (getComputedStyle(svg).display !== "none") { prepare(svg); io2.observe(svg); }
    });
  } else {
    stage.forEach(function (s, i) { if (i === 0) s.classList.add("on"); });
  }

  /* home: mappa del Centro. Aree, temi e attività come rete; le linee tra aree sono coautori in comune. */
  function seeded(a) {
    return function () {
      a |= 0; a = a + 0x6D2B79F5 | 0;
      var t = Math.imul(a ^ a >>> 15, 1 | a);
      t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
      return ((t ^ t >>> 14) >>> 0) / 4294967296;
    };
  }
  function initMap(map) {
    var cv = map.querySelector("canvas"), dataEl = map.querySelector("script");
    if (!cv || !dataEl || !cv.getContext) return;
    var ctx = cv.getContext("2d");
    var data = JSON.parse(dataEl.textContent);
    var N = data.n, E = data.e, fixed = typeof data.f === "number" ? data.f : -1;
    var mini = map.classList.contains("ph-map");
    var rand = seeded(7);
    var W = 0, H = 0, S = 1, dpr = 1, ready = false, visible = true, running = true;
    var hover = -1, auto = -1, autoT = 0, autoOrder = [], autoPos = 0, mouseIn = false;
    var t0 = performance.now(), last = t0;
    /* posizione di ciascuna area nella figura: fattore umano, politiche, risorse umane, strumenti, public engagement */
    var AF = [[0.27, 0.27], [0.74, 0.24], [0.73, 0.70], [0.49, 0.48], [0.25, 0.71]];
    var adj = N.map(function () { return []; });
    E.forEach(function (e) { adj[e[0]].push(e[1]); adj[e[1]].push(e[0]); });
    N.forEach(function (n, i) {
      n.vx = 0; n.vy = 0; n.ph = rand() * 6.283; n.i = i;
      if (n.k !== "a") autoOrder.push(i);
    });
    autoOrder.sort(function () { return rand() - 0.5; });
    var groupRank = {};
    N.forEach(function (n) { groupRank[n.g] = (groupRank[n.g] || 0); n.rank = groupRank[n.g]++; });
    N.forEach(function (n) { n.born = n.g * 160 + (n.k === "a" ? 0 : 200 + n.rank * 55); });

    function anchor(g) { return [W * AF[g][0], H * AF[g][1]]; }
    function seed() {
      N.forEach(function (n) {
        var a = anchor(n.g);
        var ang = (n.rank / 8) * 6.283 + n.g;
        var r = n.k === "a" ? 0 : 70 * S;
        n.x = a[0] + Math.cos(ang) * r;
        n.y = a[1] + Math.sin(ang) * r;
      });
      for (var k = 0; k < 320; k++) step(0, true);
    }
    function step(t, warm) {
      var i, j, a, b, dx, dy, d2, d, f;
      var rest = [84 * S, 320 * S, 200 * S], kk = [0.07, 0.0011, 0.003];
      for (i = 0; i < N.length; i++) { N[i].fx = 0; N[i].fy = 0; }
      for (i = 0; i < N.length; i++) {
        a = N[i];
        for (j = i + 1; j < N.length; j++) {
          b = N[j];
          dx = a.x - b.x; dy = a.y - b.y;
          d2 = dx * dx + dy * dy;
          if (d2 > 90000 * S * S) continue;
          d2 = Math.max(d2, 36);
          f = (a.k === "a" || b.k === "a" ? 1800 : 900) * S * S / (d2 * Math.sqrt(d2));
          a.fx += dx * f; a.fy += dy * f; b.fx -= dx * f; b.fy -= dy * f;
        }
      }
      for (i = 0; i < E.length; i++) {
        a = N[E[i][0]]; b = N[E[i][1]];
        dx = b.x - a.x; dy = b.y - a.y;
        d = Math.sqrt(dx * dx + dy * dy) || 1;
        f = kk[E[i][2]] * (d - rest[E[i][2]]) / d;
        a.fx += dx * f; a.fy += dy * f; b.fx -= dx * f; b.fy -= dy * f;
      }
      for (i = 0; i < N.length; i++) {
        a = N[i];
        var an = anchor(a.g);
        var ka = a.k === "a" ? 0.035 : 0.007;
        a.fx += (an[0] - a.x) * ka; a.fy += (an[1] - a.y) * ka;
        if (!warm && !reduce) {
          a.fx += Math.sin(t * 0.00042 + a.ph) * 0.018 * S;
          a.fy += Math.cos(t * 0.00037 + a.ph * 1.3) * 0.018 * S;
        }
        var pad = mini ? 14 : 26, padB = mini ? 16 : 70;
        if (a.x < pad) a.fx += (pad - a.x) * 0.05;
        if (a.x > W - pad) a.fx -= (a.x - W + pad) * 0.05;
        if (a.y < pad) a.fy += (pad - a.y) * 0.05;
        if (a.y > H - padB) a.fy -= (a.y - H + padB) * 0.05;
        a.vx = (a.vx + a.fx) * 0.84; a.vy = (a.vy + a.fy) * 0.84;
        a.x += a.vx; a.y += a.vy;
      }
    }
    function resize() {
      var r = cv.getBoundingClientRect();
      if (!r.width || !r.height) return;
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      var oldW = W, oldH = H;
      W = r.width; H = r.height;
      S = Math.max(mini || W < 600 ? 0.4 : 0.62, Math.min(1.15, Math.min(W / 760, H / 640)));
      cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      if (!ready) { seed(); ready = true; kick(); }
      else if (oldW && oldH) { N.forEach(function (n) { n.x *= W / oldW; n.y *= H / oldH; }); }
      if (reduce) render(performance.now() + 99999);
    }
    function ease(x) { x = Math.max(0, Math.min(1, x)); return 1 - Math.pow(1 - x, 3); }
    function label(n, text, weight, size, color) {
      ctx.font = weight + " " + size + "px Montserrat, system-ui, sans-serif";
      var w = ctx.measureText(text).width;
      var compact = mini || W < 600, x, y, align;
      if (compact) { align = "center"; x = n.x; y = n.y - (n.k === "a" ? 12 : 10); }
      else if (n.g === 3 && n.k === "a") { align = "center"; x = n.x; y = n.y + 22; }
      else {
        y = n.y + 4;
        if (n.x > W * 0.5) { align = "left"; x = n.x + 12; if (x + w > W - 6) { align = "right"; x = n.x - 12; } }
        else { align = "right"; x = n.x - 12; if (x - w < 6) { align = "left"; x = n.x + 12; } }
      }
      if (align === "center") x = Math.max(6 + w / 2, Math.min(W - 6 - w / 2, x));
      else if (align === "left") x = Math.max(6, Math.min(x, W - 6 - w));
      else x = Math.min(W - 6, Math.max(x, 6 + w));
      if (y < size + 2) y = n.y + size + 10;
      ctx.textAlign = align;
      ctx.lineJoin = "round";
      ctx.lineWidth = 5; ctx.strokeStyle = "rgba(255,255,255,.92)";
      ctx.strokeText(text, x, y);
      ctx.fillStyle = color;
      ctx.fillText(text, x, y);
    }
    function render(now) {
      var t = now - t0;
      var focus = hover >= 0 ? hover : fixed >= 0 ? fixed : auto;
      var strong = hover >= 0 || fixed >= 0;
      var near = {};
      if (focus >= 0) { near[focus] = 1; adj[focus].forEach(function (j) { near[j] = 1; }); }
      ctx.clearRect(0, 0, W, H);
      var i, e, a, b, p, al;
      for (i = 0; i < E.length; i++) {
        e = E[i]; a = N[e[0]]; b = N[e[1]];
        p = ease((t - Math.max(a.born, b.born) - 250) / 900);
        if (p <= 0) continue;
        var on = focus >= 0 && (e[0] === focus || e[1] === focus);
        var dim = focus >= 0 && !on;
        ctx.beginPath();
        ctx.moveTo(a.x, a.y);
        if (e[2] === 0) ctx.lineTo(a.x + (b.x - a.x) * p, a.y + (b.y - a.y) * p);
        else {
          var mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2, ox = mx - W / 2, oy = my - H / 2;
          var ol = Math.sqrt(ox * ox + oy * oy) || 1, bend = 0.16 * Math.sqrt((b.x - a.x) * (b.x - a.x) + (b.y - a.y) * (b.y - a.y));
          var qx = mx + ox / ol * bend, qy = my + oy / ol * bend;
          var q0x = a.x + (qx - a.x) * p, q0y = a.y + (qy - a.y) * p;
          var q1x = qx + (b.x - qx) * p, q1y = qy + (b.y - qy) * p;
          ctx.quadraticCurveTo(q0x, q0y, q0x + (q1x - q0x) * p, q0y + (q1y - q0y) * p);
        }
        if (e[2] === 2) ctx.setLineDash([3, 4]); else ctx.setLineDash([]);
        if (on) { ctx.strokeStyle = "rgba(178,7,38,.85)"; ctx.lineWidth = 1.4; }
        else {
          al = e[2] === 0 ? 0.34 : e[2] === 1 ? 0.2 : 0.3;
          if (dim) al *= strong ? 0.4 : 0.75;
          ctx.strokeStyle = e[2] === 2 ? "rgba(178,7,38," + al + ")" : "rgba(64,64,64," + al + ")";
          ctx.lineWidth = 1;
        }
        ctx.stroke();
      }
      ctx.setLineDash([]);
      for (i = 0; i < N.length; i++) {
        a = N[i];
        p = ease((t - a.born) / 520);
        if (p <= 0) continue;
        var dimN = strong && focus >= 0 && !near[i];
        var r = (a.k === "a" ? 6.5 : 3.4) * (0.4 + 0.6 * p) * (i === focus ? 1.45 : 1);
        ctx.globalAlpha = dimN ? 0.35 : 1;
        ctx.beginPath(); ctx.arc(a.x, a.y, r, 0, 6.2832);
        if (a.k === "a") { ctx.fillStyle = "#B20726"; ctx.fill(); }
        else if (a.k === "p") { ctx.fillStyle = "#fff"; ctx.fill(); ctx.lineWidth = 1.4; ctx.strokeStyle = i === focus ? "#B20726" : "#404040"; ctx.stroke(); }
        else { ctx.fillStyle = i === focus ? "#B20726" : "#404040"; ctx.fill(); }
        ctx.globalAlpha = 1;
      }
      for (i = 0; i < N.length; i++) {
        a = N[i];
        if (a.k !== "a") continue;
        p = ease((t - a.born - 200) / 600);
        if (p <= 0) continue;
        ctx.globalAlpha = p * (strong && focus >= 0 && !near[i] ? 0.5 : 1);
        label(a, a.l, 600, mini || W < 520 ? 11 : 12.5, "#000");
        ctx.globalAlpha = 1;
      }
      if (focus >= 0 && N[focus].k !== "a") {
        var fa = strong ? ease((t - N[focus].born - 300) / 500) : Math.min(1, Math.min(autoT, 3400 - autoT) / 300);
        ctx.globalAlpha = Math.max(0, fa);
        label(N[focus], N[focus].l, mini ? 600 : 500, mini || W < 520 ? 11.5 : 12.5, "#B20726");
        ctx.globalAlpha = 1;
      }
    }
    var looping = false, started = false;
    function kick() {
      if (looping || !started || !ready || !running || !visible || reduce) return;
      looping = true; last = performance.now();
      requestAnimationFrame(frame);
    }
    function frame(now) {
      looping = false;
      var dt = Math.min(64, now - last); last = now;
      step(now - t0, false);
      if (fixed < 0 && !mouseIn && now - t0 > 2600) {
        autoT += dt;
        if (auto < 0 || autoT > 3400) { autoT = 0; auto = autoOrder[autoPos++ % autoOrder.length]; }
      }
      render(now);
      if (running && visible) { looping = true; requestAnimationFrame(frame); }
    }
    function pick(ev) {
      var r = cv.getBoundingClientRect();
      var x = ev.clientX - r.left, y = ev.clientY - r.top, best = -1, bd = 16 * 16;
      for (var i = 0; i < N.length; i++) {
        var dx = N[i].x - x, dy = N[i].y - y, d = dx * dx + dy * dy;
        if (d < bd) { bd = d; best = i; }
      }
      return best;
    }
    cv.addEventListener("pointermove", function (ev) {
      mouseIn = true; auto = -1;
      hover = pick(ev);
      cv.style.cursor = hover >= 0 ? "pointer" : "default";
      if (reduce) render(performance.now() + 99999);
    });
    cv.addEventListener("pointerleave", function () {
      mouseIn = false; hover = -1; autoT = 0;
      if (reduce) render(performance.now() + 99999);
    });
    cv.addEventListener("click", function (ev) {
      var i = pick(ev);
      if (i >= 0) window.location.href = N[i].h;
    });
    if ("ResizeObserver" in window) new ResizeObserver(resize).observe(cv); else window.addEventListener("resize", resize);
    resize();
    if (!reduce) {
      if ("IntersectionObserver" in window) {
        new IntersectionObserver(function (en) {
          visible = en[0].isIntersecting;
          kick();
        }).observe(cv);
      }
      document.addEventListener("visibilitychange", function () {
        running = !document.hidden;
        kick();
      });
      var start = function () {
        if (started) return;
        started = true;
        t0 = performance.now();
        kick();
      };
      if (document.fonts && document.fonts.ready) document.fonts.ready.then(start);
      setTimeout(start, 700);
    }
  }
  document.querySelectorAll(".netmap").forEach(initMap);
})();
