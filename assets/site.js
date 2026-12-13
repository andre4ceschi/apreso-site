/* apreso.org: comportamenti della pagina. Senza JavaScript il sito resta completo e leggibile. */
(function () {
  "use strict";
  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var doc = document.documentElement;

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

  /* menu sugli schermi stretti */
  var btn = document.querySelector(".menu-button");
  if (btn) {
    btn.addEventListener("click", function () {
      var open = document.body.classList.toggle("menu-open");
      btn.setAttribute("aria-expanded", open ? "true" : "false");
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && document.body.classList.contains("menu-open")) {
        document.body.classList.remove("menu-open");
        btn.setAttribute("aria-expanded", "false");
        btn.focus();
      }
    });
  }

  /* figure che si disegnano: le linee si tracciano, le parti piene compaiono */
  function prepare(svg) {
    if (svg.__ready || reduce) return;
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
    if (reduce) return;
    prepare(svg);
    svg.classList.remove("reset");
    requestAnimationFrame(function () { requestAnimationFrame(function () { svg.classList.add("on"); }); });
  }
  function undraw(svg) {
    if (reduce || !svg.__ready) return;
    svg.classList.add("reset");
    svg.classList.remove("on");
  }

  /* intestazioni delle pagine interne */
  document.querySelectorAll(".head-fig .fig").forEach(function (svg) {
    prepare(svg);
    setTimeout(function () { draw(svg); }, 120);
  });

  /* home: figure dell'apertura (varianti tavola e indice) */
  document.querySelectorAll(".hero-plate .fig, .plates .fig").forEach(function (svg, i) {
    prepare(svg);
    setTimeout(function () { draw(svg); }, 200 + i * 260);
  });

  /* home: sequenza delle tavole delle aree */
  var show = document.querySelector(".hero-show");
  if (show) {
    var sfigs = show.querySelectorAll(".show-fig");
    var sbtn = show.querySelectorAll(".show-nav button");
    var si = 0;
    sfigs.forEach(function (f) { prepare(f.querySelector(".fig")); });
    function go(i) {
      sfigs[si].classList.remove("on");
      undraw(sfigs[si].querySelector(".fig"));
      sbtn[si].removeAttribute("aria-current");
      sbtn[si].classList.remove("run");
      si = (i + sfigs.length) % sfigs.length;
      sfigs[si].classList.add("on");
      draw(sfigs[si].querySelector(".fig"));
      sbtn[si].setAttribute("aria-current", "true");
      void sbtn[si].offsetWidth;
      if (!reduce) sbtn[si].classList.add("run");
    }
    sbtn.forEach(function (b, i) {
      b.addEventListener("click", function () { go(i); });
      b.addEventListener("animationend", function () { if (i === si) go(si + 1); });
    });
    show.addEventListener("mouseenter", function () { show.classList.add("paused"); });
    show.addEventListener("mouseleave", function () { show.classList.remove("paused"); });
    show.addEventListener("focusin", function () { show.classList.add("paused"); });
    show.addEventListener("focusout", function () { show.classList.remove("paused"); });
    setTimeout(function () { draw(sfigs[0].querySelector(".fig")); if (!reduce) sbtn[0].classList.add("run"); }, 150);
  }

  /* home: le aree scorrono, la figura a sinistra cambia e si ridisegna */
  var stage = document.querySelectorAll(".stage-fig");
  var steps = document.querySelectorAll(".step");
  if (stage.length && "IntersectionObserver" in window) {
    stage.forEach(function (s) { prepare(s.querySelector(".fig")); });
    var current = -1;
    function activate(i) {
      if (i === current) return;
      current = i;
      stage.forEach(function (s) {
        var on = +s.dataset.i === i;
        s.classList.toggle("on", on);
        var svg = s.querySelector(".fig");
        if (on) draw(svg); else undraw(svg);
      });
    }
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

  /* home: le domande delle organizzazioni */
  var qs = document.querySelectorAll(".q-list li");
  if (qs.length > 1 && !reduce) {
    var qi = 0, paused = false;
    var list = qs[0].parentNode;
    list.addEventListener("mouseenter", function () { paused = true; });
    list.addEventListener("mouseleave", function () { paused = false; });
    setInterval(function () {
      if (paused || document.hidden) return;
      qs[qi].classList.remove("on");
      qi = (qi + 1) % qs.length;
      qs[qi].classList.add("on");
    }, 4200);
  }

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
        nodes.push({ x: rnd(10, W - 10), y: rnd(10, H - 10), vx: rnd(-.16, .16), vy: rnd(-.16, .16), r: rnd(2.1, 3.6), red: Math.random() < .12 });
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
      else { tx = W * (.52 + .3 * Math.sin(t * .00021)); ty = H * (.5 + .28 * Math.sin(t * .00029 + 1.2)); }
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
      var label = count + (count === 1 ? " legame osservato" : " legami osservati");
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
