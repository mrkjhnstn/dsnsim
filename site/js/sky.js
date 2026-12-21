// dsnsim sky view: azimuth/elevation polar chart of spacecraft over a DSN complex (or any site).
// Reads the same data files as the main viewer (data/schedule.json, data/ephem.json).
// Positions in ephem.json are geocentric J2000 equatorial km; az/el is computed topocentrically
// from the site (ignores precession, nutation and refraction: well under a degree for display).
'use strict';
(() => {
  const $ = (id) => document.getElementById(id);
  const params = new URLSearchParams(location.search);
  const DEG = Math.PI / 180;
  const C = { track: '#4fd8ff', uplink: '#ffb347', setup: '#7aa2ff', teardown: '#9aa4b5', idle: '#5d6a80' };
  const REGION = { heo: '#9be7ff', l1l2: '#b8f5c5', lunar: '#dddddd', mars: '#ff9a76', mercury: '#c9b6a6', helio: '#ffe08a', outer: '#d0b3ff' };
  const ST = { none: 0, setup: 1, track: 2, up: 3, teardown: 4 };
  const ST_NAME = ['', 'setup', 'down', 'up + down', 'teardown'];
  const ST_CLASS = ['', 'setup', 'track', 'up', 'teardown'];
  const ST_COLOR = [C.idle, C.setup, C.track, C.uplink, C.teardown];   // [0] is lightened in daylight
  const STEP = 600;               // seconds between precomputed track samples
  const TAIL = 3600;              // tail length behind each dot
  const BACK_S = 86400, FWD_S = 7 * 86400;
  const EL_LIMIT = 6;   // degrees
  const C_KM_S = 299792.458;
  const SPANS = { now: 0, '0': 0, '3h': 10800, '12h': 43200, '1d': 86400, '24h': 86400, '3d': 259200, '7d': 604800 };
  const COMPLEX_TZ = { GDSCC: ['America/Los_Angeles', 'en-US'], CDSCC: ['Australia/Sydney', 'en-AU'], MDSCC: ['Europe/Madrid', 'en-GB'] };
  const COMPLEX_LABEL = { GDSCC: 'GOLDSTONE', CDSCC: 'CANBERRA', MDSCC: 'MADRID' };
  const UI_STEPS = [1, 1.25, 1.5, 2, 2.5];

  let schedule = null, ephem = null, generated = 0, tMin = 0, tMax = 0;
  let site = null;                // {key, name, lat, lon, altKm, r:[3], e, n, u}
  let grid = null;                // {t0, n, objs:[...]}
  let span = 43200;
  let sel = null;                 // selected object key
  const ui = { scale: 1 };
  const clock = { t: 0, rate: 1, dir: 1, playing: true, live: true };
  let dirty = true;

  // ------------------------------------------------------------ astronomy
  function gmst(t) {
    const d = t / 86400 + 2440587.5 - 2451545.0;
    return ((280.46061837 + 360.98564736629 * d) % 360 + 360) % 360 * DEG;
  }
  function makeSite(key, name, lat, lon, altKm = 0) {
    const f = 1 / 298.257223563, a = 6378.137, e2 = f * (2 - f);
    const p = lat * DEG, l = lon * DEG, sp = Math.sin(p), cp = Math.cos(p), sl = Math.sin(l), cl = Math.cos(l);
    const N = a / Math.sqrt(1 - e2 * sp * sp);
    return {
      key, name, lat, lon,
      r: [(N + altKm) * cp * cl, (N + altKm) * cp * sl, (N * (1 - e2) + altKm) * sp],
      e: [-sl, cl, 0], n: [-sp * cl, -sp * sl, cp], u: [cp * cl, cp * sl, sp],
    };
  }
  // Topocentric azimuth (deg, from north through east), elevation (deg) and range (km).
  function azel(p, t, S, out) {
    const th = gmst(t), c = Math.cos(th), s = Math.sin(th);
    const x = c * p[0] + s * p[1] - S.r[0], y = -s * p[0] + c * p[1] - S.r[1], z = p[2] - S.r[2];
    const E = x * S.e[0] + y * S.e[1], N = x * S.n[0] + y * S.n[1] + z * S.n[2], U = x * S.u[0] + y * S.u[1] + z * S.u[2];
    const rng = Math.hypot(x, y, z);
    out[0] = (Math.atan2(E, N) / DEG + 360) % 360; out[1] = Math.asin(U / rng) / DEG; out[2] = rng;
    return out;
  }
  function trackFor(key) {
    let o = ephem.objects[key];
    if (o && o.alias) o = ephem.objects[o.alias];
    return o && o.pos ? o : null;
  }
  const P = [0, 0, 0];
  function interp(tr, t) {
    const u = (t - tr.t0) / tr.step, n = tr.pos.length;
    if (u < 0 || u > n - 1) return null;
    const i = Math.min(Math.floor(u), n - 2), f = u - i, a = tr.pos[i], b = tr.pos[i + 1];
    P[0] = a[0] + f * (b[0] - a[0]); P[1] = a[1] + f * (b[1] - a[1]); P[2] = a[2] + f * (b[2] - a[2]);
    return P;
  }
  const AE = [0, 0, 0];
  function azelAt(key, t) {
    const tr = trackFor(key);
    const p = tr && interp(tr, t);
    return p ? azel(p, t, site, [0, 0, 0]) : null;   // a new array: callers may keep it
  }

  // ------------------------------------------------------------ schedule at the site
  function siteActs() {   // tracks at this complex, by mission
    const by = new Map();
    if (!site || !COMPLEX_LABEL[site.key]) return by;
    for (const a of schedule.activities) {
      const ant = schedule.antennas[String(a.dss)];
      if (!ant || ant.complex !== site.key || a.kind !== 'track') continue;
      if (!a.t) {
        a.t = [a.start, a.bot, a.eot, a.end].map((x) => Date.parse(x) / 1000);
        a.up = (a.uplink || []).map(([s, e]) => [Date.parse(s) / 1000, Date.parse(e) / 1000]);
      }
      (by.get(a.user) ?? by.set(a.user, []).get(a.user)).push(a);
    }
    for (const l of by.values()) l.sort((p, q) => p.t[0] - q.t[0]);
    return by;
  }
  // Pass state at t: uplink > tracking > setup > teardown when several passes overlap.
  const RANK = [0, 2, 3, 4, 1];
  function stateAt(acts, t) {
    let code = 0; const on = [];
    if (!acts) return { code, on };
    for (const a of acts) {
      if (t < a.t[0] || t >= a.t[3]) continue;
      let c = t < a.t[1] ? ST.setup : t < a.t[2] ? ST.track : ST.teardown;
      if (c === ST.track && a.up.some(([s, e]) => t >= s && t < e)) c = ST.up;
      on.push([a, c]);
      if (RANK[c] > RANK[code]) code = c;
    }
    return { code, on };
  }

  // Precompute az/el and pass state on a fixed time grid for every object at this site.
  function buildGrid() {
    const acts = siteActs();
    const t0 = Math.floor((tMin - TAIL - STEP) / STEP) * STEP, n = Math.ceil((tMax - t0) / STEP) + 2;
    const objs = [];
    const keys = Object.keys(ephem.objects).filter((k) => ephem.missions[k] && trackFor(k));
    for (const key of keys) {
      const m = ephem.missions[key], tr = trackFor(key);
      const az = new Float32Array(n), el = new Float32Array(n), st = new Uint8Array(n);
      const a = acts.get(key);
      for (let i = 0; i < n; i++) {
        const t = t0 + i * STEP, p = interp(tr, t);
        if (p) { azel(p, t, site, AE); az[i] = AE[0]; el[i] = AE[1]; } else { el[i] = -99; }
        if (a) st[i] = stateAt(a, t).code;
      }
      objs.push({ key, name: m.name, region: m.region, alias: ephem.objects[key].alias || null, az, el, st, acts: a || null });
    }
    grid = { t0, n, objs };
    dirty = true;
  }

  // ------------------------------------------------------------ chart geometry and drawing
  const canvas = $('chart'), ctx = canvas.getContext('2d');
  const geo = { w: 1, h: 1, cx: 0, cy: 0, R: 1 };
  function layout() {
    const r = $('chartwrap').getBoundingClientRect(), dpr = Math.min(devicePixelRatio || 1, 2);
    geo.w = Math.max(r.width, 1); geo.h = Math.max(r.height, 1);
    canvas.width = Math.round(geo.w * dpr); canvas.height = Math.round(geo.h * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    geo.cx = geo.w / 2; geo.cy = geo.h / 2;
    geo.R = Math.max(Math.min(geo.w, geo.h) / 2 - 26 * ui.scale, 20);
    // Illustrated frame: scaled to the chart height, with the sky circle inside its ring. When the
    // area is too narrow for the whole frame, the side panels are trimmed; the ring always fits.
    const fr = $('frame'), useFrame = Math.min(geo.w, geo.h) >= 240;
    geo.labelR = geo.R + 9 * ui.scale;
    if (useFrame) {
      const k = Math.min(geo.h / FRAME.h, geo.w / (2 * FRAME.rRing)), fw = FRAME.w * k, fh = FRAME.h * k;
      const left = (geo.w - fw) / 2, top = (geo.h - fh) / 2;
      Object.assign(fr.style, { display: 'block', position: 'absolute', left: `${left}px`, top: `${top}px`, width: `${fw}px`, height: `${fh}px` });
      geo.cx = left + FRAME.cx * k; geo.cy = top + FRAME.cy * k;
      // Compass letters go in the dark band inside the ring; at small scales, shrink the sky to make room.
      const band = (FRAME.rBand - FRAME.rSky) * k, need = 16 * ui.scale;
      geo.R = FRAME.rSky * k - Math.max(0, need - band);
      geo.labelR = (geo.R + FRAME.rBand * k) / 2;
    } else fr.style.display = 'none';
    geo.framed = useFrame;
    drawStars(0);
    const btns = document.querySelector('#controls .buttons');
    document.body.classList.toggle('stack-controls', !!btns && btns.scrollWidth > innerWidth * 0.5);
    dirty = true;
  }
  // Frame artwork geometry, in its own pixels: size, ring centre, sky radius inside the
  // degree band.
  // rBand: inner edge of the degree band; rRing: outside of the gold ring.
  const FRAME = { w: 2004, h: 1331, cx: 1002, cy: 665, rSky: 622, rBand: 654, rRing: 684 };
  // Background starfield in an engraved style (narrow screens, and the margins around the frame).
  // Fixed seed: the stars stay put between redraws.
  const INK = '#e3d3ab';
  function drawStars(vigSize) {
    const sc = $('stars'), dpr = Math.min(devicePixelRatio || 1, 2);
    sc.width = Math.round(geo.w * dpr); sc.height = Math.round(geo.h * dpr);
    const c = sc.getContext('2d');
    c.setTransform(dpr, 0, 0, dpr, 0, 0);
    c.clearRect(0, 0, geo.w, geo.h);
    const k = (vigSize || 240) / 200;                  // vignette units -> pixels
    let seed = 20261220;
    const rnd = () => { seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
    const cell = 200 * k, nStars = Math.round(geo.w * geo.h / (cell * cell) * 4.5), nDots = Math.round(geo.w * geo.h / (cell * cell) * 7);
    const free = (x, y, pad) => {
      if (Math.hypot(x - geo.cx, y - geo.cy) < geo.R + pad) return false;
      if (vigSize && (x < vigSize + pad || x > geo.w - vigSize - pad) && (y < vigSize + pad || y > geo.h - vigSize - pad)) return false;
      return true;
    };
    c.strokeStyle = INK; c.fillStyle = INK; c.globalAlpha = 0.25; c.lineCap = 'round';
    for (let i = 0; i < nStars; i++) {
      const x = rnd() * geo.w, y = rnd() * geo.h, s = (2.2 + rnd() * 1.4) * k;
      if (!free(x, y, s + 4)) continue;
      c.lineWidth = 0.6 * k; c.beginPath(); c.moveTo(x - s, y); c.lineTo(x + s, y); c.moveTo(x, y - s); c.lineTo(x, y + s); c.stroke();
      const q = s * 0.45;
      c.lineWidth = 0.35 * k; c.beginPath(); c.moveTo(x - q, y - q); c.lineTo(x + q, y + q); c.moveTo(x - q, y + q); c.lineTo(x + q, y - q); c.stroke();
    }
    for (let i = 0; i < nDots; i++) {
      const x = rnd() * geo.w, y = rnd() * geo.h;
      if (!free(x, y, 3)) continue;
      c.beginPath(); c.arc(x, y, 0.55 * k, 0, Math.PI * 2); c.fill();
    }
  }

  // Looking up at the sky: north at the top, east on the left.
  function proj(az, el) {
    const r = geo.R * (90 - el) / 90;
    return [geo.cx - r * Math.sin(az * DEG), geo.cy - r * Math.cos(az * DEG)];
  }
  function font(px, weight = 400) { return `${weight} ${px * ui.scale}px ui-monospace, "SF Mono", Menlo, Consolas, monospace`; }

  // Sky colour by the Sun's elevation: night (below -18°), twilight, day. Day stops at a mid blue
  // so the pass colours and white labels stay readable.
  const SKY = [[-90, [10, 16, 30]], [-18, [10, 16, 30]], [-12, [16, 26, 48]], [-6, [26, 42, 72]], [0, [46, 74, 116]], [8, [60, 100, 150]], [90, [66, 112, 166]]];
  function skyRgb(el) {
    for (let k = 1; k < SKY.length; k++) {
      const [e1, c1] = SKY[k - 1], [e2, c2] = SKY[k];
      if (el <= e2) { const f = Math.max(0, (el - e1) / (e2 - e1)); return c1.map((v, j) => Math.round(v + f * (c2[j] - v))); }
    }
    return SKY[SKY.length - 1][1];
  }
  let dayLevel = 0;   // 0 night … 1 full day; lightens idle tracks and grid lines in daylight
  function drawGrid(sun) {
    const { cx, cy, R } = geo;
    const sunEl = sun ? sun[1] : -90;
    dayLevel = Math.min(1, Math.max(0, (sunEl + 6) / 14));
    const rgb = skyRgb(sunEl);
    ctx.save();
    ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2);
    ctx.fillStyle = `rgb(${rgb.join(',')})`; ctx.fill();
    ctx.clip();
    if (sun && sunEl > -8) {   // glow around the Sun, also lighting the horizon just before sunrise / after sunset
      const [sx, sy] = proj(sun[0], Math.max(sunEl, -8));
      const g = ctx.createRadialGradient(sx, sy, 0, sx, sy, R * 0.75);
      const a = 0.28 * Math.min(1, (sunEl + 8) / 10);
      g.addColorStop(0, `rgba(255,236,190,${a})`); g.addColorStop(1, 'rgba(255,236,190,0)');
      ctx.fillStyle = g; ctx.fillRect(cx - R, cy - R, 2 * R, 2 * R);
    }
    ctx.restore();
    ST_COLOR[0] = dayLevel > 0.5 ? '#b4c3d8' : C.idle;
    ctx.lineWidth = 1;
    ctx.strokeStyle = 'rgba(120,160,220,0.55)';
    ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2); ctx.stroke();
    ctx.strokeStyle = dayLevel > 0.5 ? 'rgba(220,232,250,0.25)' : 'rgba(120,160,220,0.22)';
    ctx.setLineDash([3, 4]);
    for (const el of [30, 60]) { ctx.beginPath(); ctx.arc(cx, cy, R * (90 - el) / 90, 0, Math.PI * 2); ctx.stroke(); }
    ctx.setLineDash([1, 4]); ctx.strokeStyle = 'rgba(240,160,48,0.45)';
    ctx.beginPath(); ctx.arc(cx, cy, R * (90 - EL_LIMIT) / 90, 0, Math.PI * 2); ctx.stroke();
    ctx.setLineDash([]);
    ctx.strokeStyle = 'rgba(120,160,220,0.12)';
    for (let az = 0; az < 360; az += 30) { const [x, y] = proj(az, 0); ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(x, y); ctx.stroke(); }
    ctx.fillStyle = geo.framed ? '#d9b46c' : '#7f90ad'; ctx.font = font(12, 600); ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    for (const [az, l] of [[0, 'N'], [90, 'E'], [180, 'S'], [270, 'W']]) { const [x, y] = proj(az, 90 - 90 * (geo.labelR || R + 9 * ui.scale) / R); ctx.fillText(l, x, y); }
    ctx.font = font(10); ctx.fillStyle = 'rgba(127,144,173,0.8)'; ctx.textAlign = 'left';
    for (const el of [30, 60]) { const [x, y] = proj(180 + 8, el); ctx.fillText(`${el}°`, x + 3, y); }
  }

  function strokeRun(pts, color, alpha, width) {
    if (pts.length < 4) return;
    ctx.globalAlpha = alpha; ctx.strokeStyle = color; ctx.lineWidth = width;
    ctx.beginPath(); ctx.moveTo(pts[0], pts[1]);
    for (let k = 2; k < pts.length; k += 2) ctx.lineTo(pts[k], pts[k + 1]);
    ctx.stroke();
  }

  // Track from now to now+span: fades with time ahead; scheduled parts in pass colours.
  function drawTrack(o, t, cur, dim, emph) {
    if (!span) return;
    const { t0, n } = grid, i0 = Math.ceil((t - t0) / STEP), i1 = Math.min(Math.floor((t + span - t0) / STEP), n - 1);
    if (i1 <= i0) return;
    const chunk = Math.max(4, Math.ceil((i1 - i0) / 50));
    let pts = cur && cur[1] >= 0 ? proj(cur[0], cur[1]) : [], runSt = -1, runStart = i0;
    const flush = (iEnd) => {
      if (runSt < 0) return;
      const frac = Math.min(1, (((runStart + iEnd) / 2) * STEP + t0 - t) / span);
      const sched = runSt > 0;
      const alpha = (sched ? 0.95 - 0.45 * frac : 0.55 - 0.42 * frac) * (dim ? 0.3 : 1) * (emph ? 1.4 : 1);
      strokeRun(pts, ST_COLOR[runSt], Math.min(alpha, 1), (sched ? 2.6 : 1.3) * ui.scale * (emph ? 1.3 : 1));
    };
    if (cur && cur[1] >= 0) runSt = o.st[Math.max(i0 - 1, 0)];
    for (let i = i0; i <= i1; i++) {
      const el = o.el[i];
      if (el < 0) { flush(i); pts = []; runSt = -1; continue; }
      const st = o.st[i];
      const [x, y] = proj(o.az[i], el);
      if (runSt !== st || (i - runStart) >= chunk) {
        if (runSt >= 0) { pts.push(x, y); flush(i); }
        const lx = pts.length >= 2 ? pts[pts.length - 2] : x, ly = pts.length >= 2 ? pts[pts.length - 1] : y;
        pts = runSt >= 0 ? [lx, ly] : []; runSt = st; runStart = i;
      }
      pts.push(x, y);
    }
    flush(i1);
    ctx.globalAlpha = 1;
  }

  // Tail: the last hour, brightening toward the dot.
  function drawTail(o, t, cur, color, dim) {
    const { t0 } = grid, iA = Math.ceil((t - TAIL - t0) / STEP), iB = Math.floor((t - t0) / STEP);
    const xs = [];
    for (let i = Math.max(iA, 0); i <= iB; i++) xs.push([o.az[i], o.el[i], (t0 + i * STEP - (t - TAIL)) / TAIL]);
    if (cur) xs.push([cur[0], cur[1], 1]);
    ctx.lineCap = 'round';
    for (let k = 1; k < xs.length; k++) {
      const a = xs[k - 1], b = xs[k];
      if (a[1] < 0 || b[1] < 0) continue;
      const [x1, y1] = proj(a[0], a[1]), [x2, y2] = proj(b[0], b[1]);
      ctx.globalAlpha = (0.1 + 0.75 * b[2]) * (dim ? 0.35 : 1);
      ctx.strokeStyle = color; ctx.lineWidth = (1.2 + 2.2 * b[2]) * ui.scale;
      ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
    }
    ctx.globalAlpha = 1; ctx.lineCap = 'butt';
  }

  function drawSunMoon(t) {
    const sun = azelAt('sun', t);
    if (sun && sun[1] >= 0) {
      const [x, y] = proj(sun[0], sun[1]), r = 13 * ui.scale;
      const g = ctx.createRadialGradient(x, y, r * 0.6, x, y, r * 2.6);
      g.addColorStop(0, 'rgba(255,233,168,0.55)'); g.addColorStop(1, 'rgba(255,233,168,0)');
      ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x, y, r * 2.6, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = '#fff3c4'; ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2); ctx.fill();
      label(x, y + r + 9 * ui.scale, 'Sun', '#f3e6b8', 11, 600, 'center');
    }
    const moon = azelAt('moon', t);
    if (moon && moon[1] >= 0) {
      const [x, y] = proj(moon[0], moon[1]), r = 11 * ui.scale;
      // Phase from the Sun-Earth-Moon angle (geocentric); lit side faces the Sun on the chart.
      const ms = trackFor('moon'), ss = trackFor('sun');
      const m = interp(ms, t).slice(), sn = interp(ss, t).slice();
      const elong = Math.acos(Math.max(-1, Math.min(1, (m[0] * sn[0] + m[1] * sn[1] + m[2] * sn[2]) / (Math.hypot(...m) * Math.hypot(...sn)))));
      const k = (1 - Math.cos(elong)) / 2;   // illuminated fraction
      const [sx, sy] = sun ? proj(sun[0], sun[1]) : [x + 1, y];  // direction to the Sun on the chart (works below the horizon too)
      const ang = Math.atan2(sy - y, sx - x);
      ctx.save(); ctx.translate(x, y); ctx.rotate(ang);
      ctx.fillStyle = '#3d4250'; ctx.beginPath(); ctx.arc(0, 0, r, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = '#e6e6e0'; ctx.beginPath();
      ctx.arc(0, 0, r, -Math.PI / 2, Math.PI / 2, false);                 // sunward half
      if (k >= 0.5) ctx.ellipse(0, 0, r * (2 * k - 1), r, 0, Math.PI / 2, 3 * Math.PI / 2, false);   // gibbous: bulge away
      else ctx.ellipse(0, 0, r * (1 - 2 * k), r, 0, Math.PI / 2, -Math.PI / 2, true);              // crescent: cut back
      ctx.fill();
      ctx.strokeStyle = 'rgba(230,230,224,0.6)'; ctx.lineWidth = 1; ctx.beginPath(); ctx.arc(0, 0, r, 0, Math.PI * 2); ctx.stroke();
      ctx.restore();
      return [moon[0], moon[1], r, Math.round(k * 100)];
    }
    return null;
  }

  // Celestial equator and ecliptic (J2000), drawn where they are above the horizon.
  const OBLIQUITY = 23.4393 * DEG;
  function drawGreatCircle(t, tilt, color, name, labelAt) {
    const pts = [], far = 1e12, q = [0, 0, 0];
    for (let k = 0; k <= 240; k++) {
      const lon = k / 240 * Math.PI * 2;
      const v = [Math.cos(lon) * far, Math.sin(lon) * Math.cos(tilt) * far, Math.sin(lon) * Math.sin(tilt) * far];
      azel(v, t, site, q);
      pts.push(q[1] >= 0 ? proj(q[0], q[1]) : null);
    }
    ctx.setLineDash([6 * ui.scale, 5 * ui.scale]); ctx.strokeStyle = color; ctx.lineWidth = 1.1 * ui.scale; ctx.globalAlpha = 0.75;
    ctx.beginPath(); let pen = false;
    for (const p of pts) { if (!p) { pen = false; continue; } if (pen) ctx.lineTo(p[0], p[1]); else { ctx.moveTo(p[0], p[1]); pen = true; } }
    ctx.stroke(); ctx.setLineDash([]); ctx.globalAlpha = 1;
    // label near the visible point closest to the chosen position along the arc (keeps it off the centre)
    const vis = pts.map((p, i) => (p ? [p, i] : null)).filter(Boolean);
    if (vis.length > 8) { const [p] = vis[Math.floor(vis.length * labelAt)]; label(p[0] + 4 * ui.scale, p[1] - 8 * ui.scale, name, color, 10, 400); }
  }

  function label(x, y, text, color, size = 11, weight = 400, align = 'left') {
    ctx.font = font(size, weight); ctx.textAlign = align; ctx.textBaseline = 'middle';
    ctx.lineWidth = 3 * ui.scale; ctx.strokeStyle = 'rgba(2,4,10,0.9)'; ctx.lineJoin = 'round';
    ctx.strokeText(text, x, y); ctx.fillStyle = color; ctx.fillText(text, x, y);
  }

  const dots = [];   // screen positions for picking: {o, x, y}
  function antennaText(on) {
    const d = [...new Set(on.map(([a]) => a.dss))].sort((p, q) => p - q);
    return d.length ? `DSS-${d.join('/')}` : '';
  }
  function render() {
    const t = clock.t;
    ctx.clearRect(0, 0, geo.w, geo.h);
    drawGrid(azelAt('sun', t));
    drawGreatCircle(t, 0, dayLevel > 0.5 ? '#cfeaf8' : '#6fa8c8', 'equator', 0.18);
    drawGreatCircle(t, OBLIQUITY, '#c8b46f', 'ecliptic', 0.82);
    const moon = drawSunMoon(t);
    // current position and state for every object
    const now = grid.objs.map((o) => {
      const cur = azelAt(o.key, t);
      const s = stateAt(o.acts, t);
      return { o, cur: cur ? [cur[0], cur[1], cur[2]] : null, s };
    });
    const selN = sel ? now.find((x) => x.o.key === sel) : null;
    for (const x of now) if (x !== selN) drawTrack(x.o, t, x.cur, !!sel, false);
    for (const x of now) if (x !== selN) drawTail(x.o, t, x.cur, x.s.code ? ST_COLOR[x.s.code] : REGION[x.o.region] || '#fff', !!sel);
    if (selN) { drawTrack(selN.o, t, selN.cur, false, true); drawTail(selN.o, t, selN.cur, '#ffffff', false); }
    // dots
    dots.length = 0;
    const vis = now.filter((x) => x.cur && x.cur[1] >= 0);
    for (const x of vis) {
      const [px, py] = proj(x.cur[0], x.cur[1]);
      x.px = px; x.py = py;
      const c = x.s.code ? ST_COLOR[x.s.code] : REGION[x.o.region] || '#ccc';
      ctx.globalAlpha = sel && x !== selN ? 0.45 : 1;
      ctx.fillStyle = c; ctx.beginPath(); ctx.arc(px, py, (x.s.code >= ST.track && x.s.code <= ST.up ? 5.5 : 4) * ui.scale, 0, Math.PI * 2); ctx.fill();
      ctx.globalAlpha = 1;
      dots.push(x);
    }
    for (const x of vis) {
      if (!x.s.code) continue;
      ctx.globalAlpha = sel && x !== selN ? 0.45 : 1;
      ctx.strokeStyle = ST_COLOR[x.s.code]; ctx.lineWidth = 1.6 * ui.scale;
      ctx.beginPath(); ctx.arc(x.px, x.py, 9 * ui.scale, 0, Math.PI * 2); ctx.stroke();
      ctx.globalAlpha = 1;
    }
    if (selN && selN.cur && selN.cur[1] >= 0) {
      ctx.strokeStyle = '#fff'; ctx.lineWidth = 1.5 * ui.scale;
      ctx.beginPath(); ctx.arc(selN.px, selN.py, 11 * ui.scale, 0, Math.PI * 2); ctx.stroke();
    }
    // labels: spacecraft that overlap on screen share one label (e.g. the Mars group)
    const order = [...vis].sort((a, b) => (b.s.code > 0) - (a.s.code > 0) || b.cur[1] - a.cur[1]);
    const clusters = [];
    for (const x of order) {
      const cl = clusters.find((k) => Math.hypot(k.x - x.px, k.y - x.py) < 14 * ui.scale);
      if (cl) cl.items.push(x); else clusters.push({ x: x.px, y: x.py, items: [x] });
    }
    const placed = [];   // label boxes already drawn; a label that would overlap one moves down a line
    ctx.font = font(11, 600);
    const lh = 16 * ui.scale;
    for (const cl of clusters) {
      const act = cl.items.filter((x) => x.s.code), rest = cl.items.filter((x) => !x.s.code);
      const lead = act.length ? act : rest.slice(0, 1);
      const names = lead.map((x) => (x.s.code ? `${x.o.key} ${antennaText(x.s.on)}` : x.o.key));
      const more = cl.items.length - lead.length;
      const text = names.join(' · ') + (more ? `  +${more}` : '');
      const isSel = cl.items.some((x) => x.o.key === sel);
      const col = act.length ? '#ffffff' : isSel ? '#ffffff' : '#aab6cc';
      const lx = cl.x + 9 * ui.scale, w = ctx.measureText(text).width;
      let ly = cl.y - 8 * ui.scale;
      for (let k = 0; k < 4 && placed.some((b) => lx - 6 * ui.scale < b[0] + b[2] + 6 * ui.scale && b[0] - 6 * ui.scale < lx + w + 6 * ui.scale && Math.abs(ly - b[1]) < lh + 2 * ui.scale); k++) ly += lh + 2 * ui.scale;
      placed.push([lx, ly, w]);
      if (act.length) {   // boxed label for spacecraft in a pass here, outlined in the pass colour
        const code = act.reduce((m, x) => (RANK[x.s.code] > RANK[m] ? x.s.code : m), 0);
        const px = 5 * ui.scale, h = lh + 2 * ui.scale;
        ctx.globalAlpha = sel && !isSel ? 0.45 : 1;
        ctx.fillStyle = 'rgba(6,12,24,0.88)'; ctx.strokeStyle = ST_COLOR[code]; ctx.lineWidth = 1.5 * ui.scale;
        ctx.beginPath();
        if (ctx.roundRect) ctx.roundRect(lx - px, ly - h / 2, w + 2 * px, h, 3 * ui.scale); else ctx.rect(lx - px, ly - h / 2, w + 2 * px, h);
        ctx.fill(); ctx.stroke(); ctx.globalAlpha = 1;
      }
      label(lx, ly, text, sel && !isSel ? 'rgba(170,182,204,0.55)' : col, 11, act.length ? 600 : 400);
      ctx.font = font(11, 600);
    }
    if (moon) { const [x, y] = proj(moon[0], moon[1]); label(x, y + moon[2] + 9 * ui.scale, `Moon ${moon[3]}%`, '#d8d8d2', 11, 600, 'center'); }
    canvas.setAttribute('aria-label', `Sky chart for ${site.name}: ${vis.length} spacecraft above the horizon, ${vis.filter((x) => x.s.code).length} scheduled here now`);
    return now;
  }

  // ------------------------------------------------------------ panel: list and card
  const esc = (x) => String(x).replace(/[&<>"]/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[ch]));
  const pad = (n) => String(n).padStart(2, '0');
  const fmtDate = (t) => { const d = new Date(t * 1000); return `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())}`; };
  const fmtTime = (t) => { const d = new Date(t * 1000); return `${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}:${pad(d.getUTCSeconds())}`; };
  const hm = (t) => `${fmtDate(t).slice(5)} ${fmtTime(t).slice(0, 5)}`;
  function rel(dt) {
    const m = Math.round(Math.abs(dt) / 60);
    const s = m < 60 ? `${m} min` : m < 2880 ? `${Math.floor(m / 60)} h ${pad(m % 60)} min` : `${(m / 1440).toFixed(1)} d`;
    return dt >= 0 ? `in ${s}` : `${s} ago`;
  }
  function fmtRange(km) { return km < 1e6 ? `${Math.round(km).toLocaleString('en-US')} km` : km < 1.496e7 ? `${(km / 1e6).toFixed(2)} million km` : `${(km / 1.496e8).toFixed(3)} AU`; }
  function fmtLight(s) { return s < 120 ? `${s.toFixed(s < 10 ? 2 : 1)} s` : s < 7200 ? `${(s / 60).toFixed(1)} min` : `${(s / 3600).toFixed(2)} h`; }
  function localTime(key, t) {
    const z = COMPLEX_TZ[key];
    if (!z) return '';
    try {
      const d = new Date(t * 1000);
      const p = Object.fromEntries(new Intl.DateTimeFormat('en-US', { timeZone: z[0], weekday: 'short', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(d).map((x) => [x.type, x.value]));
      const tz = new Intl.DateTimeFormat(z[1], { timeZone: z[0], timeZoneName: 'short' }).formatToParts(d).find((x) => x.type === 'timeZoneName')?.value || '';
      return `${p.weekday} ${p.month} ${p.day} ${p.hour}:${p.minute} ${tz}`;
    } catch (e) { return ''; }
  }
  // Next horizon crossings after t, from the precomputed grid.
  function riseSet(o, t) {
    const { t0, n } = grid; let rise = null, set = null;
    for (let i = Math.max(Math.ceil((t - t0) / STEP), 1); i < n && (rise === null || set === null); i++) {
      const a = o.el[i - 1], b = o.el[i];
      if (a < -90 || b < -90) continue;
      const tc = t0 + (i - 1 + a / (a - b)) * STEP;
      if (a < 0 && b >= 0 && rise === null) rise = tc;
      if (a >= 0 && b < 0 && set === null) set = tc;
    }
    return { rise, set };
  }

  let listHtml = '', cardHtml = '', panelAt = 0;
  function updatePanel(now, force) {
    const ms = performance.now();
    if (!force && ms - panelAt < 400) return;
    panelAt = ms;
    const vis = now.filter((x) => x.cur && x.cur[1] >= 0).sort((a, b) => b.cur[1] - a.cur[1]);
    $('count').textContent = `(${vis.length})`;
    let h = '<div class="row hd"><span>S/C</span><span>ANTENNA</span><span class="n">AZ</span><span class="n">EL</span></div>';
    for (const x of vis) {
      const st = x.s.code ? `${antennaText(x.s.on)} ${ST_NAME[x.s.code]}` : '';
      h += `<div class="row ${ST_CLASS[x.s.code]}${x.o.key === sel ? ' sel' : ''}" data-key="${esc(x.o.key)}" role="button" tabindex="0"><span class="k">${esc(x.o.key)}</span><span class="st">${esc(st)}</span><span class="n">${Math.round(x.cur[0])}°</span><span class="n">${Math.round(x.cur[1])}°</span></div>`;
    }
    if (h !== listHtml) { listHtml = h; $('list').innerHTML = h; }
    // card for the selected object
    const card = $('card');
    const x = sel ? now.find((y) => y.o.key === sel) : null;
    if (!x) { card.hidden = true; cardHtml = ''; return; }
    const t = clock.t, o = x.o;
    let c = `<button class="close" aria-label="Close">×</button><h2>${esc(o.name)}</h2><div class="sub">${esc(o.key)}${o.alias ? ` · position: ${esc(ephem.bodies[o.alias]?.name || o.alias)}` : ''}</div>`;
    if (x.cur) {
      c += `az ${Math.round(x.cur[0])}° · el ${Math.round(x.cur[1])}°<br>range ${fmtRange(x.cur[2])} · ${fmtLight(x.cur[2] / C_KM_S)}<br>`;
      const rs = riseSet(o, t);
      if (x.cur[1] >= 0) c += rs.set ? `sets ${hm(rs.set)} (${rel(rs.set - t)})<br>` : 'above the horizon through the data window<br>';
      else c += rs.rise ? `rises ${hm(rs.rise)} (${rel(rs.rise - t)})<br>` : 'below the horizon through the data window<br>';
    }
    if (x.s.code) for (const [a, code] of x.s.on) c += `<span class="${ST_CLASS[code]}">DSS-${a.dss} ${ST_NAME[code]}</span> · ${esc(a.activity)}<br>BOT ${hm(a.t[1])}<br>EOT ${hm(a.t[2])} (${rel(a.t[2] - t)})<br>`;
    else if (o.acts) {
      const nx = o.acts.find((a) => a.t[0] > t);
      c += nx ? `next here: DSS-${nx.dss} BOT ${hm(nx.t[1])} (${rel(nx.t[1] - t)})` : 'no more passes here in the schedule';
    }
    if (c !== cardHtml) { cardHtml = c; card.innerHTML = c; }
    card.hidden = false;
  }
  function select(key) { sel = key && key !== sel ? key : null; dirty = true; panelAt = 0; }
  $('list').addEventListener('click', (e) => { const r = e.target.closest('[data-key]'); if (r) select(r.dataset.key); });
  $('list').addEventListener('keydown', (e) => { const r = e.target.closest('[data-key]'); if (r && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); select(r.dataset.key); } });
  $('card').addEventListener('click', (e) => { if (e.target.classList.contains('close')) { sel = null; dirty = true; panelAt = 0; } });
  canvas.addEventListener('click', (e) => {
    const r = canvas.getBoundingClientRect(), mx = e.clientX - r.left, my = e.clientY - r.top;
    let best = null, bd = (16 * ui.scale) ** 2;
    for (const x of dots) { const d = (x.px - mx) ** 2 + (x.py - my) ** 2; if (d < bd) { bd = d; best = x; } }
    select(best ? best.o.key : null);
  });

  // ------------------------------------------------------------ site, span, scale
  function setSite(key, lat, lon, remember = true) {
    if (COMPLEX_LABEL[key]) {
      const c = schedule.complexes[key];
      site = makeSite(key, COMPLEX_LABEL[key], c.lat, c.lon, 0.9);
    } else {
      site = makeSite('CUSTOM', `${(+lat).toFixed(3)}°, ${(+lon).toFixed(3)}°`, +lat, +lon, 0);
    }
    document.querySelectorAll('#sites [data-site]').forEach((b) => b.classList.toggle('on', b.dataset.site === site.key));
    $('custom').classList.toggle('on', site.key === 'CUSTOM');
    if (remember) {
      if (site.key === 'CUSTOM') { params.delete('site'); params.set('lat', site.lat.toFixed(4)); params.set('lon', site.lon.toFixed(4)); }
      else { params.set('site', site.key); params.delete('lat'); params.delete('lon'); }
      history.replaceState(null, '', `?${params}`);
    }
    buildGrid();
    panelAt = 0;
  }
  document.querySelectorAll('#sites [data-site]').forEach((b) => b.addEventListener('click', () => { $('customform').hidden = true; $('custom').setAttribute('aria-expanded', 'false'); setSite(b.dataset.site); layout(); }));
  $('custom').addEventListener('click', () => {
    const f = $('customform'); f.hidden = !f.hidden; $('custom').setAttribute('aria-expanded', String(!f.hidden));
    if (!f.hidden && site) { $('lat').value = site.lat.toFixed(4); $('lon').value = site.lon.toFixed(4); $('lat').focus(); }
    layout();
  });
  $('customform').addEventListener('submit', (e) => {
    e.preventDefault();
    const lat = parseFloat($('lat').value), lon = parseFloat($('lon').value);
    if (!(Math.abs(lat) <= 90) || !(Math.abs(lon) <= 180)) { $('customerr').textContent = 'Enter latitude −90…90 and longitude −180…180'; return; }
    $('customerr').textContent = '';
    setSite('CUSTOM', lat, lon);
  });
  ['lat', 'lon'].forEach((id) => $(id).addEventListener('input', () => { $('customerr').textContent = ''; }));
  $('locate').addEventListener('click', () => {
    if (!navigator.geolocation) { $('customerr').textContent = 'Location is not available in this browser'; return; }
    $('customerr').textContent = 'Locating…';
    navigator.geolocation.getCurrentPosition((p) => {
      $('lat').value = p.coords.latitude.toFixed(4); $('lon').value = p.coords.longitude.toFixed(4); $('customerr').textContent = '';
      setSite('CUSTOM', p.coords.latitude, p.coords.longitude);
    }, (err) => { $('customerr').textContent = `Location unavailable: ${err.message}`; }, { timeout: 15000 });
  });
  function setSpan(s, remember = true) {
    span = s;
    document.querySelectorAll('#spans [data-span]').forEach((b) => b.classList.toggle('on', +b.dataset.span === span));
    if (remember) { params.set('span', Object.keys(SPANS).find((k) => SPANS[k] === span && k !== '0' && k !== '24h') || String(span)); history.replaceState(null, '', `?${params}`); }
    dirty = true;
  }
  document.querySelectorAll('#spans [data-span]').forEach((b) => b.addEventListener('click', () => setSpan(+b.dataset.span)));
  function setScale(s, remember = true) {
    ui.scale = Math.min(3, Math.max(0.75, +s || 1));
    document.documentElement.style.setProperty('--ui', String(ui.scale));
    $('scale').textContent = ui.scale === 1 ? 'Aa' : `Aa ${Math.round(ui.scale * 100)}%`;
    $('scale').classList.toggle('on', ui.scale !== 1);
    if (remember) try { localStorage.setItem('dsnsim.sky.scale', String(ui.scale)); } catch (e) { /* storage unavailable */ }
    requestAnimationFrame(layout);
  }
  function stepScale(dir) {
    const i = UI_STEPS.findIndex((v) => v >= ui.scale - 1e-6);
    if (dir > 0) setScale(i < 0 || i >= UI_STEPS.length - 1 ? UI_STEPS[0] : UI_STEPS[UI_STEPS[i] > ui.scale + 1e-6 ? i : i + 1]);
    else setScale(UI_STEPS[Math.max((i < 0 ? UI_STEPS.length : i) - 1, 0)]);
  }
  $('scale').addEventListener('click', () => stepScale(1));

  // ------------------------------------------------------------ time controls
  const wallNow = () => Date.now() / 1000;
  const setTime = (t) => { clock.t = Math.min(tMax, Math.max(tMin, t)); dirty = true; };
  function syncButtons() {
    document.querySelectorAll('.rate').forEach((b) => b.classList.toggle('on', +b.dataset.rate === clock.rate));
    $('play').textContent = clock.playing ? '❚❚' : '▶';
    $('rev').classList.toggle('on', clock.dir < 0);
    $('now').classList.toggle('on', clock.live);
  }
  function goLive() {
    const w = wallNow();
    if (w < tMin || w > tMax) return;
    Object.assign(clock, { live: true, rate: 1, dir: 1, playing: true }); setTime(w); syncButtons();
  }
  document.querySelectorAll('.rate').forEach((b) => b.addEventListener('click', () => { clock.rate = +b.dataset.rate; clock.live = false; clock.playing = true; syncButtons(); }));
  $('play').addEventListener('click', () => { clock.playing = !clock.playing; clock.live = false; syncButtons(); });
  $('rev').addEventListener('click', () => { clock.dir = -clock.dir; clock.live = false; clock.playing = true; if (clock.rate === 1) clock.rate = 60; syncButtons(); });
  $('now').addEventListener('click', goLive);
  const slider = $('slider');
  let scrubbing = false;
  slider.addEventListener('pointerdown', () => { scrubbing = true; });
  addEventListener('pointerup', () => { scrubbing = false; });
  slider.addEventListener('change', () => { scrubbing = false; slider.blur(); });
  slider.addEventListener('input', () => { clock.live = false; setTime(tMin + (slider.value / 1000) * (tMax - tMin)); syncButtons(); });

  // Full screen, keep-awake (full screen or ?kiosk), keys
  function toggleFs() { document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen(); }
  $('fs').addEventListener('click', toggleFs);
  if (!document.fullscreenEnabled) document.body.classList.add('no-fs');
  const KIOSK = params.has('kiosk');
  const wake = { lock: null, pending: false };
  async function syncWakeLock() {
    const want = (KIOSK || !!document.fullscreenElement) && document.visibilityState === 'visible';
    if (!('wakeLock' in navigator)) return;
    if (want && !wake.lock && !wake.pending) {
      wake.pending = true;
      try { wake.lock = await navigator.wakeLock.request('screen'); wake.lock.addEventListener('release', () => { wake.lock = null; }); } catch (e) { /* retried on the next event */ }
      wake.pending = false;
    } else if (!want && wake.lock) { const l = wake.lock; wake.lock = null; l.release().catch(() => {}); }
  }
  document.addEventListener('fullscreenchange', syncWakeLock);
  document.addEventListener('visibilitychange', syncWakeLock);
  addEventListener('pointerdown', syncWakeLock);
  addEventListener('keydown', syncWakeLock);
  addEventListener('keydown', (e) => {
    if (e.target.tagName === 'INPUT' && e.key !== ' ') return;
    const k = e.key.toLowerCase();
    if (k === ' ') { e.preventDefault(); $('play').click(); }
    else if (k === 'n') goLive();
    else if (k === 'f') toggleFs();
    else if (k === 'escape') { sel = null; dirty = true; panelAt = 0; }
    else if (k === '+' || k === '=') stepScale(1);
    else if (k === '-' || k === '_') stepScale(-1);
  });
  addEventListener('resize', layout);
  if (window.ResizeObserver) new ResizeObserver(layout).observe($('chartwrap'));

  // ------------------------------------------------------------ data and main loop
  async function loadData() {
    const get = async (f) => { const r = await fetch(`data/${f}?_=${Date.now()}`); if (!r.ok) throw new Error(`${f}: HTTP ${r.status}`); return r.json(); };
    [schedule, ephem] = await Promise.all([get('schedule.json'), get('ephem.json')]);
    generated = Date.parse(schedule.generated) / 1000;
    tMin = generated - BACK_S; tMax = generated + FWD_S;
    $('tmin').textContent = `${fmtDate(tMin).slice(5)} ${fmtTime(tMin).slice(0, 5)}`;
    $('tmax').textContent = `${fmtDate(tMax).slice(5)} ${fmtTime(tMax).slice(0, 5)}`;
    if (site) buildGrid();
  }

  let last = performance.now(), lastReload = performance.now(), lastSecond = -1, now = [];
  function frame(ms) {
    requestAnimationFrame(frame);
    const dt = Math.min((ms - last) / 1000, 0.25); last = ms;
    if (clock.live) { const w = wallNow(); if (w > tMax || w < tMin) clock.live = false; clock.t = Math.min(tMax, Math.max(tMin, w)); }
    else if (clock.playing) {
      setTime(clock.t + dt * clock.rate * clock.dir);
      if (clock.t <= tMin || clock.t >= tMax) {
        if (clock.rate > 1) { const w = wallNow(); setTime(w > tMin && w < tMax ? w : generated); }
        else { clock.playing = false; syncButtons(); }
      }
    }
    const sec = Math.floor(clock.t);
    if (sec !== lastSecond) { lastSecond = sec; dirty = true; }
    if (dirty && grid) { dirty = false; now = render(); updatePanel(now, false); }
    $('time').textContent = fmtTime(clock.t);
    $('date').textContent = fmtDate(clock.t);
    $('live').classList.toggle('on', clock.live);
    $('sitename').textContent = site ? `${site.name}${COMPLEX_LABEL[site.key] ? ' · ' + localTime(site.key, clock.t) : ''}` : '';
    if (!scrubbing) slider.value = Math.round((clock.t - tMin) / (tMax - tMin) * 1000);
    const w = wallNow(), tick = $('nowtick');
    tick.style.display = w >= tMin && w <= tMax ? '' : 'none';
    tick.style.left = `${(w - tMin) / (tMax - tMin) * 100}%`;
    const age = (w - generated) / 3600;
    const ageTxt = age < 1 ? `${Math.max(Math.round(age * 60), 0)} min` : age < 48 ? `${age.toFixed(0)} h` : `${(age / 24).toFixed(0)} days`;
    const st = `Schedule and trajectories as of ${fmtDate(generated)} ${fmtTime(generated).slice(0, 5)} UTC (${ageTxt} ago)${wake.lock ? ' · screen kept awake' : ''}${age > 12 ? ` <span class="warn">— data is ${ageTxt} old</span>` : ''}`;
    if ($('status').innerHTML !== st) $('status').innerHTML = st;
    if (ms - lastReload > 5 * 60 * 1000) { lastReload = ms; loadData().catch(() => {}); }
  }

  loadData().then(() => {
    let saved = null;
    try { saved = localStorage.getItem('dsnsim.sky.scale'); } catch (e) { /* storage unavailable */ }
    if (params.has('scale')) setScale(params.get('scale'), false); else if (saved) setScale(saved, false);
    const sp = (params.get('span') || '12h').toLowerCase();
    setSpan(sp in SPANS ? SPANS[sp] : Math.max(0, Math.min(604800, +sp || 43200)), false);
    if (params.has('lat') && params.has('lon') && !params.has('site')) setSite('CUSTOM', params.get('lat'), params.get('lon'), false);
    else setSite(COMPLEX_LABEL[(params.get('site') || '').toUpperCase()] ? params.get('site').toUpperCase() : 'GDSCC', null, null, false);
    if (params.get('t')) { clock.live = false; setTime(Date.parse(params.get('t')) / 1000); if (params.has('rate')) clock.rate = +params.get('rate'); }
    else if (wallNow() >= tMin && wallNow() <= tMax) goLive();
    else { clock.live = false; setTime(generated); }
    syncButtons(); layout(); syncWakeLock();
    window.__sky = { clock, grid: () => grid, site: () => site, select, setSpan, azelAt, azel, makeSite, now: () => now };
    requestAnimationFrame(frame);
  }).catch((err) => {
    const el = $('error'); el.hidden = false;
    el.textContent = `Could not load data.\n\n${err.message}\n\nRun:  python -m dsnsim.build --out site/data\nthen serve the site folder:  python -m dsnsim.serve`;
  });
})();
