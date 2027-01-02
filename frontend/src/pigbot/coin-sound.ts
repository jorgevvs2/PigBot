let audio: AudioContext | null = null;

/** Browsers only allow sound after a press, so call this from one. */
export function unlockSound() {
  try {
    audio ??= new AudioContext();
    void audio.resume();
  } catch {
    // Without sound, the coin still falls.
  }
}

/** One or two small taps of metal, the second one higher. */
export function playCoin(soft: boolean) {
  if (audio?.state !== "running") return;
  const output = audio.createGain();
  output.gain.value = soft ? 0.25 : 0.6;
  output.connect(audio.destination);
  const taps = soft
    ? [{ at: 0, pitch: 1180, volume: 0.7, length: 0.14 }]
    : [
        { at: 0, pitch: 1480, volume: 0.6, length: 0.16 },
        { at: 0.075, pitch: 1976, volume: 1, length: 0.75 },
      ];
  const overtones = [
    { times: 1, volume: 0.55, length: 1 },
    { times: 2.01, volume: 0.22, length: 0.7 },
    { times: 2.76, volume: 0.16, length: 0.45 },
    { times: 5.4, volume: 0.07, length: 0.2 },
  ];
  for (const tap of taps) {
    for (const tone of overtones) {
      const oscillator = audio.createOscillator();
      const gain = audio.createGain();
      const start = audio.currentTime + tap.at;
      const end = start + tap.length * tone.length;
      oscillator.frequency.value = tap.pitch * tone.times;
      gain.gain.setValueAtTime(0, start);
      gain.gain.linearRampToValueAtTime(tone.volume * tap.volume, start + 0.004);
      gain.gain.exponentialRampToValueAtTime(0.0005, end);
      oscillator.connect(gain).connect(output);
      oscillator.start(start);
      oscillator.stop(end + 0.02);
    }
  }
}
