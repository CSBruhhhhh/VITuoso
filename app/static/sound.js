// The piano. Every sound is calculated here, so there are no audio files.
//
// It only plays after the visitor turns on the Sound switch, so nobody is surprised in a
// quiet room. Then it follows what they do: change tab, pick a subject, calculate.

// ---------- 1. The piano ----------
const SILENT = 0.0001; // browsers cannot fade a sound to exactly 0 on a curve

let audio;    // the browser's sound engine, made on the first click
let speakers; // where all sound goes in the end
let room;     // adds an echo, so it sounds like a piano in a room
let piece;    // the tune being played now

// Return random noise that fades out, as a sound the browser can play.
function fadingNoise(seconds) {
  const buffer = audio.createBuffer(1, Math.round(audio.sampleRate * seconds), audio.sampleRate);
  const samples = buffer.getChannelData(0);
  for (let i = 0; i < samples.length; i++) {
    samples[i] = (Math.random() * 2 - 1) * (1 - i / samples.length) ** 3;
  }
  return buffer;
}

// "balanced" lets the browser prepare a little more sound in advance, so it does not crackle
// when the computer is busy with a picture.
function startAudio(engine = new AudioContext({ latencyHint: "balanced" })) {
  audio = engine;
  speakers = audio.createDynamicsCompressor(); // keeps many notes at once from being too loud
  speakers.threshold.value = -12;
  speakers.connect(audio.destination);
  room = audio.createConvolver(); // repeats each sound along the fading noise
  room.buffer = fadingNoise(2.2);
  const echo = audio.createGain();
  echo.gain.value = 0.4;
  room.connect(echo).connect(speakers);
}

// Notes that belong together go through one "hand". Turning it down silences all of them.
function newHand() {
  const hand = audio.createGain();
  hand.waves = [];
  hand.connect(speakers);
  hand.connect(room);
  return hand;
}

// Fade a hand out from this time on. Its waves are stopped too, because the computer would
// keep calculating them even though nobody can hear them.
function liftHand(hand, time) {
  if (!hand) return;
  hand.gain.setTargetAtTime(0, time, 0.06);
  for (const wave of hand.waves) wave.stop(time + 0.5);
}

function stopPiece() {
  liftHand(piece, audio?.currentTime);
  piece = null;
}

// Browsers keep the sound asleep until the visitor clicks something, also after a refresh.
function wakeAudio() {
  if (!audio) startAudio();
  if (audio.state !== "running") audio.resume();
}

// Get ready for a new tune and return the time it starts. Two tunes never play at once.
// wait: seconds until its first note. The old tune may ring on until then, or a silence would
// be heard in between.
function newPiece(wait = 0) {
  wakeAudio();
  const start = audio.currentTime + 0.05;
  liftHand(piece, start + wait);
  piece = newHand();
  return start;
}

// Build one soft piano note. A string shakes at its own frequency and, more quietly, at about
// 2, 3, 4... times that. These "overtones" make it sound like a piano and not like a beep.
// Returns its waves, so that they can be stopped.
const noteLength = (hertz) => Math.min(4, 3.2 * Math.sqrt(220 / hertz)); // low strings ring longer

function buildNote(engine, hertz, start, output) {
  const waves = [];
  for (let n = 1; n <= 6; n++) {
    const wave = engine.createOscillator(); // a sine wave
    const volume = engine.createGain();
    const peak = 0.3 / n ** 1.9; // quiet overtones give a warm, round sound
    const end = start + noteLength(hertz) / n ** 0.6; // high overtones die away first

    // Piano strings are stiff, which makes each overtone slightly higher than n times.
    wave.frequency.value = hertz * n * Math.sqrt(1 + 0.0004 * n * n);

    // Rise gently instead of all at once, drop a little, then ring on quietly.
    volume.gain.setValueAtTime(SILENT, start);
    volume.gain.linearRampToValueAtTime(peak, start + 0.025);
    volume.gain.exponentialRampToValueAtTime(peak * 0.4, start + (end - start) * 0.25);
    volume.gain.exponentialRampToValueAtTime(SILENT, end);

    wave.connect(volume).connect(output);
    wave.start(start);
    wave.stop(end);
    waves.push(wave);
  }
  return waves;
}

// Building six waves for every note is a lot of work, and with many notes the sound crackled.
// So the first time a note is played it is also recorded, and after that the recording is used.
const recordings = {};

async function recordNote(hertz) {
  recordings[hertz] = "busy";
  const studio = new OfflineAudioContext(1, noteLength(hertz) * audio.sampleRate, audio.sampleRate);
  buildNote(studio, hertz, 0, studio.destination);
  recordings[hertz] = await studio.startRendering();
}

