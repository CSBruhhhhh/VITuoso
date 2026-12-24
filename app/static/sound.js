// The piano. Every sound is calculated here, so there are no audio files.
//
// It only plays after the visitor turns on the Sound switch, so nobody is surprised in a
// quiet room. Then it follows what they do: change tab, pick a subject, calculate.

// ---------- 1. The piano ----------
const SILENT = 0.0001; // browsers cannot fade a sound to exactly 0 on a curve

let audio;    // the browser's sound engine, made on the first click
let speakers; // where all sound goes in the end
let room;     // adds an echo, so it sounds like a piano in a room
let piece;    // the notes being played now. Turning this down silences all of them

// Return random noise that fades out, as a sound the browser can play.
function fadingNoise(seconds) {
  const buffer = audio.createBuffer(1, Math.round(audio.sampleRate * seconds), audio.sampleRate);
  const samples = buffer.getChannelData(0);
  for (let i = 0; i < samples.length; i++) {
    samples[i] = (Math.random() * 2 - 1) * (1 - i / samples.length) ** 3;
  }
  return buffer;
}

function startAudio(engine = new AudioContext()) {
  audio = engine;
  speakers = audio.createDynamicsCompressor(); // stops many notes at once from crackling
  speakers.connect(audio.destination);
  room = audio.createConvolver(); // repeats each sound along the fading noise
  room.buffer = fadingNoise(2.2);
  const echo = audio.createGain();
  echo.gain.value = 0.4;
  room.connect(echo).connect(speakers);
}

// Fade out whatever is playing, so two tunes never overlap.
function stopPiece() {
  if (piece) piece.gain.setTargetAtTime(0, audio.currentTime, 0.08);
  piece = null;
}

// Get ready for a new tune and return the time it should start.
function newPiece() {
  if (!audio) startAudio();
  audio.resume();
  stopPiece();
  piece = audio.createGain();
  piece.connect(speakers);
  piece.connect(room);
  return audio.currentTime + 0.03;
}

// One soft piano note. A string shakes at its own frequency and, more quietly, at about 2,
// 3, 4... times that. These "overtones" make it sound like a piano and not like a beep.
// loudness: 1 for a single note, less when many notes overlap.
function playNote(hertz, start, loudness = 1) {
  const seconds = Math.min(4, 3.2 * Math.sqrt(220 / hertz)); // low strings ring for longer

  for (let n = 1; n <= 6; n++) {
    const wave = audio.createOscillator(); // a sine wave
    const volume = audio.createGain();
    const peak = 0.3 * loudness / n ** 1.9; // quiet overtones give a warm, round sound
    const end = start + seconds / n ** 0.6; // high overtones die away first

    // Piano strings are stiff, which makes each overtone slightly higher than n times.
    wave.frequency.value = hertz * n * Math.sqrt(1 + 0.0004 * n * n);

    // Rise gently instead of all at once, drop a little, then ring on quietly.
    volume.gain.setValueAtTime(SILENT, start);
    volume.gain.linearRampToValueAtTime(peak, start + 0.025);
    volume.gain.exponentialRampToValueAtTime(peak * 0.4, start + (end - start) * 0.25);
    volume.gain.exponentialRampToValueAtTime(SILENT, end);

    wave.connect(volume).connect(piece);
    wave.start(start);
    wave.stop(end);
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
  if (soundOn) playNote(scaleNote(8), newPiece()); // proof that it works
  else stopPiece();
});
showSwitch();

// ---------- 4. What plays when ----------
let timers = []; // for lighting up the notes on the screen

// Play the marks of some notes on the page, one after another, lighting each one up.
// gap: seconds between two notes.
function playMarks(notes, gap) {
  timers.forEach(clearTimeout);
  timers = [];
  document.querySelectorAll(".sounding").forEach((note) => note.classList.remove("sounding"));
  if (!soundOn || !notes.length) return;

  const start = newPiece();
  notes.forEach((note, i) => {
    playNote(markNote(Number(note.dataset.mark)), start + i * gap, 0.8);
    timers.push(setTimeout(() => note.classList.add("sounding"), i * gap * 1000));
    timers.push(setTimeout(() => note.classList.remove("sounding"), (i + 1) * gap * 1000 + 100));
  });
}

// Changing tab: six quick, quiet notes while the piano keys lift off the screen. They run
// up when moving to a later tab, and down when going back. page.js calls this.
function playTabSound(goingBack) {
  if (!soundOn) return;
  const start = newPiece();
  for (let i = 0; i < 6; i++) {
    playNote(scaleNote(6 + (goingBack ? 5 - i : i)), start + i * 0.07, 0.35);
  }
}

// The semester keys are one octave, C D E F G A B C, so each has its own note.
const OCTAVE = [0, 2, 4, 5, 7, 9, 11, 12]; // semitones above the first C
function playSemester(number) {
  if (soundOn) playNote(261.63 * 2 ** (OCTAVE[number - 1] / 12), newPiece(), 0.9);
}

// Play the notes in a new result at the moment its picture starts to move. A slow device
// may need a while to draw the first frame, and the music should not run ahead of it.
async function playWithPicture(result, selector, gap) {
  const movements = result.getAnimations({ subtree: true });
  await Promise.allSettled(movements.map((movement) => movement.ready));
  playMarks(result.querySelectorAll(selector), gap);
}

// Sigma: the cutoffs from E up to S, while the bell curve rises. The first prediction loads
// with the page, before the visitor has done anything, so it stays quiet.
// Where do I stand: one note for each key as it drops. GPA: one note for each course.
let firstPrediction = true;
document.body.addEventListener("htmx:afterSwap", (event) => {
  const result = event.detail.target;
  if (result.id === "cutoffs-result") {
    if (!firstPrediction) playWithPicture(result, ".cutoff-note", 0.3);
    firstPrediction = false;
  } else if (result.id === "standing-result") {
    playWithPicture(result, ".key[data-mark]", 0.18);
  } else if (result.id === "gpa-result") {
    playWithPicture(result, ".grade-note", 0.2);
  }
});

// Courses: click a course, or choose it with the Tab key and press Enter, to hear its five
// modules. A higher note is a harder module.
function playCourse(event) {
  const course = event.target.closest(".course");
  if (event.target.closest("button, label")) return; // pinning or picking a slot, not playing
  if (course) playMarks(course.querySelectorAll(".tune-note"), 0.3);
}
document.addEventListener("click", playCourse);
document.addEventListener("keydown", (event) => {
  if (event.key === "Enter") playCourse(event);
});
