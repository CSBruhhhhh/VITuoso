// "My courses": the visitor picks their branch and semester, and its usual courses are pinned
// for quick access. They can change the list. It is saved in this browser only and never
// sent to the server.

const myCourses = document.getElementById("my-courses");
const branchSelect = document.getElementById("branch");
const addSelect = document.getElementById("add-course");
const pinList = document.getElementById("pins");
const showAll = document.getElementById("show-all");
const semesterSelect = document.getElementById("semester");
const courseSelects = ["sigma-course", "standing-course", "review-course", "stats-course"].map((id) => document.getElementById(id));

// Every course the app knows, e.g. {"BACSE105": "Data Structures and Algorithms"}.
const courseNames = {};
for (const option of addSelect.options) {
  if (option.value) courseNames[option.value] = option.dataset.name;
}

// null means this browser has never been asked. An empty text means they skipped it.
let branch = localStorage.getItem("vituoso-branch");
let pins = (localStorage.getItem("vituoso-pins") || "").split(",").filter((code) => courseNames[code]);
// Visitors from before the semester picker only had first-semester lists.
let semester = localStorage.getItem("vituoso-semester") || (branch ? "1" : "");
// The lists the visitor changed by hand, e.g. {"3": ["BACSE202"]}, so that trying another
// semester and coming back does not lose them.
let changed = JSON.parse(localStorage.getItem("vituoso-changed") || "{}");
let editing = false;

function save() {
  localStorage.setItem("vituoso-branch", branch);
  localStorage.setItem("vituoso-semester", semester);
  localStorage.setItem("vituoso-pins", pins.join(","));
  localStorage.setItem("vituoso-changed", JSON.stringify(changed));
}

// The chosen branch's courses by semester, e.g. {"1": ["BAMAT101", ...], "2": [...]}.
function semestersOfBranch() {
  return JSON.parse(branchSelect.selectedOptions[0].dataset.semesters || "{}");
}

// Choose a course in one dropdown, as if the visitor had done it. Some dropdowns do not
// have every course: only Sigma lists the ones with fixed marks.
function pickCourse(select, code) {
  const option = [...select.options].find((item) => item.value === code);
  if (!option) return false;
  if (select.value !== code) {
    select.value = code;
    select.dispatchEvent(new Event("change", { bubbles: true }));
  }
  return true;
}

// Scroll smoothly to a course, and make it glow three times once half of it can be seen.
let arrival;
function goTo(element, onArrival = () => {}) {
  if (arrival) arrival.disconnect(); // still on the way to another course
  element.classList.remove("arrived");
  element.scrollIntoView({ behavior: calm ? "auto" : "smooth", block: "center" });
  arrival = whenSeen(element, () => { // in motion.js
    element.classList.add("arrived"); // the glow is in style.css
    onArrival();
  }, 0.5);
}

document.addEventListener("animationend", (event) => {
  if (event.animationName === "arrive") event.target.classList.remove("arrived");
});

// Clicking a pinned course opens it in the tab the visitor is looking at.
function openCourse(code) {
  const [sigma, standing] = courseSelects;
  const tab = document.querySelector('.tab-button[aria-selected="true"]').id;
  const card = document.getElementById("course-" + code);
  if (tab === "tab-gpa") return goTo(document.getElementById("gpa-" + code));

  if (tab === "tab-sigma" && sigma.value === code) return replayCurve(); // in sound.js
  pickCourse(sigma, code);
  const inStanding = pickCourse(standing, code);
  if (tab === "tab-courses" && card) {
    goTo(card, () => card.click()); // the click plays its notes, if sound is on
  } else if (tab === "tab-courses" || !inStanding) {
    openTab(document.getElementById("tab-sigma")); // in page.js
  }
}

// Make one button. Used for the course itself and for the cross that unpins it.
function makeButton(className, text, label, action) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = className;
  button.textContent = text;
  button.setAttribute("aria-label", label);
  button.addEventListener("click", action);
  return button;
}

function drawPins() {
  const state = branch === null ? "new" : branch && !semester ? "semester" : editing ? "editing" : "ready";
  myCourses.dataset.state = state;
  document.getElementById("my-title").textContent =
    branch === null ? "Start with your branch" : branch || "My courses";
  document.getElementById("edit-pins").textContent = editing ? "Done" : "Edit";

  // The semester keys. A key is locked if we found no courses for that semester.
  const semesters = semestersOfBranch();
  document.getElementById("semester-picker").hidden = !branch;
  document.getElementById("semester-label").textContent = semester ? "Semester" : "Which semester are you in?";
  for (const key of document.querySelectorAll(".semester-key")) {
    key.setAttribute("aria-pressed", key.dataset.semester === semester);
    key.disabled = !semesters[key.dataset.semester];
    key.title = key.disabled ? "We could not find this semester's courses" : "";
  }
  document.getElementById("semester-note").hidden = !branch || !semester;
  document.getElementById("partial-note").hidden = branchSelect.selectedOptions[0].dataset.partial !== "yes";

  pinList.replaceChildren(...pins.map((code) => {
    const pin = document.createElement("li");
    const name = courseNames[code];
    pin.append(makeButton("pin-open", name, `Open ${name}`, () => openCourse(code)));
    pin.firstChild.title = `${code}, ${name}`;
    pin.append(makeButton("pin-remove", "×", `Unpin ${name}`, () => changePins(pins.filter((other) => other !== code))));
    pin.classList.toggle("current", courseSelects[0].value === code);
    return pin;
  }));
}

