// Draws the story on a 1080x1920 canvas. Every scene is a pure function of time.
export const W = 1080, H = 1920;
const MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");
const WEEKDAYS = "Sundays Mondays Tuesdays Wednesdays Thursdays Fridays Saturdays".split(" ");
const INK = "#fffaf0", BLACK = "#120c1e", LIME = "#c8ff50", PINK = "#ff5caa", ORANGE = "#ff763c", BLUE = "#5ab4ff", VIOLET = "#966eff", YELLOW = "#ffd646";
const COLORS = [LIME, BLUE, PINK, ORANGE, VIOLET];

export async function loadFonts() {
  for (const [family, file] of [["WDisplay", "display"], ["WBold", "bold"], ["WMedium", "medium"]]) {
    const face = new FontFace(family, `url(fonts/${file}.ttf)`);
    document.fonts.add(await face.load());
  }
}

const clamp = (v) => Math.max(0, Math.min(1, v));
const ease = (v) => 1 - (1 - clamp(v)) ** 3;
const pop = (v) => { const x = clamp(v) - 1; return 1 + 2.7 * x ** 3 + 1.7 * x ** 2; };
const num = (n) => n.toLocaleString("en-US");

function say(c, s, y, size, { color = INK, font = "WDisplay", x = W / 2, at = 1, width = 960, scale = 1, align = "center" } = {}) {
  const a = ease(at);
  if (a <= 0 || scale <= 0.02) return;
  c.save();
  c.font = `${size}px ${font}`;
  const long = c.measureText(s).width;
  c.font = `${size * scale * Math.min(1, width / long)}px ${font}`;
  c.globalAlpha *= a;
  c.fillStyle = color;
  c.textAlign = align;
  c.textBaseline = "middle";
  c.fillText(s, x, y + 60 * (1 - a));
  c.restore();
}

function box(c, x, y, w, h, r, color) {
  if (w <= 0 || h <= 0) return;
  c.fillStyle = color;
  c.beginPath();
  c.roundRect(x, y, w, h, Math.min(r, w / 2, h / 2));
  c.fill();
}

function dot(c, x, y, r, color) {
  if (r <= 0) return;
  c.fillStyle = color;
  c.beginPath();
  c.arc(x, y, r, 0, 7);
  c.fill();
}

function background(c, t, [base, a, b]) {
  c.fillStyle = base;
  c.fillRect(0, 0, W, H);
  for (const [color, x, y, r, speed] of [[a, 160, 320, 950, 0.7], [b, 940, 1640, 1100, -0.5]]) {
    const cx = x + 170 * Math.sin(t * speed * 2), cy = y + 170 * Math.cos(t * speed * 1.6);
    const g = c.createRadialGradient(cx, cy, 0, cx, cy, r);
    g.addColorStop(0, color);
    g.addColorStop(1, color + "00");
    c.fillStyle = g;
    c.fillRect(0, 0, W, H);
  }
}

function confetti(c, t, x, y) {
  if (t <= 0) return;
  let seed = 7;
  const rnd = () => (seed = (seed * 48271) % 2147483647) / 2147483647;
  for (let i = 0; i < 110; i++) {
    const angle = rnd() * 6.283, speed = 250 + rnd() * 850, size = 10 + rnd() * 12, spin = (rnd() - 0.5) * 18;
    c.save();
    c.translate(x + Math.cos(angle) * speed * t, y + Math.sin(angle) * speed * t * 0.8 + 620 * t * t);
    c.rotate(spin * t);
    box(c, -size, -size / 2, size * 2, size, 3, [LIME, PINK, ORANGE, BLUE, YELLOW, INK][i % 6]);
    c.restore();
  }
}

function hook(c, t, d) {
  background(c, t, ["#260c50", "#966eff", "#ff5caa"]);
  say(c, String(d.year), 760, 430, { color: LIME, scale: pop(t / 0.8) });
  say(c, d.name, 1100, 110, { at: (t - 0.6) / 0.5 });
  say(c, d.born ? "was born this year." : "had a year.", 1260, 70, { font: "WBold", at: (t - 1) / 0.5 });
  if (d.firstMessage) {
    say(c, "First commit of the year:", 1560, 40, { font: "WMedium", at: (t - 1.4) / 0.5 });
    say(c, `“${d.firstMessage.slice(0, 60)}”`, 1640, 52, { font: "WBold", color: YELLOW, at: (t - 1.6) / 0.5 });
  }
}