// loudness: 1 for a single note, less when many notes overlap.
function playNote(hertz, start, loudness = 1, hand = piece) {
  start = Math.max(start, audio.currentTime + 0.01); // a note that begins halfway is a "pop"
  const volume = audio.createGain();
  volume.gain.value = loudness;
  volume.connect(hand);

  if (recordings[hertz] instanceof AudioBuffer) {
    const player = audio.createBufferSource();
    player.buffer = recordings[hertz];
    player.connect(volume);
    player.start(start);
    hand.waves.push(player);
  } else {
    hand.waves.push(...buildNote(audio, hertz, start, volume));
    if (!recordings[hertz]) recordNote(hertz);
  }
}

// ---------- 2. From marks to notes ----------
const SCALE = [0, 2, 4, 7, 9]; // five notes that sound good in any order (pentatonic)
const LOWEST = 110;            // an A, in vibrations per second (hertz)

// Step 0 is the low A. An octave up doubles the frequency, and an octave has 12 equal
// semitones, which is where 2 ** (semitones / 12) comes from.
function scaleNote(step) {
  return LOWEST * 2 ** (SCALE[step % 5] / 12 + Math.floor(step / 5));
}

// A higher mark is a higher note: 40 is the low A, and every 3 marks is one step up.
function markNote(mark) {
  return scaleNote(Math.max(0, Math.round((mark - 40) / 3)));
}

// ---------- 3. The sound switch ----------
const soundSwitch = document.getElementById("sound-switch");
let soundOn = localStorage.getItem("vituoso-sound") === "on"; // remembered on this device

function showSwitch() {
  soundSwitch.setAttribute("aria-pressed", soundOn);
  soundSwitch.querySelector("span").textContent = soundOn ? "Sound: on" : "Sound: off";
  soundSwitch.querySelector("use").setAttribute("href", `/static/icons.svg?v=3#sound-${soundOn ? "on" : "off"}`);
}

soundSwitch.addEventListener("click", () => {
  soundOn = !soundOn;
  localStorage.setItem("vituoso-sound", soundOn ? "on" : "off");
  showSwitch();
  if (!soundOn) {
    stopPiece();
    ringing.forEach((hand) => liftHand(hand, audio.currentTime));
    return;
  }
  // Proof that it works: the header's strings are strummed, and heard.
  const start = newPiece();
  for (let i = 0; i < 5; i++) playNote(stringNote(i), start + i * 0.07, 0.5);
  strum(); // in strings.js
});
showSwitch();

// Wake the sound up when the mouse goes down. That is a moment before the click itself, so
// the first note after a refresh is not swallowed.
for (const press of ["pointerdown", "keydown"]) {
  addEventListener(press, () => { if (soundOn) wakeAudio(); }, true);
}

// ---------- 4. What plays when ----------
let timers = []; // for lighting up the notes on the screen

// Play some notes on the page. Each one lights up and shakes a string in the header, also
// when the sound is off. times: when each note starts, in seconds from now.
function playMarks(notes, times, quiet = !soundOn) {
  timers.forEach(clearTimeout);
  timers = [];
  document.querySelectorAll(".sounding").forEach((note) => note.classList.remove("sounding"));
  if (!notes.length) return;

  const start = quiet ? 0 : newPiece(times[0]);
  notes.forEach((note, i) => {
    const mark = Number(note.dataset.mark);
    if (!quiet) playNote(markNote(mark), start + times[i], 0.8);
    timers.push(setTimeout(() => {
      note.classList.add("sounding");
      const string = Math.round((100 - mark) / 15); // the best marks shake the top string
      pluckString(Math.max(0, Math.min(4, string)), 0.3 + 0.1 * i, 8);
    }, times[i] * 1000));
    timers.push(setTimeout(() => note.classList.remove("sounding"), times[i] * 1000 + 450));
  });
}

// Changing tab: six quick, quiet notes while the piano keys lift off the screen. They run
// up when moving to a later tab, and down when going back. page.js calls this.
function playTabSound(goingBack) {
  strum(9);
  if (!soundOn) return;
  const start = newPiece();
  for (let i = 0; i < 6; i++) {
    playNote(scaleNote(6 + (goingBack ? 5 - i : i)), start + i * 0.07, 0.35);
  }
}

// The semester keys are one octave, C D E F G A B C, so each has its own note.
const OCTAVE = [0, 2, 4, 5, 7, 9, 11, 12]; // semitones above the first C
function playSemester(number) {
  pluckString((number - 1) % 5, number / 9, 12);
  if (soundOn) playNote(261.63 * 2 ** (OCTAVE[number - 1] / 12), newPiece(), 0.9);
}

