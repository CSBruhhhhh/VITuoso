// The FAT slot of each course, for example {"BAMAT101": "A1"}. FATs run in slot order, so
// every course has its own. They are saved in this browser, and only sent along so that the
// server can work out the difficulty. The server does not store them.

const slotsBox = document.getElementById("slots"); // a hidden box that HTMX sends with each request
const fan = document.getElementById("slot-fan");   // the sound waves with a slot at each dot
let fanButton = null;                              // the button they are coming out of

const slots = {};
for (const pair of (localStorage.getItem("vituoso-slots") || "").split(",")) {
  const [code, slot] = pair.split(":");
  if (slot) slots[code] = slot;
}

// Write the slots as "BAMAT101:A1,BACHY105:B2".
function writeSlots() {
  slotsBox.value = Object.entries(slots).map(([code, slot]) => `${code}:${slot}`).join(",");
  localStorage.setItem("vituoso-slots", slotsBox.value);
}
writeSlots();

// There is one fan for the whole page. Opening it for another course first lets the old waves
// shrink back into their button, then moves the fan and lets new ones spread from there.
let wanted = null; // the button clicked last, in case someone clicks faster than it closes

async function openFan(button) {
  wanted = button;
  await closeFan();
  if (wanted !== button) return; // another button was clicked in the meantime

  const from = button.getBoundingClientRect();
  const page = document.getElementById("panel-courses").getBoundingClientRect();
  fan.style.left = `${from.left - page.left + 20}px`; // 20px in is where the icon is
  fan.style.top = `${from.top - page.top + from.height / 2}px`;
  fan.style.setProperty("--button-width", `${from.width}px`);

  fanButton = button;
  markDot(slots[button.dataset.course] || "");
  fan.hidden = false; // showing it starts the animations in style.css
  button.setAttribute("aria-expanded", "true");
  fan.querySelector('[aria-pressed="true"]').focus({ preventScroll: true });
}

// Light up the dot of one slot.
function markDot(slot) {
  for (const dot of fan.querySelectorAll("button")) {
    dot.setAttribute("aria-pressed", dot.dataset.slot === slot);
  }
}

// Play the closing animation, then hide the fan. Whoever calls this can wait for the end.
let closing = null;

function closeFan() {
  if (fan.hidden) return Promise.resolve();
  if (closing) return closing;
  fanButton.setAttribute("aria-expanded", "false");
  fanButton.focus({ preventScroll: true });
  fan.classList.add("closing");
  closing = new Promise((done) => {
    setTimeout(() => {
      fan.hidden = true;
      fan.classList.remove("closing");
      closing = null;
      done();
    }, 260); // as long as the closing animations in style.css
  });
  return closing;
}

function chooseSlot(slot) {
  const code = fanButton.dataset.course;
  if (slot) slots[code] = slot;
  else delete slots[code];
  writeSlots();
  markDot(slot);
  closeFan();

  // Load only this course's card again. Reloading all of them would make the page jump.
  const card = "#course-" + code;
  htmx.ajax("GET", "/ui/difficulty?slots=" + encodeURIComponent(slotsBox.value), {
    target: card, select: card, swap: "outerHTML",
  }).then(sortCards); // in pins.js: shows again whether it is pinned
}

// The buttons are inside the course cards, which HTMX replaces, so listen on the whole page.
document.addEventListener("click", (event) => {
  const button = event.target.closest(".slot-button");
  const dot = event.target.closest("#slot-fan button");
  if (button) openFan(button);
  else if (dot && !closing) chooseSlot(dot.dataset.slot);
  else if (!dot) closeFan();
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") closeFan();
});
window.addEventListener("resize", closeFan);
