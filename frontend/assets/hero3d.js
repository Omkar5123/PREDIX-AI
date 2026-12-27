/* Hand-rolled 3D scene (no libraries): past candles, then a fan of possible next moves. */
(() => {
  const canvas = document.getElementById("scene");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let w = 0, h = 0, yaw = -0.55, pitch = 0.32, drag = null, visible = true, t = 0;

  let seed = 11;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const candles = [];
  let price = -50;
  for (let i = 0; i < 22; i++) {
    const open = price;
    price += (rnd() - 0.37) * 30;
    candles.push({ x: -250 + i * 17, open, close: price, hi: Math.max(open, price) + rnd() * 16, lo: Math.min(open, price) - rnd() * 16 });
  }
  const last = price, startX = candles[candles.length - 1].x + 12;
  const paths = [];
  for (let p = 0; p < 17; p++) {
    const spread = (p - 8) / 8;
    let y = last;
    const pts = [[startX, y, 0]];
    for (let s = 1; s <= 12; s++) {
      y += (rnd() - 0.5) * 20 + spread * 8;
      pts.push([startX + s * 14, y, spread * s * 10]);
    }
    paths.push({ pts, up: y >= last });
  }

  function project([x, y, z]) {
    const cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch);
    const x1 = x * cy - z * sy, z1 = x * sy + z * cy;
    const y1 = y * cp - z1 * sp, z2 = y * sp + z1 * cp;
    const scale = 760 / (760 + z2) * Math.min(w / 540, h / 390);
    return [w / 2 + x1 * scale, h / 2 - y1 * scale, z2];
  }

  function line(a, b, color, width) {
    const p = project(a), q = project(b);
    ctx.strokeStyle = color; ctx.lineWidth = width;
    ctx.beginPath(); ctx.moveTo(p[0], p[1]); ctx.lineTo(q[0], q[1]); ctx.stroke();
  }

  function box(c) {
    const up = c.close >= c.open;
    const y0 = Math.min(c.open, c.close), y1 = Math.max(c.open, c.close) + 2;
    const v = [];
    for (const x of [c.x - 5, c.x + 5]) for (const y of [y0, y1]) for (const z of [-7, 7]) v.push(project([x, y, z]));
    const faces = [[0, 1, 3, 2], [4, 5, 7, 6], [0, 1, 5, 4], [2, 3, 7, 6], [0, 2, 6, 4], [1, 3, 7, 5]]
      .map((f, i) => ({ f, i, z: f.reduce((s, k) => s + v[k][2], 0) }))
      .sort((a, b) => b.z - a.z);
    const shade = [0.6, 0.75, 0.45, 1, 0.82, 0.9];
    const rgb = up ? [52, 217, 176] : [255, 125, 138];
    line([c.x, c.lo, 0], [c.x, c.hi, 0], `rgb(${rgb})`, 1.5);
    for (const { f, i } of faces) {
      ctx.fillStyle = `rgb(${rgb.map((n) => Math.round(n * shade[i]))})`;
      ctx.beginPath();
      f.forEach((k, j) => (j ? ctx.lineTo(v[k][0], v[k][1]) : ctx.moveTo(v[k][0], v[k][1])));
      ctx.fill();
    }
  }

  function draw() {
    ctx.clearRect(0, 0, w, h);
    for (let x = -260; x <= 320; x += 58) line([x, -125, -110], [x, -125, 110], "rgba(143,156,214,.22)", 1);
    for (let z = -110; z <= 110; z += 55) line([-260, -125, z], [320, -125, z], "rgba(143,156,214,.22)", 1);
    [...candles].sort((a, b) => project([b.x, 0, 0])[2] - project([a.x, 0, 0])[2]).forEach(box);
    paths.forEach((path, n) => {
      const color = path.up ? "52,217,176" : "255,125,138";
      for (let s = 1; s < path.pts.length; s++) line(path.pts[s - 1], path.pts[s], `rgba(${color},${0.75 - s * 0.04})`, 1.6);
      const at = (t * 0.25 + n * 0.37) % (path.pts.length - 1), i = Math.floor(at), k = at - i;
      const dot = project(path.pts[i].map((a, d) => a + (path.pts[i + 1][d] - a) * k));
      ctx.fillStyle = "#ffb224"; ctx.beginPath(); ctx.arc(dot[0], dot[1], 2.4, 0, 7); ctx.fill();
    });
  }

  function resize() {
    const dpr = Math.min(devicePixelRatio || 1, 2);
    w = canvas.clientWidth; h = canvas.clientHeight;
    canvas.width = w * dpr; canvas.height = h * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    draw();
  }

  canvas.addEventListener("pointerdown", (e) => { drag = [e.clientX, e.clientY]; canvas.setPointerCapture(e.pointerId); });
  canvas.addEventListener("pointermove", (e) => {
    if (!drag) return;
    yaw += (e.clientX - drag[0]) * 0.008;
    pitch = Math.max(-0.2, Math.min(0.9, pitch + (e.clientY - drag[1]) * 0.005));
    drag = [e.clientX, e.clientY];
    draw();
  });
  ["pointerup", "pointercancel"].forEach((n) => canvas.addEventListener(n, () => { drag = null; }));
  new ResizeObserver(resize).observe(canvas);
  new IntersectionObserver(([e]) => { visible = e.isIntersecting; }).observe(canvas);

  if (!still) {
    let prev = 0, clock = 0;
    const loop = (now) => {
      const dt = Math.min((now - prev) / 1000, 0.05); prev = now;
      if (visible && !drag) { t += dt * 4; clock += dt; yaw += Math.cos(clock * 0.35) * dt * 0.06; draw(); }
      requestAnimationFrame(loop);
    };
    requestAnimationFrame(loop);
    document.querySelectorAll(".features article").forEach((card) => {
      card.addEventListener("pointermove", (e) => {
        const r = card.getBoundingClientRect();
        card.style.transform = `perspective(700px) rotateY(${((e.clientX - r.left) / r.width - 0.5) * 7}deg) rotateX(${-((e.clientY - r.top) / r.height - 0.5) * 7}deg)`;
      });
      card.addEventListener("pointerleave", () => { card.style.transform = ""; });
    });
  }
})();