function calendar(c, t, d) {
  background(c, t, ["#06282c", "#0a7864", "#1e3c8c"]);
  say(c, "The days", 230, 100, { at: t / 0.5 });
  say(c, "it moved", 345, 90, { color: LIME, at: (t - 0.15) / 0.5 });
  const most = Math.max(...Object.values(d.days));
  let n = 0;
  for (let m = 0; m < 12; m++) {
    const ox = 100 + (m % 3) * 312, oy = 490 + Math.floor(m / 3) * 290;
    say(c, MONTHS[m], oy, 34, { font: "WBold", x: ox, align: "left" });
    const first = (new Date(Date.UTC(d.year, m, 1)).getUTCDay() + 6) % 7;
    const length = new Date(Date.UTC(d.year, m + 1, 0)).getUTCDate();
    for (let day = 1; day <= length; day++) {
      const k = first + day - 1, v = d.days[`${d.year}-${String(m + 1).padStart(2, "0")}-${String(day).padStart(2, "0")}`] || 0;
      const r = 17 * pop((t - 0.4 - ++n * 0.006) / 0.3);
      if (r <= 0) continue;
      const cx = ox + (k % 7) * 42 + 17, cy = oy + 55 + Math.floor(k / 7) * 37 + 17;
      c.globalAlpha = v ? 0.35 + 0.65 * Math.sqrt(v / most) : 1;
      box(c, cx - r, cy - r, r * 2, r * 2, 8, v ? LIME : "#184246");
      c.globalAlpha = 1;
    }
  }
  say(c, `${Math.round(d.active * ease((t - 0.4) / 2.4))} ${d.active === 1 ? "active day" : "active days"}`, 1720, 100, { color: LIME, at: (t - 0.4) / 0.5 });
  say(c, `longest streak: ${d.streak} ${d.streak === 1 ? "day" : "days"}`, 1830, 48, { font: "WMedium", at: (t - 2.2) / 0.5 });
}

function total(c, t, d) {
  background(c, t, ["#ff6432", "#ff3c8c", "#ffbe28"]);
  c.strokeStyle = BLACK;
  for (let i = 0; i < 3; i++) {
    const start = (t * (50 - i * 30) + i * 100) * Math.PI / 180;
    c.lineWidth = 16 - i * 4;
    c.beginPath();
    c.arc(W / 2, 860, 300 + i * 75, start, start + 4.4 * ease(t / 1.2));
    c.stroke();
  }
  say(c, d.truncated ? "At least" : "In total,", 300, 80, { color: BLACK, font: "WBold", at: t / 0.5 });
  say(c, num(Math.round(d.total * ease((t - 0.2) / 1.6))), 860, 300, { color: BLACK, width: 520 });
  say(c, d.total === 1 ? "commit" : "commits", 1400, 120, { color: BLACK, at: (t - 0.6) / 0.5 });
  if (d.profile) say(c, `across ${num(d.repos.length)} ${d.repos.length === 1 ? "repo" : "repos"}`, 1530, 54, { color: BLACK, font: "WBold", at: (t - 0.9) / 0.5 });
  if (d.prs) say(c, `${num(d.prs)} pull ${d.prs === 1 ? "request" : "requests"} merged`, d.profile ? 1610 : 1540, 60, { color: BLACK, font: "WBold", at: (t - 1.2) / 0.5 });
  if (d.claude) {
    const low = d.profile ? 50 : 0;
    if (t > 1.9) box(c, 90, 1640 + low, 900, 130, 65, BLACK);
    say(c, `${num(d.claude)} co-authored with Claude`, 1707 + low, 48, { color: LIME, font: "WBold", width: 820, at: (t - 1.9) / 0.5 });
  }
  confetti(c, t - 1.8, W / 2, 860);
}

function monthly(c, t, d) {
  background(c, t, ["#14103c", "#3c28aa", "#006ea0"]);
  say(c, "Month", 270, 130, { at: t / 0.5 });
  say(c, "by month", 400, 100, { color: BLUE, at: (t - 0.15) / 0.5 });
  const most = Math.max(...d.months);
  d.months.forEach((v, i) => {
    const y = 560 + i * 98, g = pop((t - 0.4 - i * 0.09) / 0.7), best = i === d.peak;
    say(c, MONTHS[i], y + 32, 40, { font: "WBold", x: 110, align: "left" });
    if (g <= 0) return;
    const length = v ? Math.max(12, 620 * v / most * g) : 0;
    box(c, 220, y, length, 64, 32, best ? LIME : VIOLET);
    say(c, num(Math.round(v * clamp(g))), y + 32, 40, { font: "WBold", x: 245 + length, align: "left", color: best ? LIME : INK });
  });
  say(c, `${MONTHS[d.peak]} went hard.`, 1790, 76, { color: LIME, at: (t - 2.1) / 0.5 });
}

