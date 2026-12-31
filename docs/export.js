// Turns the story into an MP4 (WebCodecs) or a zip of PNG images, all in the browser.
import { W, H, drawAt, duration } from "./render.js";

const canvasFor = () => Object.assign(document.createElement("canvas"), { width: W, height: H });

async function videoConfig() {
  if (!("VideoEncoder" in window)) return null;
  for (const framerate of [60, 30]) {
    for (const codec of ["avc1.640033", "avc1.4d0033", "avc1.420033"]) {
      const config = { codec, width: W, height: H, framerate, bitrate: 10_000_000 };
      if ((await VideoEncoder.isConfigSupported(config)).supported) return config;
    }
  }
  return null;
}

export async function toMp4(scenes, data, progress = () => {}) {
  if (!window.isSecureContext) throw new Error("MP4 export needs a secure page. Open https://shippedwrapped.site and try again.");
  const config = await videoConfig();
  if (!config) throw new Error("This browser can't create MP4 files. Use a current Chrome, Edge or Safari, or download the images.");
  const { Muxer, ArrayBufferTarget } = window.Mp4Muxer;
  const muxer = new Muxer({ target: new ArrayBufferTarget(), video: { codec: "avc", width: W, height: H }, fastStart: "in-memory" });
  let failure = null;
  const encoder = new VideoEncoder({ output: (chunk, meta) => muxer.addVideoChunk(chunk, meta), error: (e) => (failure = e) });
  encoder.configure(config);
  const canvas = canvasFor(), c = canvas.getContext("2d", { alpha: false });
  const fps = config.framerate, frames = Math.round(duration(scenes) * fps);
  for (let n = 0; n < frames; n++) {
    if (failure) throw failure;
    drawAt(c, scenes, data, n / fps);
    const frame = new VideoFrame(canvas, { timestamp: Math.round((n * 1e6) / fps), duration: Math.round(1e6 / fps) });
    encoder.encode(frame, { keyFrame: n % (fps * 2) === 0 });
    frame.close();
    while (encoder.encodeQueueSize > 8) await new Promise((r) => encoder.addEventListener("dequeue", r, { once: true }));
    if (n % 30 === 0) {
      progress(n / frames);
      await new Promise((r) => setTimeout(r));
    }
  }
  await encoder.flush();
  if (failure) throw failure;
  encoder.close();
  muxer.finalize();
  return new Blob([muxer.target.buffer], { type: "video/mp4" });
}

const png = (canvas) => new Promise((r) => canvas.toBlob(r, "image/png"));

export async function toImages(scenes, data) {
  const canvas = canvasFor(), c = canvas.getContext("2d", { alpha: false });
  const files = {};
  let n = 0;
  for (const scene of scenes) {
    c.save();
    scene.draw(c, scene.name === "verdict" ? 6 : 10, data); // late enough that everything has settled
    c.restore();
    files[`${String(++n).padStart(2, "0")}-${scene.name}.png`] = new Uint8Array(await (await png(canvas)).arrayBuffer());
  }
  return new Blob([window.fflate.zipSync(files, { level: 0 })], { type: "application/zip" });
}
