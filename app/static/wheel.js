// Turns a dropdown into a search box with a scroll wheel under it.
//
// The real <select> stays on the page but is invisible. The wheel only changes its
// value, so the form still sends it and HTMX still reacts to it. If this file does
// not load, the normal dropdown is shown instead.

const ROW = 44; // height of one row in pixels, the same as ".wheel li" in style.css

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

function makeWheel(select) {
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
    </div>`;
  select.before(picker);
  picker.prepend(select);
  select.tabIndex = -1; // the Tab key goes to the button instead

  const button = picker.querySelector(".picker-button");
  const panel = picker.querySelector(".picker-panel");
  const search = picker.querySelector(".picker-search");
  const wheel = picker.querySelector(".wheel");
  const empty = picker.querySelector(".wheel-empty");

  let options = []; // the options that match the search
  let middle = 0;   // which of them is in the middle of the wheel
  let timer;        // runs out when the wheel stops turning
  let turned = 0;   // how far the mouse wheel has turned since the last step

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

  // Tell each row how far it is from the middle. CSS uses that to tilt and fade it.
  function curve() {
    [...wheel.children].forEach((row, i) => {
      const offset = i - wheel.scrollTop / ROW;
      row.style.setProperty("--offset", offset);
      row.style.setProperty("--distance", Math.abs(offset));
    });
  }

  // Remember the middle row, and mark it for screen readers.
  function setMiddle(i) {
    middle = Math.max(0, Math.min(i, options.length - 1));
    [...wheel.children].forEach((row, j) => row.setAttribute("aria-selected", j === middle));
    const id = options.length ? `${wheelId}-${middle}` : "";
    search.setAttribute("aria-activedescendant", id);
    wheel.setAttribute("aria-activedescendant", id);
  }

  // Turn the wheel until row i is in the middle.
  function turnTo(i, behavior) {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) behavior = "instant";
    setMiddle(i);
    wheel.scrollTo({ top: middle * ROW, behavior });
  }

  // Fill the wheel with the options that match the search.
  function draw() {
    options = [...select.options].filter((option) => matches(option.textContent, search.value));
    wheel.replaceChildren(...options.map((option, i) => {
      const row = document.createElement("li");
      row.id = `${wheelId}-${i}`;
      row.setAttribute("role", "option");
      row.textContent = option.textContent.trim();
      row.addEventListener("click", () => {
        setMiddle(i);
        close();
      });
      return row;
    }));
    empty.textContent = options.length ? "" : `Nothing matches "${search.value.trim()}".`;
    turnTo(options.indexOf(select.selectedOptions[0]), "instant");
    curve();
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

  function close() {
    if (panel.hidden) return;
    choose();
    if (picker.contains(document.activeElement)) button.focus();
    panel.hidden = true;
    button.setAttribute("aria-expanded", "false");
  }

  button.addEventListener("click", () => (panel.hidden ? open() : close()));
  search.addEventListener("input", () => {
    draw();
    choose();
  });

  // Runs many times while the wheel turns. Once it has been still for 0.12 seconds,
  // the row in the middle becomes the choice.
  wheel.addEventListener("scroll", () => {
    curve();
    clearTimeout(timer);
    timer = setTimeout(() => {
      if (panel.hidden) return;
      setMiddle(Math.round(wheel.scrollTop / ROW));
      choose();
    }, 120);
  });

  // One click of the mouse wheel moves one row. Without this it would skip rows.
  wheel.addEventListener("wheel", (event) => {
    event.preventDefault();
    turned += event.deltaY;
    if (Math.abs(turned) >= 60) {
      turnTo(middle + Math.sign(turned), "smooth");
      turned = 0;
    }
  }, { passive: false });

  panel.addEventListener("keydown", (event) => {
    if (event.key === "ArrowDown") turnTo(middle + 1, "smooth");
    else if (event.key === "ArrowUp") turnTo(middle - 1, "smooth");
    else if (event.key === "Enter" || event.key === "Escape") close();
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