function people(c, t, d) {
  background(c, t, ["#0a2c1e", "#148250", "#786414"]);
  const list = d.profile ? d.repos : d.people;
  say(c, num(Math.round(list.length * ease(t / 1.2))), 330, 260, { color: LIME, at: t / 0.4 });
  const title = d.profile ? (list.length === 1 ? "repo you shipped to" : "repos you shipped to") : list.length === 1 ? "person built it" : "people built it";
  say(c, title, 520, 72, { at: (t - 0.2) / 0.5 });
  const most = list[0]?.[1] || 1;
  list.slice(0, 5).forEach(([who, n], i) => {
    const a = (t - 0.7 - i * 0.22) / 0.5, x = 80 + 500 * (1 - ease(a)), y = 680 + i * 205;
    if (a <= 0) return;
    box(c, x, y, 920, 175, 40, "#0e201c");
    say(c, who, y + 60, 56, { x: x + 45, align: "left", width: 560 });
    say(c, `${num(n)} ${n === 1 ? "commit" : "commits"}`, y + 60, 36, { font: "WBold", color: LIME, x: x + 875, align: "right" });
    box(c, x + 45, y + 115, 830, 24, 12, "#2d5044");
    box(c, x + 45, y + 115, 830 * n / most * ease((t - 1 - i * 0.22) / 0.8), 24, 12, COLORS[i]);
  });
  if (d.stars || d.forks) say(c, `${num(d.stars)} ${d.stars === 1 ? "star" : "stars"} · ${num(d.forks)} ${d.forks === 1 ? "fork" : "forks"}, all time`, 1800, 46, { font: "WBold", color: YELLOW, at: (t - 1.8) / 0.5 });
}

function languages(c, t, d) {
  background(c, t, ["#081838", "#145aa0", "#6e2896"]);
  say(c, "What it's", 230, 100, { at: t / 0.5 });
  say(c, "written in", 345, 100, { color: BLUE, at: (t - 0.15) / 0.5 });
  const list = d.languages.slice(0, 4), whole = d.languages.reduce((s, l) => s + l[1], 0);
  const rest = whole - list.reduce((s, l) => s + l[1], 0);
  if (rest) list.push(["Other", rest]);
  let angle = -Math.PI / 2;
  const limit = angle + 2 * Math.PI * ease((t - 0.3) / 1.4);
  c.lineWidth = 130;
  list.forEach(([, n], i) => {
    const end = angle + 2 * Math.PI * n / whole;
    if (Math.min(end, limit) > angle) {
      c.strokeStyle = COLORS[i];
      c.beginPath();
      c.arc(W / 2, 800, 270, angle, Math.min(end, limit));
      c.stroke();
    }
    angle = end;
  });
  say(c, `${Math.round(100 * list[0][1] / whole)}%`, 800, 140, { at: (t - 1) / 0.5, width: 320 });
  list.forEach(([name, n], i) => {
    const at = (t - 0.9 - i * 0.12) / 0.4, y = 1280 + i * 100;
    if (at <= 0) return;
    dot(c, 250, y, 24, COLORS[i]);
    say(c, name, y, 56, { font: "WBold", x: 310, align: "left", width: 440, at });
    say(c, `${Math.max(1, Math.round(100 * n / whole))}%`, y, 48, { font: "WMedium", x: 860, align: "right", at });
  });
}

function records(c, t, d) {
  background(c, t, ["#46180a", "#c8501e", "#78145a"]);
  say(c, "For the", 260, 100, { at: t / 0.5 });
  say(c, "record", 390, 150, { color: YELLOW, at: (t - 0.15) / 0.5 });
  const [day, n] = d.biggest;
  const rows = [
    [`${MONTHS[Number(day.slice(5, 7)) - 1]} ${Number(day.slice(8))}`, `biggest day, ${n} ${n === 1 ? "commit" : "commits"}`],
    [WEEKDAYS[d.weekday], "favorite day to ship"],
    [`${d.weekend}%`, "of commits landed on weekends"],
    [`${d.streak}`, d.streak === 1 ? "day in the longest streak" : "days in the longest streak"],
  ];
  rows.forEach(([value, label], i) => {
    const y = 660 + i * 290, at = (t - 0.5 - i * 0.3) / 0.5;
    say(c, value, y, 140, { color: COLORS[i], at });
    say(c, label, y + 110, 46, { font: "WMedium", at });
  });
}

