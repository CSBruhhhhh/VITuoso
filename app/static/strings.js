// The five strings in the header: a stave that really vibrates. Move the mouse across them,
// or tap one, to play it.
//
// Each string is a row of points. Every point is pulled towards the points beside it, and
// that one rule is enough to make waves that travel, bounce off the ends and die away.
// In physics this is called the wave equation.

const header = document.querySelector(".site-header");
const canvas = document.getElementById("strings");
const pen = canvas.getContext("2d");

// The colours from style.css, and the size of the drawing. Both are read once and kept,
// because asking the browser for them in every picture makes it slow.
const style = getComputedStyle(document.documentElement);
const [GREY, BLUE, LIGHT_BLUE] = ["--control", "--accent", "--spark"].map((name) => style.getPropertyValue(name));
let width = 0;
let height = 0;
let gap = 13; // pixels between two strings

const POINTS = 120;   // on each string
const PULL = 0.25;    // how strongly the neighbours pull. The waves blow up if it is above 1
const KEEP = 0.993;   // each step keeps 99.3% of the speed, so a string slowly goes quiet
const MOMENT = 4;     // milliseconds of string time in one step

const strings = [1, 2, 3, 4, 5].map(() => ({
  offset: new Float32Array(POINTS), // how far each point is from its resting place, in pixels
  speed: new Float32Array(POINTS),
  lastPlayed: 0,
}));

// ---------- 1. The physics ----------
function moveString({ offset, speed }) {
  // The first and last points never move, like the ends of a guitar string.
  for (let i = 1; i < POINTS - 1; i++) {
    const pull = offset[i - 1] + offset[i + 1] - 2 * offset[i]; // 0 when it lies between them
    speed[i] = (speed[i] + PULL * pull) * KEEP;
  }
  for (let i = 1; i < POINTS - 1; i++) offset[i] += speed[i];
}

// Push one string into a small hill. It splits into two waves that run away from each other.
// place: 0 is the left end and 1 is the right end. push: pixels, below 0 for upwards.
function pluckString(number, place, push) {
  if (calm) return;
  const { offset } = strings[number];
  for (let i = 1; i < POINTS - 1; i++) {
    const distance = (i - place * POINTS) / 5;
    offset[i] += push * Math.exp(-distance * distance);
    offset[i] = Math.max(-26, Math.min(26, offset[i]));
  }
  start();
}

// Play all five, one after another, like a thumb running down a guitar.
function strum(push = 13) {
  strings.forEach((string, i) => setTimeout(() => pluckString(i, 0.35 + 0.08 * i, push), i * 70));
}

// ---------- 2. The drawing ----------
const restingPlace = (number) => height / 2 + (number - 2) * gap;

function draw() {
  pen.clearRect(0, 0, width, height);
  strings.forEach(({ offset }, number) => {
    const furthest = offset.reduce((most, value) => Math.max(most, Math.abs(value)), 0);
    const loud = Math.min(1, furthest / 7);

    pen.beginPath();
    offset.forEach((value, i) => pen.lineTo((i / (POINTS - 1)) * width, restingPlace(number) + value));

    // Grey at rest. The more it moves, the more blue is painted over it, with a wide soft
    // line underneath as the glow.
    const line = (colour, thickness, alpha) => {
      pen.strokeStyle = colour;
      pen.lineWidth = thickness;
      pen.globalAlpha = alpha;
      pen.stroke();
    };
    line(GREY, 1 + number * 0.25, 0.75); // lower strings are thicker, as on a guitar
    line(BLUE, 9, loud * 0.22);
    line(LIGHT_BLUE, 1.4 + number * 0.25, loud);
  });
}

let running = false;
let lastTime;

function start() {
  if (running) return;
  running = true;
  lastTime = performance.now();
  requestAnimationFrame(frame);
}

// Before each picture, move the strings by the time that has passed. Counting steps instead
// of pictures gives the same speed on every screen.
function frame(now) {
  const steps = Math.min(12, Math.round((now - lastTime) / MOMENT));
  lastTime += steps * MOMENT;
  if (steps === 12) lastTime = now; // the page was busy, so do not try to catch up
  for (let i = 0; i < steps; i++) strings.forEach(moveString);
  draw();

  // Stop once everything is still, so that resting strings cost nothing.
  running = strings.some(({ offset, speed }) => offset.some((away, i) => Math.abs(away) + Math.abs(speed[i]) > 0.06));
  if (running) requestAnimationFrame(frame);
  else {
    strings.forEach(({ offset, speed }) => { offset.fill(0); speed.fill(0); });
    draw();
  }
}

// Make the drawing as sharp as the screen, also after the window changes size.
new ResizeObserver(() => {
  width = canvas.clientWidth;
  height = canvas.clientHeight;
  gap = height > 200 ? 26 : 13; // the startup screen has more room
  canvas.width = width * devicePixelRatio;
  canvas.height = height * devicePixelRatio;
  pen.scale(devicePixelRatio, devicePixelRatio);
  draw();
}).observe(canvas);

// ---------- 3. Playing it ----------
let lastY = null;

// Pluck every string between the last position of the mouse and the new one.
header.addEventListener("pointermove", (event) => {
  const box = canvas.getBoundingClientRect();
  const y = event.clientY - box.top;
  const place = (event.clientX - box.left) / box.width;
  const from = lastY;
  lastY = y;
  if (from === null || place < 0.02) return;

  strings.forEach((string, number) => {
    const rest = restingPlace(number);
    const crossed = (from < rest && y >= rest) || (from > rest && y <= rest);
    if (!crossed || event.timeStamp - string.lastPlayed < 90) return;
    string.lastPlayed = event.timeStamp;
    const push = Math.max(6, Math.min(16, Math.abs(y - from) * 1.5)); // faster is louder
    pluckString(number, place, y > from ? push : -push);
    playString(number); // in sound.js
  });
});
header.addEventListener("pointerleave", () => { lastY = null; });

// A tap plays the nearest string, because a finger does not hover.
header.addEventListener("pointerdown", (event) => {
  if (event.target.closest("button")) return;
  const box = canvas.getBoundingClientRect();
  const place = (event.clientX - box.left) / box.width;
  const number = Math.round((event.clientY - box.top - restingPlace(0)) / gap);
  if (place < 0.02 || !strings[number]) return;
  pluckString(number, place, 14);
  playString(number);
});

// ---------- 4. Without anyone touching it ----------
// They are strummed when the logo lands, and then hum softly while the header is on screen.
let headerVisible = true;
new IntersectionObserver(([entry]) => { headerVisible = entry.isIntersecting; }).observe(header);
setTimeout(strum, 620);
setInterval(() => {
  if (!headerVisible || document.hidden) return;
  pluckString(Math.floor(Math.random() * 5), 0.1 + Math.random() * 0.8, Math.random() < 0.5 ? 5 : -5);
}, 1100);
