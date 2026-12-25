// Movement that needs JavaScript. The rest is in style.css.
// Every movement here shows something: a number changing, or where a thing came from.

// Some people set their device to reduce motion, because it makes them feel ill.
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const SPRING = "cubic-bezier(0.3, 1.5, 0.6, 1)"; // goes a little too far, then comes back

// Do something once, when part of an element can be seen. That can be straight away.
// share: how much of it has to be on the screen, from 0 to 1.
function whenSeen(element, action, share = 0) {
  const observer = new IntersectionObserver((entries) => {
    if (!entries.some((entry) => entry.isIntersecting)) return;
    observer.disconnect();
    action();
  }, { threshold: share });
  observer.observe(element);
  return observer;
}

// ---------- 1. Rolling numbers ----------
const lastNumbers = {}; // what each number showed before, e.g. {"cutoff-A": "82"}

// Roll a number from its old value to the new one, like the wheels of a car's mileage
// counter. The real text stays in the page, see-through, so screen readers read it once.
function rollNumber(element) {
  const text = element.textContent.trim();
  const before = lastNumbers[element.dataset.roll] || "";
  lastNumbers[element.dataset.roll] = text;
  if (calm || text === before) return;

  const reels = document.createElement("span");
  reels.className = "reels";
  reels.setAttribute("aria-hidden", "true");
  reels.style.color = getComputedStyle(element).color;

  let longest = 0;
  [...text].forEach((sign, i) => {
    const reel = document.createElement("span");
    reels.append(reel);
    reel.textContent = sign;
    if (!/\d/.test(sign)) return; // a dot or a % does not roll

    // Start at the digit that was in the same place, counted from the right.
    const from = Number(before.at(i - text.length)) || 0;
    let steps = (Number(sign) - from + 10) % 10;
    if (!before) steps += 10 * i; // the first time, later digits also make full turns
    if (steps === 0) return;
    const digits = Array.from({ length: steps + 1 }, (_, step) => (from + step) % 10);
    reel.textContent = digits.join("\n"); // one long column, moved up until the last digit shows
    const duration = 500 + 220 * i;
    longest = Math.max(longest, duration);
    reel.animate(
      [{ transform: "none" }, { transform: `translateY(${(-100 * steps) / (steps + 1)}%)` }],
      { duration, easing: "cubic-bezier(0.2, 0.7, 0.2, 1)", fill: "forwards" },
    );
  });

  element.classList.add("rolling");
  element.append(reels);
  setTimeout(() => {
    reels.remove();
    element.classList.remove("rolling");
  }, longest + 30);
}

// ---------- 2. Pins ----------
// The courses of a semester fly out of the piano key that was pressed.
function flyFrom(key, pinned) {
  if (calm) return;
  const start = key.getBoundingClientRect();
  pinned.forEach((pin, i) => {
    const end = pin.getBoundingClientRect();
    const x = start.left + start.width / 2 - (end.left + end.width / 2);
    const y = start.top + start.height / 2 - (end.top + end.height / 2);
    pin.animate(
      [{ transform: `translate(${x}px, ${y}px) scale(0.15) rotate(-25deg)`, opacity: 0 }, { opacity: 1, offset: 0.35 }, { transform: "none" }],
      { duration: 620, delay: i * 65, easing: SPRING, fill: "backwards" },
    );
  });
}

// ---------- 3. Course cards ----------
// The first time a card is seen, its stave draws itself and the notes hop from the middle
// line to their scores. "waiting" hides them until then.
const performed = new Set(); // the cards that have done it, by id

function prepareCards() {
  if (calm) return;
  for (const card of document.querySelectorAll(".course")) {
    if (performed.has(card.id)) continue;
    const tune = card.querySelector(".tune");
    if (tune.classList.contains("waiting")) continue;
    tune.classList.add("waiting");
    whenSeen(tune, () => {
      performed.add(card.id);
      tune.classList.remove("waiting");
      tune.classList.add("performing"); // the movement itself is in style.css
      setTimeout(() => tune.classList.remove("performing"), 1600);
    }, 0.5);
  }
}

// ---------- 4. New results ----------
document.body.addEventListener("htmx:afterSwap", (event) => {
  for (const number of event.detail.target.querySelectorAll("[data-roll]")) {
    whenSeen(number, () => rollNumber(number));
  }
});
document.body.addEventListener("htmx:afterSettle", (event) => {
  if (event.detail.target.id === "difficulty-results") prepareCards();
});