function reveal(c, t, d) {
  background(c, t, [BLACK, "#5a1ea0", "#aa285a"]);
  if (t > 1.4) {
    const g = ease((t - 1.4) / 0.6);
    c.fillStyle = "#5c289688";
    for (let i = 0; i < 24; i++) {
      const a = i * Math.PI / 12 + t * 0.35;
      c.beginPath();
      c.moveTo(W / 2, 960);
      c.arc(W / 2, 960, 1500 * g, a, a + 0.11);
      c.fill();
    }
    dot(c, W / 2, 960, 490 * g, BLACK);
  }
  say(c, "So this year was", 340, 76, { font: "WBold", at: t / 0.5 });
  if (t <= 1.4) return say(c, ".".repeat(1 + Math.floor(t * 4) % 3), 930, 200, { color: LIME });
  const words = d.kind[0].split(" ");
  words.forEach((w, i) => say(c, w, 960 - 90 * (words.length - 1) + i * 185, 190, { color: LIME, width: 800, scale: pop((t - 1.4 - i * 0.15) / 0.6) }));
  say(c, d.kind[1], 1580, 58, { font: "WMedium", at: (t - 2.2) / 0.5 });
  confetti(c, t - 1.45, W / 2, 900);
}

function card(c, t, d) {
  background(c, t, ["#240e4a", "#6e32c8", "#dc3c82"]);
  say(c, d.name, 200, 120, { at: t / 0.4 });
  say(c, `${d.year} wrapped`, 320, 56, { font: "WMedium", at: (t - 0.1) / 0.4 });
  say(c, d.kind[0], 460, 100, { color: LIME, at: (t - 0.2) / 0.4 });
  const tiles = [
    [num(d.total) + (d.truncated ? "+" : ""), "commits", LIME], [num(d.active), d.active === 1 ? "active day" : "active days", BLUE],
    [String(d.streak), "day streak", ORANGE], [MONTHS[d.peak], "busiest month", YELLOW],
    d.profile ? [num(d.repos.length), d.repos.length === 1 ? "repo" : "repos", INK]
      : [num(d.people.length), d.people.length === 1 ? "contributor" : "contributors", INK],
    d.prs ? [num(d.prs), d.prs === 1 ? "PR merged" : "PRs merged", VIOLET] : [num(d.stars), d.stars === 1 ? "star" : "stars", VIOLET],
  ];
  if (d.languages.length) tiles.push([d.languages[0][0], "top language", PINK]);
  tiles.forEach(([value, label, color], i) => {
    const wide = i === 6, w = wide ? 920 : 445, x = wide ? W / 2 : 302 + (i % 2) * 475, y = 680 + Math.floor(i / 2) * 270;
    const p = pop((t - 0.3 - i * 0.1) / 0.6);
    if (p <= 0.05) return;
    box(c, x - w / 2 * p, y - 122 * p, w * p, 244 * p, 48, color);
    say(c, value, y - 24, 112, { color: BLACK, x, width: w - 70, scale: p });
    say(c, label, y + 72, 36, { color: BLACK, font: "WBold", x, width: w - 50, scale: p });
  });
  say(c, d.full, 1730, 40, { font: "WMedium", at: (t - 1.2) / 0.5 });
  say(c, "Make yours: shippedwrapped.site", 1830, 48, { color: LIME, font: "WBold", at: (t - 1.4) / 0.5 });
}

export function plan(d) {
  const scenes = [["opening", hook, 3.2], ["calendar", calendar, 3.8], ["commits", total, 3.4], ["months", monthly, 3.5]];
  if (d.profile || d.people.length) scenes.push([d.profile ? "repos" : "people", people, 4]);
  if (d.languages.length) scenes.push(["languages", languages, 3.6]);
  scenes.push(["records", records, 3.6], ["verdict", reveal, 3.4], ["card", card, 4.5]);
  return scenes.map(([name, draw, seconds]) => ({ name, draw, seconds }));
}

export const duration = (scenes) => scenes.reduce((s, x) => s + x.seconds, 0);

export function drawAt(c, scenes, d, time) {
  let i = 0, t = time;
  while (i < scenes.length - 1 && t >= scenes[i].seconds) t -= scenes[i++].seconds;
  c.save();
  if (i && t < 0.4) { // next scene opens as a growing circle
    scenes[i - 1].draw(c, scenes[i - 1].seconds, d);
    c.beginPath();
    c.arc(W / 2, H / 2, 1160 * ease(t / 0.4), 0, 7);
    c.clip();
  }
  scenes[i].draw(c, t, d);
  c.restore();
  const seg = (W - 80 - 10 * (scenes.length - 1)) / scenes.length;
  scenes.forEach((s, k) => {
    box(c, 40 + k * (seg + 10), 60, seg, 12, 6, "#78708c");
    box(c, 40 + k * (seg + 10), 60, seg * (k < i ? 1 : k === i ? clamp(t / s.seconds) : 0), 12, 6, INK);
  });
}