// The header's strings. The top one is the highest. strings.js calls this when one is played.
// Each string has its own hand, because a string that is played again stops its old note, as
// on a real guitar. It also leaves the tune that is playing alone.
const stringNote = (number) => scaleNote(12 - number);
const ringing = [];
function playString(number) {
  // Browsers only allow sound after a click, and moving the mouse is not one.
  if (!soundOn || !navigator.userActivation?.hasBeenActive) return;
  wakeAudio();
  liftHand(ringing[number], audio.currentTime);
  ringing[number] = newHand();
  playNote(stringNote(number), audio.currentTime + 0.02, 0.4, ringing[number]);
}

// Play the notes in a new result together with its picture: each one is heard when its own
// animation in style.css begins. A slow device may need a while to draw the first frame,
// and the music should not run ahead of it, so this waits until everything is ready.
async function playWithPicture(result, selector, quiet) {
  const movements = result.getAnimations({ subtree: true });
  await Promise.allSettled(movements.map((movement) => movement.ready));
  if (!result.isConnected) return; // a newer result has already replaced this one
  const notes = [...result.querySelectorAll(selector)];
  playMarks(notes, startTimes(notes), quiet);
}

// When the animation of each note begins, in seconds.
function startTimes(notes) {
  return notes.map((note, i) => {
    const [movement] = note.getAnimations();
    return movement ? movement.effect.getTiming().delay / 1000 : i * 0.2;
  });
}

// Sigma's curve. The students fall to six soft notes going down, and then the cutoffs are
// heard from E up to S as the light passes them. The class's own marks set the rhythm:
// cutoffs that are close together follow each other quickly.
async function playCurve(bell, quiet = !soundOn) {
  bell.classList.remove("waiting"); // starts the animations
  await playWithPicture(bell, ".cutoff-note", quiet);
  if (quiet || calm || !bell.isConnected) return;
  for (let i = 0; i < 6; i++) playNote(scaleNote(15 - i), audio.currentTime + 0.05 + i * 0.09, 0.16);
}

// Clicking the subject that is already open plays it again. pins.js calls this.
function replayCurve() {
  const bell = document.querySelector("#cutoffs-result .bell");
  if (!bell) return;
  const copy = bell.cloneNode(true); // a new copy starts its animations from the beginning
  bell.replaceWith(copy);
  showCurve(copy);
}

// Play a curve once it is on the screen. If it is further down the page, the visitor still
// hears their click right away, and the picture then plays silently when they get there.
function showCurve(bell) {
  bell.classList.add("waiting");
  const box = bell.getBoundingClientRect(); // all 0 if another tab is open
  const isBelow = box.height > 0 && (box.top + 0.4 * box.height > innerHeight || box.bottom - 0.4 * box.height < 0);
  if (isBelow && soundOn) {
    const notes = [...bell.querySelectorAll(".cutoff-note")];
    const times = startTimes(notes);
    playMarks(notes, times.map((time) => time - times[0]));
  }
  whenSeen(bell, () => playCurve(bell, !soundOn || isBelow), 0.4);
}

// Sigma: see showCurve. The first prediction loads with the page, so it only makes a sound if
// the visitor has clicked something by the time they reach it.
// Where do I stand: one note for each key as it drops. GPA: one note for each course.
let firstPrediction = true;
document.body.addEventListener("htmx:afterSwap", (event) => {
  const result = event.detail.target;
  if (result.id === "cutoffs-result") {
    const isFirst = firstPrediction;
    firstPrediction = false;
    const bell = result.querySelector(".bell");
    if (!bell) return; // this course has no prediction
    if (!isFirst) return showCurve(bell);
    bell.classList.add("waiting");
    whenSeen(bell, () => playCurve(bell, !soundOn || !navigator.userActivation?.hasBeenActive), 0.4);
  } else if (result.id === "standing-result") {
    playWithPicture(result, ".key[data-mark]");
  } else if (result.id === "gpa-result") {
    playWithPicture(result, ".grade-note");
  }
});

// Any note or piano key in a result can also be played by clicking it.
document.addEventListener("pointerdown", (event) => {
  const note = event.target.closest(".cutoff-note, .key[data-mark], .grade-note");
  if (note) playMarks([note], [0]);
});

// Courses: click a course, or choose it with the Tab key and press Enter, to hear its five
// modules. A higher note is a harder module. A line of light moves along with the music.
function playCourse(event) {
  const course = event.target.closest(".course");
  if (event.target.closest("button, label")) return; // pinning or picking a slot, not playing
  if (!course) return;
  playMarks([...course.querySelectorAll(".tune-note")], [0, 0.3, 0.6, 0.9, 1.2]);
  if (calm) return;
  course.querySelector(".playhead").animate(
    [{ left: "10%", opacity: 1 }, { opacity: 1, offset: 0.8 }, { left: "106%", opacity: 0 }],
    { duration: 1440 }, // 300 for each of the 20% steps between two notes
  );
}
document.addEventListener("click", playCourse);
document.addEventListener("keydown", (event) => {
  if (event.key === "Enter") playCourse(event);
});
