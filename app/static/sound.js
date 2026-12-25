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
  if (!soundOn) return stopPiece();
  // Proof that it works: the header's strings are strummed, and heard.
  const start = newPiece();
  for (let i = 0; i < 5; i++) playNote(stringNote(i), start + i * 0.07, 0.5);
  strum(); // in strings.js
});
showSwitch();

// ---------- 4. What plays when ----------
let timers = []; // for lighting up the notes on the screen

// Play some notes on the page. Each one lights up and shakes a string in the header, also
// when the sound is off. times: when each note starts, in seconds from now.
function playMarks(notes, times, quiet = !soundOn) {
  timers.forEach(clearTimeout);
  timers = [];
  document.querySelectorAll(".sounding").forEach((note) => note.classList.remove("sounding"));
  if (!notes.length) return;

  const start = quiet ? 0 : newPiece();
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
const stringNote = (number) => scaleNote(12 - number);
function playString(number) {
  // Browsers only allow sound after a click, and moving the mouse is not one.
  if (!soundOn || !navigator.userActivation?.hasBeenActive) return;
  if (!piece) newPiece();
  playNote(stringNote(number), audio.currentTime + 0.01, 0.45);
}

// Play the notes in a new result together with its picture: each one is heard when its own
// animation in style.css begins. A slow device may need a while to draw the first frame,
// and the music should not run ahead of it, so this waits until everything is ready.
async function playWithPicture(result, selector, quiet) {
  const movements = result.getAnimations({ subtree: true });
  await Promise.allSettled(movements.map((movement) => movement.ready));
  const notes = [...result.querySelectorAll(selector)];
  const times = notes.map((note, i) => {
    const [movement] = note.getAnimations();
    return movement ? movement.effect.getTiming().delay / 1000 : i * 0.2;
  });
  playMarks(notes, times, quiet);
}

// Sigma: the cutoffs from E up to S, as the light passes them. The class's own marks set the
// rhythm: cutoffs that are close together are heard quickly after each other. It waits until
// the curve is on the screen. The first prediction loads with the page, before the visitor
// has done anything, so it stays quiet.
// Where do I stand: one note for each key as it drops. GPA: one note for each course.
let firstPrediction = true;
document.body.addEventListener("htmx:afterSwap", (event) => {
  const result = event.detail.target;
  if (result.id === "cutoffs-result") {
    const quiet = firstPrediction || !soundOn;
    firstPrediction = false;
    const bell = result.querySelector(".bell");
    if (!bell) return; // this course has no prediction
    bell.classList.add("waiting");
    whenSeen(bell, () => {
      bell.classList.remove("waiting");
      playWithPicture(bell, ".cutoff-note", quiet);
    }, 0.4);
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
