// Turns a dropdown into a search box with a scroll wheel under it.
//
// The real <select> stays on the page but is invisible. The wheel only changes its
// value, so the form still sends it and HTMX still reacts to it. If this file does
// not load, the normal dropdown is shown instead.

const ROW = 44;       // height of one row in pixels, the same as ".wheel li" in style.css
const TILT = 20;      // the rows sit on a cylinder, this many degrees apart
const RADIUS = ROW / 2 / Math.tan((TILT / 2) * Math.PI / 180); // so that they just touch
const GLIDE = 0.22;   // how slowly the wheel stops after a flick (bigger = longer glide)
const STEP = 0.09;    // the same for one click of the mouse wheel or an arrow key

// Make text easy to compare: small letters, with a space before every word and number.
// "BACSE105" becomes " bacse 105", so searching for "105" finds it.
function tidy(text) {
  return " " + text.toLowerCase().replace(/\d+/g, " $& ").replace(/[^a-z0-9]+/g, " ").trim();
}

// Does this option match the search? It can match the start of any word, or the
// initials, so "dsa" finds "Data Structures and Algorithms".
function matches(text, query) {
  const initials = (text.match(/[A-Z](?=[a-z])/g) || []).join("").toLowerCase();
  return tidy(text).includes(tidy(query)) || initials.startsWith(query.trim().toLowerCase());
}