// Put the pinned courses first in every course list. wheel.js marks them with a dot.
function sortOptions() {
  for (const select of courseSelects) {
    const chosen = select.value;
    const place = (option) => (pins.includes(option.value) ? pins.indexOf(option.value) : pins.length);
    const options = [...select.options].sort((a, b) => place(a) - place(b) || a.value.localeCompare(b.value));
    options.forEach((option) => (option.dataset.pinned = pins.includes(option.value) ? "yes" : "no"));
    select.append(...options); // adding an option again moves it
    select.value = chosen;
  }
}

// On the Courses tab, show the pinned cards first and hide the rest behind a button. When a
// semester is chosen, the visitor asked to see all of it, so nothing is hidden.
function sortCards() {
  const list = document.querySelector(".course-list");
  if (!list) return; // not loaded yet
  const cards = [...list.children];
  const isPinned = (card) => pins.includes(card.id.replace("course-", ""));
  const pinned = pins.map((code) => document.getElementById("course-" + code)).filter(Boolean);
  const others = cards.filter((card) => !isPinned(card)).sort((a, b) => a.id.localeCompare(b.id));

  // Moving a card makes the browser forget what was selected in it, so select it again.
  const focused = document.activeElement;
  list.append(...pinned, ...others);
  if (list.contains(focused)) focused.focus({ preventScroll: true });
  others.forEach((card) => card.classList.add("other"));
  pinned.forEach((card) => card.classList.remove("other"));
  const canHide = pinned.length > 0 && others.length > 0 && !semesterSelect.value;
  const hideOthers = canHide && showAll.dataset.open !== "yes";
  list.classList.toggle("only-pinned", hideOthers);
  showAll.hidden = !canHide;

  // A pinned course nobody has reviewed has no card, so say that instead of hiding it.
  const missing = pins.filter((code) => !document.getElementById("course-" + code) && canBeReviewed(code));
  const note = document.getElementById("no-reviews");
  note.hidden = missing.length === 0 || Boolean(semesterSelect.value);
  note.textContent = `No reviews yet for ${missing.map((code) => courseNames[code]).join(", ")}. You could write the first one below.`;
  for (const button of list.querySelectorAll(".pin-toggle")) {
    const isOn = pins.includes(button.dataset.pin);
    button.setAttribute("aria-pressed", isOn);
    button.querySelector("span").textContent = isOn ? "Pinned" : "Pin";
  }
  showAll.textContent = hideOthers ? `Show the other ${others.length} courses` : "Show only my courses";
}

// Labs, projects and soft skills have no modules, so the review form does not list them.
function canBeReviewed(code) {
  return [...courseSelects[2].options].some((option) => option.value === code);
}

function setPins(codes) {
  pins = codes;
  save();
  sortOptions();
  sortCards();
  drawPins();
  syncGpaRows(); // in gpa.js
}

// The visitor added or removed a course by hand, so remember this semester's new list.
function changePins(codes) {
  if (semester) changed[semester] = codes;
  setPins(codes);
}

// Pin the usual courses of the chosen semester, or the visitor's own version of that list.
function pinSemester() {
  setPins(changed[semester] || semestersOfBranch()[semester] || []);
  if (pins.length) courseSelects.slice(0, 2).forEach((select) => pickCourse(select, pins[0]));
}

branchSelect.addEventListener("change", () => {
  if (!branchSelect.value) return;
  branch = branchSelect.value;
  changed = {}; // those lists belonged to the old branch
  if (!semestersOfBranch()[semester]) semester = ""; // ask for it
  pinSemester();
});

for (const key of document.querySelectorAll(".semester-key")) {
  key.addEventListener("click", async () => {
    semester = key.dataset.semester;
    playSemester(Number(semester)); // in sound.js
    await openPage(pinSemester); // in page.js
    flyFrom(key, [...pinList.children]); // in motion.js
  });
}

addSelect.addEventListener("change", () => {
  const code = addSelect.value;
  if (!code) return;
  if (!pins.includes(code)) changePins([...pins, code]);
  addSelect.value = ""; // back to "Choose a course", ready for the next one
  addSelect.dispatchEvent(new Event("change"));
});

document.getElementById("edit-pins").addEventListener("click", () => {
  editing = !editing;
  drawPins();
});

// Skipping without a branch means "do not ask again". With one, only the semester is left open.
document.getElementById("skip-branch").addEventListener("click", () => openPage(() => {
  if (branch === null) branch = "";
  setPins(pins);
}));

// The pin button on a course card adds the course, or takes it away again.
document.addEventListener("click", (event) => {
  const button = event.target.closest(".pin-toggle");
  if (!button) return;
  const code = button.dataset.pin;
  if (branch === null) branch = ""; // pinning by hand is an answer too, so stop asking
  changePins(pins.includes(code) ? pins.filter((other) => other !== code) : [...pins, code]);
});

showAll.addEventListener("click", () => {
  showAll.dataset.open = showAll.dataset.open === "yes" ? "no" : "yes";
  sortCards();
});

courseSelects[0].addEventListener("change", drawPins); // moves the highlight

// New cards have to be sorted twice. HTMX puts them in (afterSwap), then a moment later
// resets the classes of cards it has seen before (afterSettle), which would show them all.
for (const step of ["htmx:afterSwap", "htmx:afterSettle"]) {
  document.body.addEventListener(step, (event) => {
    if (event.detail.target.id === "difficulty-results") sortCards();
  });
}

// When the page opens: restore the branch, and start on the first pinned course (or on Data
// Structures if there are none). This runs before HTMX loads the first prediction, so
// nothing has to be loaded twice.
branchSelect.value = branch || "";
sortOptions();
const firstCourse = pins[0] || "BACSE105";
for (const select of courseSelects) {
  if ([...select.options].some((option) => option.value === firstCourse)) select.value = firstCourse;
}
drawPins();
