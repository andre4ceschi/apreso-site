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
      el.style.setProperty("--len", len + "px");
    });
    svg.classList.add("pre");
  }
  function draw(svg) {
    if (!svg || reduce) return;
    prepare(svg);
    svg.classList.remove("reset");
    requestAnimationFrame(function () { requestAnimationFrame(function () { svg.classList.add("on"); }); });
    clearTimeout(svg.__live);
    svg.__live = setTimeout(function () { if (svg.classList.contains("on")) svg.classList.add("live"); }, 2900);
  }
  function undraw(svg) {
    if (!svg || reduce || !svg.__ready) return;
    clearTimeout(svg.__live);
    svg.classList.add("reset");
    svg.classList.remove("on", "live");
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

  function seeded(a) {
    return function () {
      a |= 0; a = a + 0x6D2B79F5 | 0;
      var t = Math.imul(a ^ a >>> 15, 1 | a);
      t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
      return ((t ^ t >>> 14) >>> 0) / 4294967296;
    };
  }
  /* mappa del Centro: ogni area è un anello come nel marchio APRESO, con i suoi temi come cerchi sull'anello;
     le linee curve uniscono temi di aree diverse che hanno coautori in comune */
  function initMap(map) {
    var cv = map.querySelector("canvas"), dataEl = map.querySelector("script");
    if (!cv || !dataEl || !cv.getContext) return;
    var ctx = cv.getContext("2d");
    var data = JSON.parse(dataEl.textContent);
    var N = data.n, E = data.e, fixed = typeof data.f === "number" ? data.f : -1;
    var mini = map.classList.contains("ph-map");
    var rand = seeded(11);
    var RED = "#B20726", INK = "#404040";
    /* centro di ciascun anello: fattore umano, politiche, risorse umane, strumenti, public engagement */
    var AF = [[0.22, 0.28], [0.78, 0.27], [0.77, 0.73], [0.5, 0.5], [0.23, 0.74]];
    var AFW = [[0.1, 0.42], [0.3, 0.58], [0.7, 0.58], [0.5, 0.42], [0.9, 0.42]];
    var BASE = [94, 94, 94, 68, 88];
    var DIR = [1, -1, 1, -1, -1];
    var W = 0, H = 0, S = 1, dpr = 1, ready = false, visible = true, running = true, looping = false, started = false;
    var hover = -1, auto = -1, autoT = 0, autoPos = 0, mouseIn = false;
    var t0 = performance.now(), last = t0;
    var groups = [], adj = N.map(function () { return []; });
    E.forEach(function (e) { adj[e[0]].push(e[1]); adj[e[1]].push(e[0]); });
    N.forEach(function (n, i) {
      n.i = i;
      if (!groups[n.g]) groups[n.g] = { hub: -1, kids: [] };
      if (n.k === "a") groups[n.g].hub = i; else groups[n.g].kids.push(i);
    });
    var hubAngle = -2.45;
    groups.forEach(function (gr, g) {
      var m = gr.kids.length, span = 5.15, step = m ? span / m : 0;
      gr.base = hubAngle + g * 0.37;
      gr.kids.forEach(function (i, k) {
        N[i].off = 0.62 + step * (k + 0.5) + (rand() - 0.5) * step * 0.3;
      });
      N[gr.hub].off = 0;
      gr.end = m ? N[gr.kids[m - 1]].off : 0.6;
    });
    var autoOrder = N.filter(function (n) { return n.k === "t" && adj[n.i].length > 1; }).map(function (n) { return n.i; });
    autoOrder.sort(function () { return rand() - 0.5; });

    function radiusOf(n) {
      var s = mini ? 0.7 : 1;
      if (n.k === "a") return 9.5 * s;
      if (n.k === "p") return 4.6 * s;
      var w = n.w || 1;
      return Math.min(n.k === "s" ? 15 : 12.5, 3 + (n.k === "s" ? 1.25 : 1.9) * Math.sqrt(w)) * s;
    }
    N.forEach(function (n) { n.r = radiusOf(n); });

    function layout(t) {
      var rot = reduce ? 0 : t * 0.000031;
      groups.forEach(function (gr, g) {
        var wide = W / H > 1.6;
        var af = wide ? AFW : AF;
        gr.cx = W * af[g][0]; gr.cy = H * af[g][1];
        gr.R = wide ? Math.min(H * 0.3, W * 0.082) * (g === 3 ? 0.82 : 1) : BASE[g] * S;
        gr.a0 = gr.base + DIR[g] * rot;
        [gr.hub].concat(gr.kids).forEach(function (i) {
          var n = N[i], a = gr.a0 + n.off;
          n.a = a; n.x = gr.cx + Math.cos(a) * gr.R; n.y = gr.cy + Math.sin(a) * gr.R;
        });
      });
    }
    function resize() {
      var r = cv.getBoundingClientRect();
      if (!r.width || !r.height) return;
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      W = r.width; H = r.height;
      S = Math.max(mini ? 0.36 : 0.45, Math.min(1.2, Math.min(W / 760, H / 620)));
      cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      if (!ready) { ready = true; kick(); }
      if (reduce) render(performance.now() + 99999);
    }
    function ease(x) { x = Math.max(0, Math.min(1, x)); return 1 - Math.pow(1 - x, 3); }
    function font(weight, size) { ctx.font = weight + " " + size + "px Montserrat, system-ui, sans-serif"; }
    function halo(text, x, y, color) {
      ctx.lineJoin = "round"; ctx.lineWidth = 5; ctx.strokeStyle = "rgba(255,255,255,.94)";
      ctx.strokeText(text, x, y); ctx.fillStyle = color; ctx.fillText(text, x, y);
    }
    function wrap(text, max) {
      var words = text.split(" "), lines = [], cur = "";
      words.forEach(function (w) {
        var t = cur ? cur + " " + w : w;
        if (ctx.measureText(t).width > max && cur) { lines.push(cur); cur = w; } else cur = t;
      });
      if (cur) lines.push(cur);
      return lines;
    }
    function areaLabel(gr, n, alpha) {
      var size = mini ? 9.5 : (W < 520 ? 10.5 : 12.5);
      font(600, size);
      var lines = wrap(n.l, gr.R * 1.45);
      var lh = size * 1.25, y = gr.cy - (lines.length - 1) * lh / 2 + size * 0.35;
      ctx.textAlign = "center"; ctx.globalAlpha = alpha;
      lines.forEach(function (ln, k) { halo(ln, gr.cx, y + k * lh, "#000"); });
      ctx.globalAlpha = 1;
    }
    function nodeLabel(n, alpha) {
      var gr = groups[n.g], size = mini || W < 520 ? 11 : 12.5;
      font(mini ? 600 : 500, size);
      var w = ctx.measureText(n.l).width;
      var c = Math.cos(n.a), s = Math.sin(n.a), d = n.r + 9;
      var x = n.x + c * d, y = n.y + s * d + size * 0.35, align = "center";
      if (c > 0.35) align = "left"; else if (c < -0.35) align = "right";
      if (align === "center") y += s > 0 ? size * 0.6 : -size * 0.4;
      if (align === "left") x = Math.max(6, Math.min(x, W - 6 - w));
      else if (align === "right") x = Math.min(W - 6, Math.max(x, 6 + w));
      else x = Math.max(6 + w / 2, Math.min(W - 6 - w / 2, x));
      y = Math.max(size + 2, Math.min(H - 4, y));
      ctx.textAlign = align; ctx.globalAlpha = alpha;
      halo(n.l, x, y, RED);
      ctx.globalAlpha = 1;
    }
    function render(now) {
      var t = now - t0;
      layout(t);
      var focus = hover >= 0 ? hover : fixed >= 0 ? fixed : auto;
      var strong = hover >= 0 || fixed >= 0;
      var near = {};
      if (focus >= 0) { near[focus] = 1; adj[focus].forEach(function (j) { near[j] = 1; }); near[groups[N[focus].g].hub] = 1; }
      ctx.clearRect(0, 0, W, H);
      var i, e, a, b, p, al;
      /* linee tra temi di aree diverse */
      for (i = 0; i < E.length; i++) {
        e = E[i];
        if (e[2] === 0) continue;
        a = N[e[0]]; b = N[e[1]];
        p = ease((t - 1500 - (a.g + b.g) * 90) / 1100);
        if (p <= 0) continue;
        var on = focus >= 0 && (e[0] === focus || e[1] === focus);
        var mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2, ox = mx - W / 2, oy = my - H / 2;
        var ol = Math.sqrt(ox * ox + oy * oy) || 1, len = Math.sqrt((b.x - a.x) * (b.x - a.x) + (b.y - a.y) * (b.y - a.y));
        var bend = (e[2] === 2 ? 0.05 : 0.08) * len;
        var qx = mx + ox / ol * bend, qy = my + oy / ol * bend;
        var q0x = a.x + (qx - a.x) * p, q0y = a.y + (qy - a.y) * p;
        var q1x = qx + (b.x - qx) * p, q1y = qy + (b.y - qy) * p;
        ctx.beginPath(); ctx.moveTo(a.x, a.y);
        ctx.quadraticCurveTo(q0x, q0y, q0x + (q1x - q0x) * p, q0y + (q1y - q0y) * p);
        ctx.setLineDash(e[2] === 2 ? [3, 4] : []);
        if (on) { ctx.strokeStyle = "rgba(178,7,38,.9)"; ctx.lineWidth = 1.5; }
        else {
          al = e[2] === 2 ? 0.28 : 0.2;
          if (focus >= 0) al *= strong ? 0.35 : 0.7;
          ctx.strokeStyle = e[2] === 2 ? "rgba(178,7,38," + al + ")" : "rgba(64,64,64," + al + ")";
          ctx.lineWidth = 1;
        }
        ctx.stroke();
      }
      ctx.setLineDash([]);
      /* anelli */
      groups.forEach(function (gr, g) {
        p = ease((t - g * 170) / 1000);
        if (p <= 0) return;
        var dimG = strong && focus >= 0 && N[focus].g !== g;
        ctx.globalAlpha = dimG ? 0.4 : 1;
        ctx.beginPath();
        var from = gr.a0, to = gr.a0 + gr.end * p;
        if (DIR[g] < 0) { ctx.arc(gr.cx, gr.cy, gr.R, from, to, false); } else { ctx.arc(gr.cx, gr.cy, gr.R, from, to, false); }
        ctx.strokeStyle = RED; ctx.lineWidth = (mini ? 1.5 : 2.2) * Math.max(0.8, S); ctx.stroke();
        ctx.globalAlpha = 1;
      });
      /* cerchi */
      for (i = 0; i < N.length; i++) {
        a = N[i];
        var gr2 = groups[a.g];
        p = ease((t - a.g * 170 - (a.off / Math.max(gr2.end, 0.1)) * 900 - 120) / 420);
        if (a.k === "a") p = ease((t - a.g * 170) / 420);
        if (p <= 0) continue;
        var dimN = strong && focus >= 0 && !near[i] && a.g !== N[focus].g;
        var r = a.r * (0.3 + 0.7 * p) * (i === focus ? 1.35 : 1);
        ctx.globalAlpha = dimN ? 0.4 : 1;
        ctx.beginPath(); ctx.arc(a.x, a.y, r + 2, 0, 6.2832); ctx.fillStyle = "#fff"; ctx.fill();
        ctx.beginPath(); ctx.arc(a.x, a.y, r, 0, 6.2832);
        if (a.k === "p") { ctx.fillStyle = "#fff"; ctx.fill(); ctx.lineWidth = 1.6; ctx.strokeStyle = RED; ctx.stroke(); }
        else { ctx.fillStyle = i === focus ? "#000" : RED; ctx.fill(); }
        ctx.globalAlpha = 1;
      }
      /* nomi delle aree dentro gli anelli */
      groups.forEach(function (gr, g) {
        p = ease((t - g * 170 - 500) / 600);
        if (p <= 0) return;
        var dimG = strong && focus >= 0 && N[focus].g !== g;
        areaLabel(gr, N[gr.hub], p * (dimG ? 0.45 : 1));
      });
      if (focus >= 0 && N[focus].k !== "a") {
        var fa = strong ? ease((t - 1200) / 500) : Math.min(1, Math.min(autoT, 3600 - autoT) / 300);
        nodeLabel(N[focus], Math.max(0, fa));
      }
    }
    function kick() {
      if (looping || !started || !ready || !running || !visible || reduce) return;
      looping = true; last = performance.now();
      requestAnimationFrame(frame);
    }
    function frame(now) {
      looping = false;
      var dt = Math.min(64, now - last); last = now;
      if (fixed < 0 && !mouseIn && now - t0 > 3200 && autoOrder.length) {
        autoT += dt;
        if (auto < 0 || autoT > 3600) { autoT = 0; auto = autoOrder[autoPos++ % autoOrder.length]; }
      }
      render(now);
      if (running && visible) { looping = true; requestAnimationFrame(frame); }
    }
    function pick(ev) {
      var r = cv.getBoundingClientRect();
      var x = ev.clientX - r.left, y = ev.clientY - r.top, best = -1, bd = 1e9;
      for (var i = 0; i < N.length; i++) {
        var dx = N[i].x - x, dy = N[i].y - y, d = Math.sqrt(dx * dx + dy * dy), lim = Math.max(11, N[i].r + 5);
        if (d < lim && d < bd) { bd = d; best = i; }
      }
      if (best < 0) {
        groups.forEach(function (gr) {
          var dx = gr.cx - x, dy = gr.cy - y;
          if (Math.sqrt(dx * dx + dy * dy) < gr.R * 0.62) best = gr.hub;
        });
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
        new IntersectionObserver(function (en) { visible = en[0].isIntersecting; kick(); }).observe(cv);
      }
      document.addEventListener("visibilitychange", function () { running = !document.hidden; kick(); });
      var start = function () {
        if (started) return;
        started = true; t0 = performance.now(); kick();
      };
      if (document.fonts && document.fonts.ready) document.fonts.ready.then(start);
      setTimeout(start, 700);
    }
  }
  document.querySelectorAll(".netmap").forEach(initMap);
  /* home: rete di persone e lente di misura */
  var cv = document.getElementById("net");
  if (cv && cv.getContext) {
    var ctx = cv.getContext("2d");
    var W = 0, H = 0, dpr = 1, nodes = [], lens = { x: 0, y: 0 }, mouse = null, t0 = performance.now(), running = true, visible = true;
    function rnd(a, b) { return a + Math.random() * (b - a); }
    function resize() {
      var r = cv.getBoundingClientRect();
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      W = r.width; H = r.height;
      cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      var n = Math.max(34, Math.min(120, Math.round(W * H / 9500)));
      nodes = [];
      for (var i = 0; i < n; i++) {
        nodes.push({ x: rnd(10, W - 10), y: rnd(10, H - 10), vx: rnd(-.38, .38), vy: rnd(-.38, .38), r: rnd(2.1, 3.6), red: Math.random() < .12 });
      }
      if (!lens.x) { lens.x = W * .55; lens.y = H * .5; }
      if (reduce) frame(performance.now());
    }
    function frame(now) {
      var t = now - t0;
      var R = Math.max(110, Math.min(190, Math.min(W, H) * .24));
      var D = Math.max(90, Math.min(140, Math.min(W, H) * .2));
      var tx, ty;
      if (mouse) { tx = mouse.x; ty = mouse.y; }
      else { tx = W * (.52 + .3 * Math.sin(t * .00047)); ty = H * (.5 + .28 * Math.sin(t * .00063 + 1.2)); }
      if (reduce) { tx = W * .55; ty = H * .5; lens.x = tx; lens.y = ty; }
      lens.x += (tx - lens.x) * .07; lens.y += (ty - lens.y) * .07;
      ctx.clearRect(0, 0, W, H);
      var i, j, a, b, dx, dy, d, inA, inB, count = 0;
      for (i = 0; i < nodes.length; i++) {
        a = nodes[i];
        if (!reduce) {
          a.x += a.vx; a.y += a.vy;
          if (a.x < 4 || a.x > W - 4) a.vx *= -1;
          if (a.y < 4 || a.y > H - 4) a.vy *= -1;
        }
        a.l = Math.hypot(a.x - lens.x, a.y - lens.y) < R;
      }
      for (i = 0; i < nodes.length; i++) {
        a = nodes[i];
        for (j = i + 1; j < nodes.length; j++) {
          b = nodes[j];
          dx = a.x - b.x; dy = a.y - b.y;
          if (Math.abs(dx) > D || Math.abs(dy) > D) continue;
          d = Math.sqrt(dx * dx + dy * dy);
          if (d > D) continue;
          var k = 1 - d / D;
          ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y);
          if (a.l && b.l) {
            ctx.strokeStyle = "rgba(178,7,38," + (.25 + k * .7).toFixed(3) + ")"; ctx.lineWidth = 1.3; count++;
          } else {
            ctx.strokeStyle = "rgba(147,147,147," + (k * .38).toFixed(3) + ")"; ctx.lineWidth = 1;
          }
          ctx.stroke();
        }
      }
      for (i = 0; i < nodes.length; i++) {
        a = nodes[i];
        ctx.beginPath();
        ctx.arc(a.x, a.y, a.l ? a.r * 1.35 : a.r, 0, 6.2832);
        ctx.fillStyle = a.red ? "#B20726" : (a.l ? "#404040" : "rgba(147,147,147,.75)");
        ctx.fill();
      }
      /* lente */
      ctx.beginPath(); ctx.arc(lens.x, lens.y, R, 0, 6.2832);
      ctx.strokeStyle = "rgba(178,7,38,.55)"; ctx.lineWidth = 1; ctx.stroke();
      ctx.beginPath();
      for (var q = 0; q < 4; q++) {
        var ang = q * Math.PI / 2;
        ctx.moveTo(lens.x + Math.cos(ang) * (R + 4), lens.y + Math.sin(ang) * (R + 4));
        ctx.lineTo(lens.x + Math.cos(ang) * (R + 14), lens.y + Math.sin(ang) * (R + 14));
      }
      ctx.strokeStyle = "#B20726"; ctx.lineWidth = 1.5; ctx.stroke();
      ctx.font = "500 12px Montserrat, sans-serif";
      ctx.fillStyle = "#B20726";
      var en = document.documentElement.lang === "en";
      var label = count + (en ? (count === 1 ? " link observed" : " links observed") : (count === 1 ? " legame osservato" : " legami osservati"));
      var lx = Math.min(W - ctx.measureText(label).width - 8, lens.x + R * .72 + 10);
      var ly = Math.max(16, lens.y - R * .72 - 8);
      ctx.fillText(label, lx, ly);
      if (running && visible && !reduce) requestAnimationFrame(frame);
    }
    var hero = cv.parentNode;
    hero.addEventListener("pointermove", function (e) {
      var r = cv.getBoundingClientRect();
      mouse = { x: e.clientX - r.left, y: e.clientY - r.top };
    });
    hero.addEventListener("pointerleave", function () { mouse = null; });
    if ("ResizeObserver" in window) new ResizeObserver(resize).observe(cv); else window.addEventListener("resize", resize);
    resize();
    if (!reduce) {
      if ("IntersectionObserver" in window) {
        new IntersectionObserver(function (en) {
          var was = visible; visible = en[0].isIntersecting;
          if (visible && !was) requestAnimationFrame(frame);
        }).observe(cv);
      }
      document.addEventListener("visibilitychange", function () {
        running = !document.hidden;
        if (running && visible) requestAnimationFrame(frame);
      });
      requestAnimationFrame(frame);
    }
  }
})();
