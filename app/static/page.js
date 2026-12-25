// The tabs, and scrolling to a new result.

const tabs = [...document.querySelectorAll(".tab-button")];
const curtain = document.querySelector(".key-curtain");

// Open one tab: press its key, show its panel, hide the others.
function openTab(tab) {
  const old = tabs.find((other) => other.getAttribute("aria-selected") === "true");
  if (tab === old) return;

  for (const other of tabs) {
    const open = other === tab;
    other.setAttribute("aria-selected", open);
    other.tabIndex = open ? 0 : -1; // the Tab key only stops at the open tab
    document.getElementById(other.getAttribute("aria-controls")).hidden = !open;
  }

  const goingBack = tabs.indexOf(tab) < tabs.indexOf(old);
  playTabSound(goingBack); // in sound.js
  playCurtain(goingBack);
}

// Play the piano keys animation. Reading offsetWidth in between makes the browser notice that
// the class was removed, so the animation starts from the beginning.
function playCurtain(goingBack) {
  curtain.classList.remove("playing");
  curtain.classList.toggle("backwards", goingBack);
  void curtain.offsetWidth;
  curtain.classList.add("playing");

  // Put the keys away once all of them are open. By then they are too flat to see, so nothing
  // seems to disappear. If another tab is opened before that, this fails, and the new round
  // puts them away instead.
  const swings = curtain.getAnimations({ subtree: true }).map((swing) => swing.finished);
  Promise.all(swings).then(() => curtain.classList.remove("playing"), () => {});
}

// Do something that changes the page. On the startup screen it also opens the page: the
// browser compares the page before and after, and moves the logo from one place to the other.
async function openPage(change) {
  const root = document.documentElement;
  if (!root.classList.contains("starting")) return change();
  const open = () => {
    root.classList.remove("starting");
    change();
    playCurtain(false);
    strum(); // in strings.js
  };
  if (calm || !document.startViewTransition) return open();
  await document.startViewTransition(open).updateCallbackDone;
}

tabs.forEach((tab, i) => {
  tab.addEventListener("click", () => openTab(tab));

  // The left and right arrow keys move between tabs, going round at the ends.
  tab.addEventListener("keydown", (event) => {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (!step) return;
    const next = tabs[(i + step + tabs.length) % tabs.length];
    openTab(next);
    next.focus();
  });
});

// Browsers let the mouse wheel change a number box or dropdown that was just used, even
// when you only meant to scroll the page past it. Letting go of the field first stops that.
document.addEventListener("wheel", (event) => {
  const field = document.activeElement;
  if (field === event.target && field.matches("input[type=number], select")) field.blur();
}, { passive: true });

// On phones a result loads below the form, off the screen. After a form is sent, this
// scrolls just enough to show it, and does nothing if it is already fully visible.
document.body.addEventListener("htmx:afterSwap", (event) => {
  const sentByForm = event.detail.requestConfig.triggeringEvent?.type === "submit";
  if (sentByForm) event.detail.target.scrollIntoView({ block: "nearest" });
});
