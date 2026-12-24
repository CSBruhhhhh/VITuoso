// "Play the notes": hear the five cutoffs. A higher cutoff is a higher note.
// It only makes a sound when the button is clicked.

const SCALE = [0, 2, 4, 7, 9]; // five notes that sound good in any order (pentatonic)
const LOWEST = 130.81;         // a low C, in vibrations per second (hertz)
const GAP = 0.32;              // seconds between two notes

const playButton = document.getElementById("play-notes");
let audio; // made on the first click, because browsers block sound before that

// Turn a mark into a frequency. Mark 50 is the low C, and every 3 marks is one step up
// the scale. A sound goes up one octave each time its frequency doubles, and an octave
// has 12 equal steps, which is where 2 ** (semitones / 12) comes from.
function frequency(mark) {
  const step = Math.max(0, Math.round((mark - 50) / 3));
  const semitones = SCALE[step % 5] + 12 * Math.floor(step / 5);
  return LOWEST * 2 ** (semitones / 12);
}

// Play one sound wave that starts loud and fades away, like a piano string.
function playNote(hertz, start) {
  const wave = audio.createOscillator();
  const volume = audio.createGain();
  wave.type = "triangle";
  wave.frequency.value = hertz;
  volume.gain.setValueAtTime(0.25, start);
  volume.gain.exponentialRampToValueAtTime(0.001, start + 0.9);
  wave.connect(volume).connect(audio.destination);
  wave.start(start);
  wave.stop(start + 0.9);
}

playButton.addEventListener("click", () => {
  const notes = document.querySelectorAll("#bell .cutoff-note");
  if (!notes.length) return; // no prediction on the page yet

  audio ??= new AudioContext();
  audio.resume();
  playButton.disabled = true;
  notes.forEach((note, i) => {
    playNote(frequency(Number(note.dataset.mark)), audio.currentTime + i * GAP);
    setTimeout(() => note.classList.add("sounding"), i * GAP * 1000);
    setTimeout(() => note.classList.remove("sounding"), (i + 1) * GAP * 1000 + 100);
  });
  setTimeout(() => (playButton.disabled = false), notes.length * GAP * 1000 + 200);
});
