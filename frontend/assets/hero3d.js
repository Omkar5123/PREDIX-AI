/* Interactive 3D Market Sculpture (pure Canvas 2D projection, zero libraries).
 * Strictly warm emerald, lime, gold, coral & crimson — zero purple, zero blue.
 */
(() => {
  const canvas = document.getElementById("scene");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;

  let w = 0;
  let h = 0;
  let yaw = -0.58;
  let pitch = 0.28;
  let targetYaw = -0.58;
  let targetPitch = 0.28;
  let autoOrbit = !still;
  let mood = "balanced"; // "bullish" | "balanced" | "volatile"
  let drag = null;
  let visible = true;
  let t = 0;
  let clock = 0;

  // Deterministic pseudo-random generator
  function makeRnd(seedInit) {
    let s = seedInit;
    return () => {
      s = (s * 16807) % 2147483647;
      return s / 2147483647;
    };
  }

  // Generate 3D historical candlesticks
  const candles = [];
  {
    const rnd = makeRnd(23);
    let price = -48;
    for (let i = 0; i < 20; i++) {
      const open = price;
      price += (rnd() - 0.36) * 28;
      candles.push({
        x: -245 + i * 18.5,
        open,
        close: price,
        hi: Math.max(open, price) + 6 + rnd() * 16,
        lo: Math.min(open, price) - 6 - rnd() * 16,
        vol: 14 + rnd() * 34,
      });
    }
  }

  const lastPrice = candles[candles.length - 1].close;
  const startX = candles[candles.length - 1].x + 18;

  // Build colorful 3D forecast paths depending on selected mood
  let paths = [];
  function buildPaths(nextMood) {
    mood = nextMood;
    const rnd = makeRnd(nextMood === "bullish" ? 71 : nextMood === "volatile" ? 137 : 41);
    const count = 19;
    paths = [];
    for (let p = 0; p < count; p++) {
      const norm = (p - (count - 1) / 2) / ((count - 1) / 2); // -1..+1
      let y = lastPrice;
      const pts = [[startX, y, 0]];
      const bias = nextMood === "bullish" ? 6.8 : nextMood === "volatile" ? norm * 3.5 : 0.8;
      const amp = nextMood === "volatile" ? 26 : 16;
      const spreadScale = nextMood === "volatile" ? 15 : 11;
      for (let s = 1; s <= 12; s++) {
        y += (rnd() - 0.48) * amp + norm * (nextMood === "bullish" ? 6.5 : 9) + bias;
        pts.push([startX + s * 15, y, norm * s * spreadScale]);
      }
      const delta = y - lastPrice;
      // Vibrant multi-color palette: emerald, lime, gold, coral, crimson (NO blue, NO purple)
      let rgb;
      if (delta > 55) rgb = [0, 229, 155];       // Emerald
      else if (delta > 18) rgb = [166, 242, 58]; // Lime
      else if (delta > -18) rgb = [255, 194, 51];// Solar Gold
      else if (delta > -55) rgb = [255, 107, 53];// Tangerine Coral
      else rgb = [255, 68, 102];                 // Crimson Rose
      paths.push({ pts, rgb });
    }
  }
  buildPaths("balanced");

  // Floating 3D diamond crystals (depth-sorted)
  const crystals = [
    { base: [-200, 92, -62], r: 10, phase: 0.2, rgb: [255, 194, 51] },
    { base: [-40, 128, 70], r: 8, phase: 1.6, rgb: [0, 229, 155] },
    { base: [120, 118, -74], r: 11, phase: 2.9, rgb: [255, 107, 53] },
    { base: [215, 76, 68], r: 9, phase: 4.1, rgb: [166, 242, 58] },
    { base: [42, -96, 86], r: 7, phase: 5.0, rgb: [255, 68, 102] },
  ];

  // Orbiting halo ring around forecast pivot
  const ringPts = [];
  for (let i = 0; i < 48; i++) {
    const a = (i / 48) * Math.PI * 2;
    ringPts.push([startX + 72 + Math.cos(a) * 98, lastPrice + Math.sin(a) * 18, Math.sin(a) * 92]);
  }

  function project([x, y, z]) {
    const cy = Math.cos(yaw);
    const sy = Math.sin(yaw);
    const cp = Math.cos(pitch);
    const sp = Math.sin(pitch);
    const x1 = x * cy - z * sy;
    const z1 = x * sy + z * cy;
    const y1 = y * cp - z1 * sp;
    const z2 = y * sp + z1 * cp;
    const dist = 780;
    const scale = (dist / (dist + z2)) * Math.min(w / 560, h / 375);
    return [w / 2 + x1 * scale, h / 2 - y1 * scale, z2, scale];
  }

  function drawLine(a, b, color, width) {
    const p = project(a);
    const q = project(b);
    ctx.strokeStyle = color;
    ctx.lineWidth = width;
    ctx.beginPath();
    ctx.moveTo(p[0], p[1]);
    ctx.lineTo(q[0], q[1]);
    ctx.stroke();
  }

  function drawFloor() {
    const floorY = -126;
    // Soft glowing floor sheet
    const corners = [
      project([-270, floorY, -125]),
      project([315, floorY, -125]),
      project([315, floorY, 125]),
      project([-270, floorY, 125]),
    ];
    const grad = ctx.createLinearGradient(corners[0][0], corners[0][1], corners[2][0], corners[2][1]);
    grad.addColorStop(0, "rgba(0, 229, 155, 0.08)");
    grad.addColorStop(0.5, "rgba(255, 194, 51, 0.05)");
    grad.addColorStop(1, "rgba(255, 107, 53, 0.09)");
    ctx.fillStyle = grad;
    ctx.beginPath();
    corners.forEach((p, i) => (i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])));
    ctx.closePath();
    ctx.fill();

    // Warm emerald/amber/coral grid lines
    for (let x = -270; x <= 315; x += 45) {
      const alpha = x === startX ? 0.42 : 0.16;
      const col = x > startX ? `rgba(255, 194, 51, ${alpha})` : `rgba(0, 229, 155, ${alpha})`;
      drawLine([x, floorY, -125], [x, floorY, 125], col, 1);
    }
    for (let z = -125; z <= 125; z += 50) {
      drawLine([-270, floorY, z], [315, floorY, z], "rgba(255, 107, 53, 0.15)", 1);
    }
    // Vertical decision plane marker at forecast start
    drawLine([startX, floorY, -108], [startX, 110, -108], "rgba(255, 194, 51, 0.18)", 1);
    drawLine([startX, floorY, 108], [startX, 110, 108], "rgba(255, 194, 51, 0.18)", 1);
  }

  function drawBox(c, floorY) {
    const up = c.close >= c.open;
    const rgb = up ? [0, 229, 155] : [255, 68, 102];
    const y0 = Math.min(c.open, c.close);
    const y1 = Math.max(c.open, c.close) + 3;

    // Ground volume shadow pillar
    const sTop = floorY + c.vol * 0.48;
    drawLine([c.x, floorY, 0], [c.x, sTop, 0], `rgba(${rgb.join(",")}, 0.24)`, 5);

    // 3D vertices
    const hw = 6;
    const hd = 8;
    const v = [];
    for (const x of [c.x - hw, c.x + hw]) {
      for (const y of [y0, y1]) {
        for (const z of [-hd, hd]) v.push(project([x, y, z]));
      }
    }
    const faces = [
      { f: [0, 1, 3, 2], shade: 0.62 },
      { f: [4, 5, 7, 6], shade: 0.80 },
      { f: [0, 1, 5, 4], shade: 0.48 },
      { f: [2, 3, 7, 6], shade: 1.15 }, // bright specular top face
      { f: [0, 2, 6, 4], shade: 0.88 },
      { f: [1, 3, 7, 5], shade: 0.96 },
    ]
      .map((item) => ({
        ...item,
        z: item.f.reduce((s, k) => s + v[k][2], 0),
      }))
      .sort((a, b) => b.z - a.z);

    // Glowing wick
    drawLine([c.x, c.lo, 0], [c.x, c.hi, 0], `rgba(${rgb.join(",")}, 0.92)`, 1.9);

    for (const { f, shade } of faces) {
      const lit = rgb.map((n) => Math.min(255, Math.round(n * shade)));
      ctx.fillStyle = `rgb(${lit[0]},${lit[1]},${lit[2]})`;
      ctx.beginPath();
      f.forEach((k, j) => (j ? ctx.lineTo(v[k][0], v[k][1]) : ctx.moveTo(v[k][0], v[k][1])));
      ctx.closePath();
      ctx.fill();
      ctx.strokeStyle = "rgba(255, 250, 232, 0.14)";
      ctx.lineWidth = 0.65;
      ctx.stroke();
    }
  }

  function drawCrystal(cr) {
    const bob = Math.sin(clock * 1.8 + cr.phase) * 9;
    const cx = cr.base[0];
    const cy = cr.base[1] + bob;
    const cz = cr.base[2];
    const r = cr.r;
    const rot = clock * 0.9 + cr.phase;
    const top = project([cx, cy + r * 1.45, cz]);
    const bot = project([cx, cy - r * 1.45, cz]);
    const ring = [0, 1, 2, 3].map((i) => {
      const a = rot + (i * Math.PI) / 2;
      return project([cx + Math.cos(a) * r, cy, cz + Math.sin(a) * r]);
    });
    const faces = [];
    for (let i = 0; i < 4; i++) {
      const n = (i + 1) % 4;
      faces.push({ pts: [top, ring[i], ring[n]], shade: 0.95 + i * 0.08 });
      faces.push({ pts: [bot, ring[n], ring[i]], shade: 0.55 + i * 0.06 });
    }
    faces
      .map((fc) => ({ ...fc, z: fc.pts.reduce((s, p) => s + p[2], 0) }))
      .sort((a, b) => b.z - a.z)
      .forEach((fc) => {
        const col = cr.rgb.map((v) => Math.min(255, Math.round(v * fc.shade)));
        ctx.fillStyle = `rgba(${col[0]},${col[1]},${col[2]}, 0.88)`;
        ctx.beginPath();
        ctx.moveTo(fc.pts[0][0], fc.pts[0][1]);
        ctx.lineTo(fc.pts[1][0], fc.pts[1][1]);
        ctx.lineTo(fc.pts[2][0], fc.pts[2][1]);
        ctx.closePath();
        ctx.fill();
      });
  }

  function draw() {
    ctx.clearRect(0, 0, w, h);

    // Subtle atmospheric radial center glow (emerald + amber)
    const aura = ctx.createRadialGradient(w * 0.54, h * 0.45, 20, w * 0.54, h * 0.45, Math.min(w, h) * 0.62);
    aura.addColorStop(0, "rgba(255, 194, 51, 0.14)");
    aura.addColorStop(0.5, "rgba(0, 229, 155, 0.08)");
    aura.addColorStop(1, "rgba(0, 0, 0, 0)");
    ctx.fillStyle = aura;
    ctx.fillRect(0, 0, w, h);

    drawFloor();

    // Orbiting dashed forecast halo
    ctx.save();
    ctx.setLineDash([5, 6]);
    ctx.strokeStyle = "rgba(255, 194, 51, 0.28)";
    ctx.lineWidth = 1.25;
    ctx.beginPath();
    ringPts.forEach((pt, idx) => {
      const p = project(pt);
      if (idx === 0) ctx.moveTo(p[0], p[1]);
      else ctx.lineTo(p[0], p[1]);
    });
    ctx.closePath();
    ctx.stroke();
    ctx.restore();

    // Depth-sorted 3D candlesticks
    [...candles]
      .sort((a, b) => project([b.x, 0, 0])[2] - project([a.x, 0, 0])[2])
      .forEach((c) => drawBox(c, -126));

    // Glowing anchor sphere at latest close
    const anchor = project([startX, lastPrice, 0]);
    const aGlow = ctx.createRadialGradient(anchor[0], anchor[1], 1, anchor[0], anchor[1], 18);
    aGlow.addColorStop(0, "rgba(255, 214, 102, 0.95)");
    aGlow.addColorStop(0.45, "rgba(255, 107, 53, 0.45)");
    aGlow.addColorStop(1, "rgba(255, 107, 53, 0)");
    ctx.fillStyle = aGlow;
    ctx.beginPath();
    ctx.arc(anchor[0], anchor[1], 18, 0, Math.PI * 2);
    ctx.fill();

    // Colorful 3D forecast paths with traveling orbs
    paths.forEach((path, n) => {
      const rgbStr = path.rgb.join(",");
      for (let s = 1; s < path.pts.length; s++) {
        const alpha = Math.max(0.18, 0.86 - s * 0.045);
        drawLine(path.pts[s - 1], path.pts[s], `rgba(${rgbStr}, ${alpha})`, s < 4 ? 2.2 : 1.55);
      }
      const at = (t * 0.28 + n * 0.41) % (path.pts.length - 1);
      const i = Math.floor(at);
      const k = at - i;
      const interp = path.pts[i].map((a, d) => a + (path.pts[i + 1][d] - a) * k);
      const dot = project(interp);
      const rad = Math.max(2.2, 3.4 * dot[3]);

      ctx.fillStyle = `rgba(${rgbStr}, 0.28)`;
      ctx.beginPath();
      ctx.arc(dot[0], dot[1], rad * 2.5, 0, Math.PI * 2);
      ctx.fill();

      ctx.fillStyle = "#fff8e4";
      ctx.beginPath();
      ctx.arc(dot[0], dot[1], rad, 0, Math.PI * 2);
      ctx.fill();
    });

    // Floating 3D crystals
    [...crystals]
      .sort((a, b) => project(b.base)[2] - project(a.base)[2])
      .forEach(drawCrystal);
  }

  function resize() {
    const dpr = Math.min(devicePixelRatio || 1, 2);
    w = canvas.clientWidth;
    h = canvas.clientHeight;
    canvas.width = Math.max(1, Math.round(w * dpr));
    canvas.height = Math.max(1, Math.round(h * dpr));
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    draw();
  }

  // Pointer drag-to-orbit
  canvas.addEventListener("pointerdown", (e) => {
    drag = [e.clientX, e.clientY];
    canvas.setPointerCapture(e.pointerId);
  });
  canvas.addEventListener("pointermove", (e) => {
    if (!drag) return;
    targetYaw += (e.clientX - drag[0]) * 0.008;
    targetPitch = Math.max(-0.18, Math.min(0.86, targetPitch + (e.clientY - drag[1]) * 0.005));
    yaw = targetYaw;
    pitch = targetPitch;
    drag = [e.clientX, e.clientY];
    draw();
  });
  ["pointerup", "pointercancel"].forEach((ev) =>
    canvas.addEventListener(ev, () => { drag = null; })
  );
  canvas.addEventListener("dblclick", () => {
    targetYaw = -0.58;
    targetPitch = 0.28;
    if (still) { yaw = targetYaw; pitch = targetPitch; draw(); }
  });

  // Wire interactive mood / orbit / reset controls
  document.querySelectorAll("[data-scene-mood]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("[data-scene-mood]").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      buildPaths(btn.getAttribute("data-scene-mood"));
      draw();
    });
  });

  const orbitBtn = document.getElementById("orbitToggle");
  if (orbitBtn) {
    orbitBtn.addEventListener("click", () => {
      autoOrbit = !autoOrbit;
      orbitBtn.textContent = autoOrbit ? "Pause spin" : "Spin 3D";
      orbitBtn.classList.toggle("active", autoOrbit);
    });
  }
  const resetBtn = document.getElementById("resetScene");
  if (resetBtn) {
    resetBtn.addEventListener("click", () => {
      targetYaw = -0.58;
      targetPitch = 0.28;
      yaw = targetYaw;
      pitch = targetPitch;
      draw();
    });
  }

  new ResizeObserver(resize).observe(canvas);
  new IntersectionObserver(([e]) => { visible = e.isIntersecting; }).observe(canvas);

  if (!still) {
    let prev = performance.now();
    const loop = (now) => {
      const dt = Math.min((now - prev) / 1000, 0.05);
      prev = now;
      if (visible) {
        clock += dt;
        t += dt * 4.2;
        if (!drag && autoOrbit) {
          targetYaw += Math.cos(clock * 0.42) * dt * 0.14;
          yaw += (targetYaw - yaw) * Math.min(1, dt * 6);
          pitch += (targetPitch - pitch) * Math.min(1, dt * 6);
        }
        draw();
      }
      requestAnimationFrame(loop);
    };
    requestAnimationFrame(loop);
  }
})();
