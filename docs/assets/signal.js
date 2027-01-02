// Six moving streams converge into a single signal.
const canvas = document.querySelector("canvas");
const ctx = canvas.getContext("2d");
const motion = document.querySelector("#motion");
const reduce = matchMedia("(prefers-reduced-motion: reduce)");
let paused = reduce.matches,
  onScreen = false,
  frame,
  last = 0,
  t = 0;

function draw() {
  const w = canvas.clientWidth,
    h = canvas.clientHeight;
  const scale = Math.min(3, devicePixelRatio || 1);
  if (
    canvas.width !== Math.round(w * scale) ||
    canvas.height !== Math.round(h * scale)
  ) {
    canvas.width = Math.round(w * scale);
    canvas.height = Math.round(h * scale);
    ctx.setTransform(scale, 0, 0, scale, 0, 0);
  }
  ctx.clearRect(0, 0, w, h);
  const pivot = w * 0.59,
    middle = h * 0.5,
    step = w < 440 ? 4 : 5.5;
  for (let group = 0; group < 6; group++) {
    const band = (group - 2.5) / 2.5;
    for (let row = 0; row < 11; row++) {
      const z = (row - 5) / 5;
      ctx.fillStyle = row === 5 ? "#c7ffff" : group % 2 ? "#2ddad2" : "#00afa9";
      for (
        let x = (t * (10 + group * 1.2) + row * 0.38) % step;
        x < w;
        x += step
      ) {
        const a = (x - pivot) / pivot;
        const b = (x - pivot) / (w - pivot);
        const bend =
          Math.sin((Math.min(1, Math.abs(a) * 1.22) * Math.PI) / 2) ** 2;
        const y =
          a < 0
            ? bend *
              (band * 0.39 +
                z * 0.05 +
                0.078 * Math.sin(a * 6 + t * 0.36 + group * 0.52 + z * 0.92))
            : Math.sin(b * 8 - t * 0.63 + band * 0.65 + z * 0.32) *
              Math.sin(b * Math.PI) *
              (0.135 + band * 0.055 + z * 0.033);
        ctx.globalAlpha =
          Math.min(1, x / (w * 0.21), (w - x) / (w * 0.12)) *
          (1 - 0.6 * Math.abs(z)) *
          (row === 5 ? 0.92 : 0.69);
        ctx.fillRect(x, middle + h * y, 2.05, 1.25);
      }
    }
  }
  ctx.globalAlpha = 1;
  ctx.fillStyle = "#dcffff";
  ctx.beginPath();
  ctx.arc(pivot, middle, 3.1, 0, Math.PI * 2);
  ctx.fill();
}
function animate(now) {
  if (now - last >= 32) {
    t += Math.min(0.08, (now - last) / 1000);
    last = now;
    draw();
  }
  frame = requestAnimationFrame(animate);
}
function refresh() {
  cancelAnimationFrame(frame);
  motion.textContent = paused ? "▷" : "Ⅱ";
  motion.setAttribute(
    "aria-label",
    paused ? "Play animation" : "Pause animation",
  );
  if (onScreen && !paused && !document.hidden)
    frame = requestAnimationFrame(animate);
}
motion.onclick = () => {
  paused = !paused;
  refresh();
};
reduce.onchange = () => {
  paused = reduce.matches;
  refresh();
};
draw();
new ResizeObserver(draw).observe(canvas);
new IntersectionObserver(([entry]) => {
  onScreen = entry.isIntersecting;
  refresh();
}).observe(canvas);
document.addEventListener("visibilitychange", refresh);
refresh();
