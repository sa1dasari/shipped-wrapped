import { parseRepo, parseProfile, setToken, load, loadProfile, sample } from "./data.js";
import { loadFonts, plan, duration, drawAt } from "./render.js";
import { toMp4, toImages } from "./export.js";

const $ = (id) => document.getElementById(id);
const canvas = $("preview"), ctx = canvas.getContext("2d");
let data = null, scenes = [], playing = 0;

const now = new Date();
const latest = now.getMonth() === 11 ? now.getFullYear() : now.getFullYear() - 1;
for (let y = now.getFullYear(); y >= 2008; y--) $("year").add(new Option(y, y, y === latest, y === latest));

function status(message, isError = false) {
  $("status").textContent = message;
  $("status").classList.toggle("error", isError);
}

function play() {
  cancelAnimationFrame(playing);
  const start = performance.now(), length = duration(scenes);
  const tick = (time) => {
    drawAt(ctx, scenes, data, Math.max(0, (time - start) / 1000) % (length + 1));
    playing = requestAnimationFrame(tick);
  };
  playing = requestAnimationFrame(tick);
}

function close() {
  cancelAnimationFrame(playing);
  $("result").hidden = true;
  status("");
  $("url").focus();
}
$("close").addEventListener("click", close);
addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !$("token-box").open && !$("result").hidden && !$("close").disabled) close();
});

function applyToken() {
  setToken($("token").value);
  $("token-open").textContent = $("token").value.trim() ? "GitHub token added. Change" : "Add a GitHub token (optional, faster)";
}
$("token-open").addEventListener("click", () => $("token-box").showModal());
$("token-box").addEventListener("close", applyToken); // also covers Esc
$("token-remove").addEventListener("click", () => { $("token").value = ""; $("token-box").close(); });

// Event names only: never what someone typed. A blocked counter must not break the site.
const count = (name) => window.goatcounter?.count?.({ path: name, title: name, event: true });

function busy(on) {
  for (const el of document.querySelectorAll("button, input, select")) el.disabled = on;
}

async function build(get) {
  busy(true);
  $("result").hidden = true;
  try {
    await loadFonts();
    data = await get();
    scenes = plan(data);
    $("result").hidden = false;
    status(data.truncated ? "Very active year: only the latest 3,000 commits are counted. Early months may be missing." : "Ready. Watch the preview, then download.");
    play();
  } catch (e) {
    status(e.message, true);
  }
  busy(false);
}

$("form").addEventListener("submit", (event) => {
  event.preventDefault();
  const repo = parseRepo($("url").value);
  const profile = !repo && parseProfile($("url").value);
  count(repo ? "wrap-repo" : profile ? "wrap-profile" : "wrap-invalid");
  if (!repo && !profile) return status("Enter a profile like https://github.com/you, or a repo like https://github.com/you/project", true);
  const year = Number($("year").value);
  build(() => repo ? load(repo, year, status) : loadProfile(profile, year, status));
});
$("demo").addEventListener("click", () => {
  count("sample");
  build(async () => sample(Number($("year").value)));
});

function save(blob, name) {
  const link = Object.assign(document.createElement("a"), { href: URL.createObjectURL(blob), download: name });
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 60_000);
}

async function download(make, suffix, label) {
  busy(true);
  cancelAnimationFrame(playing);
  try {
    status(label);
    save(await make(scenes, data, (p) => status(`${label} ${Math.round(p * 100)}%`)), `${data.name}-${data.year}-${suffix}`);
    status("Done. Check your downloads.");
  } catch (e) {
    status(e.message, true);
  }
  busy(false);
  play();
}
$("mp4").addEventListener("click", () => (count("download-video"), download(toMp4, "wrapped.mp4", "Making your video.")));
$("images").addEventListener("click", () => (count("download-images"), download(toImages, "wrapped-images.zip", "Making your images.")));