// Most wheels choose while they turn, so the page follows along. With data-wheel="on-close"
// nothing happens until a row is clicked or Enter is pressed, because choosing a branch or
// pinning a course by accident on the way past would be annoying.
function makeWheel(select) {
  const live = select.dataset.wheel !== "on-close";
  const name = select.labels[0].textContent.trim(); // "Course" or "Faculty"
  const wheelId = select.id + "-wheel";

  const picker = document.createElement("div");
  picker.className = "picker";
  picker.innerHTML = `
    <button type="button" class="picker-button" aria-haspopup="listbox" aria-expanded="false"></button>
    <div class="picker-panel" hidden>
      <input type="search" class="picker-search" placeholder="Search" autocomplete="off"
             role="combobox" aria-expanded="true" aria-controls="${wheelId}" aria-label="Search: ${name}">
      <div class="wheel-box">
        <ul class="wheel" id="${wheelId}" role="listbox" tabindex="0" aria-label="${name}"></ul>
        <p class="wheel-empty" role="status"></p>
      </div>
      ${live ? "" : '<p class="wheel-hint">Click a row to choose it.</p>'}
    </div>`;
  select.before(picker);
  picker.prepend(select);
  select.tabIndex = -1; // the Tab key goes to the button instead

  const button = picker.querySelector(".picker-button");
  const panel = picker.querySelector(".picker-panel");
  const search = picker.querySelector(".picker-search");
  const wheel = picker.querySelector(".wheel");
  const empty = picker.querySelector(".wheel-empty");

  let options = [];  // the options that match the search
  let rows = [];     // their rows on the wheel
  let shown = [];    // which rows can be seen right now
  let middle = 0;    // the row that is chosen, or will be once the wheel stops
  let position = 0;  // where the wheel is now. 2.5 is halfway between rows 2 and 3
  let target = 0;    // where it is going
  let slowness = STEP;
  let frame = 0;     // the next animation frame, or 0 when the wheel is still
  let lastTime = 0;
  let finger = null; // where a drag started, while one is going on
  let timer;

  // Write the chosen option on the closed button.
  function showValue() {
    const chosen = select.selectedOptions[0];
    button.textContent = chosen ? chosen.textContent.trim() : "";
    button.setAttribute("aria-label", `${name}: ${button.textContent}`);
  }

  // Give the real <select> the option in the middle, and tell HTMX it changed.
  function choose() {
    const option = options[middle];
    if (!option || option.selected) return;
    option.selected = true;
    select.dispatchEvent(new Event("change", { bubbles: true }));
  }

  // Place every row on the cylinder: turned by its distance from the middle, and dimmer
  // the further it is. Only the few rows near the middle are touched, so a wheel with 300
  // courses turns as smoothly as one with 5.
  function paint() {
    const first = Math.max(0, Math.ceil(position - 3.9));
    const last = Math.min(rows.length - 1, Math.floor(position + 3.9));
    for (const i of shown) {
      if (i < first || i > last) rows[i].style.cssText = ""; // hidden again, as in style.css
    }
    shown = [];
    for (let i = first; i <= last; i++) {
      const row = rows[i];
      const offset = i - position;
      const distance = Math.abs(offset);
      const angle = offset * TILT;
      const brightness = Math.cos(angle * Math.PI / 180) * (distance < 1 ? 1 - distance * 0.4 : 0.6);
      row.style.opacity = brightness;
      row.style.transform = `translateZ(${-RADIUS}px) rotateX(${-angle}deg) translateZ(${RADIUS}px)`;
      row.style.visibility = "visible";
      shown.push(i);
    }
  }

  // Runs once per screen refresh. Each time, the wheel covers the same share of the way
  // that is left, so it starts fast and slows down smoothly, like real friction.
  function move(time) {
    const seconds = Math.max(0, Math.min(0.05, (time - lastTime) / 1000));
    lastTime = time;
    position += (target - position) * (1 - Math.exp(-seconds / slowness));
    frame = requestAnimationFrame(move);
    if (Math.abs(target - position) < 0.004) stop();
    paint();
  }

  function stop() {
    cancelAnimationFrame(frame);
    frame = 0;
    position = target;
    // Choose the row once the wheel has rested for a moment, so that a page update never
    // interrupts a wheel that is still being turned.
    if (live && Number.isInteger(target)) timer = setTimeout(choose, 120);
  }

  // Send the wheel towards a row. A target between two rows is allowed while a trackpad
  // is still moving.
  function turnTo(row, howSlowly) {
    clearTimeout(timer);
    target = Math.max(0, Math.min(row, options.length - 1));
    slowness = howSlowly;
    setMiddle(Math.round(target));
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) position = target;
    if (!frame) {
      lastTime = performance.now();
      frame = requestAnimationFrame(move);
    }
  }

  // Remember the middle row, and mark it for screen readers.
  function setMiddle(i) {
    if (rows[middle]) rows[middle].setAttribute("aria-selected", false);
    middle = Math.max(0, Math.min(i, options.length - 1));
    if (rows[middle]) rows[middle].setAttribute("aria-selected", true);
    const id = options.length ? `${wheelId}-${middle}` : "";
    search.setAttribute("aria-activedescendant", id);
    wheel.setAttribute("aria-activedescendant", id);
  }

  // Fill the wheel with the options that match the search.
  function draw() {
    options = [...select.options].filter((option) => matches(option.textContent, search.value));
    rows = options.map((option, i) => {
      const row = document.createElement("li");
      row.id = `${wheelId}-${i}`;
      row.setAttribute("role", "option");
      row.setAttribute("aria-selected", false);
      row.textContent = option.textContent.trim();
      row.classList.toggle("pinned", option.dataset.pinned === "yes");
      row.addEventListener("click", () => {
        setMiddle(i);
        close(true);
      });
      return row;
    });
    wheel.replaceChildren(...rows);
    shown = [];
    empty.textContent = options.length ? "" : `Nothing matches "${search.value.trim()}".`;
    // Start on the chosen option, without any movement.
    cancelAnimationFrame(frame);
    frame = 0;
    setMiddle(options.indexOf(select.selectedOptions[0]));
    position = target = middle;
    paint();
  }

  function open() {
    search.value = "";
    panel.hidden = false;
    button.setAttribute("aria-expanded", "true");
    draw();
    // On a touch screen, focusing the search box would open the keyboard over the wheel.
    const touch = matchMedia("(pointer: coarse)").matches;
    (touch ? wheel : search).focus({ preventScroll: true });
    panel.scrollIntoView({ block: "nearest" });
  }

  // picked: true if a row was clicked or Enter was pressed, not when clicking elsewhere.
  function close(picked = false) {
    if (panel.hidden) return;
    clearTimeout(timer);
    cancelAnimationFrame(frame);
    frame = 0;
    if (live || picked) choose();
    if (picker.contains(document.activeElement)) button.focus();
    panel.hidden = true;
    button.setAttribute("aria-expanded", "false");
  }

  button.addEventListener("click", () => (panel.hidden ? open() : close()));
  search.addEventListener("input", () => {
    draw();
    if (live) choose();
  });

  // Dragging, with a finger or the mouse: the wheel follows exactly. When let go, it keeps
  // its speed, glides on and settles on the nearest row.
  wheel.addEventListener("pointerdown", (event) => {
    cancelAnimationFrame(frame); // touching a turning wheel stops it
    frame = 0;
    clearTimeout(timer);
    finger = { startY: event.clientY, startPosition: position, dragging: false, y: event.clientY, time: event.timeStamp, speed: 0 };
  });

  wheel.addEventListener("pointermove", (event) => {
    if (!finger) return;
    const distance = event.clientY - finger.startY;
    if (!finger.dragging && Math.abs(distance) < 5) return; // still just a click
    if (!finger.dragging) {
      finger.dragging = true;
      wheel.setPointerCapture(event.pointerId); // keep following outside the wheel
    }
    const last = options.length - 1;
    position = finger.startPosition - distance / ROW;
    if (position < 0) position /= 3; // past the ends it pulls back, like elastic
    if (position > last) position = last + (position - last) / 3;
    paint();

    // Speed in rows per second, averaged a little because fingers are shaky.
    const seconds = Math.max(0.001, (event.timeStamp - finger.time) / 1000);
    const now = (finger.y - event.clientY) / ROW / seconds;
    finger.speed = 0.7 * now + 0.3 * finger.speed;
    finger.y = event.clientY;
    finger.time = event.timeStamp;
  });

  function letGo(event) {
    if (!finger) return;
    const { dragging, speed, time } = finger;
    finger = null;
    const held = event.timeStamp - time > 80; // stopped moving before letting go
    // With this kind of friction, speed x slowness is exactly how far it will still go.
    turnTo(Math.round(position + (held || !dragging ? 0 : speed * GLIDE)), dragging ? GLIDE : STEP);
  }
  wheel.addEventListener("pointerup", letGo);
  wheel.addEventListener("pointercancel", letGo);

  // One click of a mouse wheel is about 100, which is one row. A trackpad sends many small
  // numbers instead, so the target may be between rows until it has been still for a bit.
  wheel.addEventListener("wheel", (event) => {
    event.preventDefault();
    const amount = event.deltaMode ? event.deltaY * 33 : event.deltaY; // Firefox counts lines
    turnTo(target + amount / 100, STEP);
    timer = setTimeout(() => turnTo(Math.round(target), STEP), 110);
  }, { passive: false });

  panel.addEventListener("keydown", (event) => {
    if (event.key === "ArrowDown") turnTo(middle + 1, STEP);
    else if (event.key === "ArrowUp") turnTo(middle - 1, STEP);
    else if (event.key === "Enter") close(true);
    else if (event.key === "Escape") close();
    else if (event.key === "Tab") return close(); // and let Tab move on as usual
    else return;
    event.preventDefault(); // stops Enter from sending the form
  });

  document.addEventListener("pointerdown", (event) => {
    if (!picker.contains(event.target)) close();
  });

  select.addEventListener("focus", () => button.focus()); // clicking the label lands here
  select.addEventListener("change", showValue);
  select.addEventListener("htmx:afterSwap", showValue); // HTMX put in new faculty
  showValue();
}

document.querySelectorAll("select[data-wheel]").forEach(makeWheel);
