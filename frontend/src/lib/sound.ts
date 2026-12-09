import { useCallback, useSyncExternalStore } from "react";

/**
 * Interface sounds, synthesised with the Web Audio API so there are no audio files to ship.
 * Every sound is a short, soft tone sequence. Sounds are on by default and the choice is saved per browser.
 * Browsers only allow audio after a user gesture, so the context is created and resumed lazily.
 */

export type SoundName =
  | "send"
  | "receive"
  | "notify"
  | "ring"
  | "callStart"
  | "callEnd"
  | "success"
  | "warning"
  | "error"
  | "complete"
  | "tap";

type Note = {
  /** Frequency in Hz. */
  f: number;
  /** Start offset in seconds. */
  at: number;
  /** Duration in seconds. */
  d: number;
  type?: OscillatorType;
  /** Peak gain, 0..1 before the master volume. */
  g?: number;
  /** Glide to this frequency over the note. */
  to?: number;
};

const SOUNDS: Record<SoundName, Note[]> = {
  tap: [{ f: 880, at: 0, d: 0.05, g: 0.5 }],
  send: [{ f: 520, at: 0, d: 0.09, to: 780, g: 0.8 }],
  receive: [
    { f: 660, at: 0, d: 0.16, g: 0.8 },
    { f: 880, at: 0.1, d: 0.26, g: 0.8 },
  ],
  notify: [
    { f: 988, at: 0, d: 0.14, g: 0.7 },
    { f: 1319, at: 0.12, d: 0.3, g: 0.7 },
  ],
  ring: [
    { f: 784, at: 0, d: 0.18, g: 0.8 },
    { f: 659, at: 0.2, d: 0.18, g: 0.8 },
    { f: 784, at: 0.6, d: 0.18, g: 0.8 },
    { f: 659, at: 0.8, d: 0.18, g: 0.8 },
  ],
  callStart: [
    { f: 523, at: 0, d: 0.12, g: 0.8 },
    { f: 784, at: 0.1, d: 0.22, g: 0.8 },
  ],
  callEnd: [
    { f: 784, at: 0, d: 0.12, g: 0.8 },
    { f: 440, at: 0.1, d: 0.26, g: 0.8 },
  ],
  success: [
    { f: 523, at: 0, d: 0.14, g: 0.8 },
    { f: 659, at: 0.1, d: 0.14, g: 0.8 },
    { f: 784, at: 0.2, d: 0.32, g: 0.8 },
  ],
  warning: [
    { f: 587, at: 0, d: 0.16, g: 0.8 },
    { f: 466, at: 0.14, d: 0.3, g: 0.8 },
  ],
  error: [
    { f: 220, at: 0, d: 0.16, type: "triangle", g: 0.9 },
    { f: 165, at: 0.13, d: 0.3, type: "triangle", g: 0.9 },
  ],
  complete: [
    { f: 523, at: 0, d: 0.14, g: 0.8 },
    { f: 659, at: 0.1, d: 0.14, g: 0.8 },
    { f: 784, at: 0.2, d: 0.14, g: 0.8 },
    { f: 1047, at: 0.3, d: 0.5, g: 0.8 },
  ],
};

const STORAGE_KEY = "devsim-sound";
const VOLUME = 0.12;
const listeners = new Set<() => void>();
let context: AudioContext | null = null;

function storedEnabled(): boolean {
  try {
    return localStorage.getItem(STORAGE_KEY) !== "off";
  } catch {
    return true;
  }
}

let enabled = typeof window === "undefined" ? true : storedEnabled();

function audio(): AudioContext | null {
  if (typeof window === "undefined") return null;
  const Ctor = window.AudioContext ?? (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!Ctor) return null;
  context ??= new Ctor();
  if (context.state === "suspended") void context.resume().catch(() => undefined);
  return context;
}

// Unlock audio on the first gesture so later notifications (a message arriving, a call ringing) can be heard.
if (typeof window !== "undefined") {
  const unlock = () => {
    audio();
    window.removeEventListener("pointerdown", unlock);
    window.removeEventListener("keydown", unlock);
  };
  window.addEventListener("pointerdown", unlock);
  window.addEventListener("keydown", unlock);
}

export function playSound(name: SoundName): void {
  if (!enabled) return;
  const ctx = audio();
  if (!ctx || ctx.state !== "running") return;
  const start = ctx.currentTime + 0.01;
  for (const note of SOUNDS[name]) {
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    const t0 = start + note.at;
    const t1 = t0 + note.d;
    osc.type = note.type ?? "sine";
    osc.frequency.setValueAtTime(note.f, t0);
    if (note.to) osc.frequency.exponentialRampToValueAtTime(note.to, t1);
    // A short attack and an exponential tail keep every tone free of clicks.
    gain.gain.setValueAtTime(0.0001, t0);
    gain.gain.exponentialRampToValueAtTime(Math.max(0.0002, (note.g ?? 1) * VOLUME), t0 + 0.012);
    gain.gain.exponentialRampToValueAtTime(0.0001, t1);
    osc.connect(gain).connect(ctx.destination);
    osc.start(t0);
    osc.stop(t1 + 0.02);
  }
}

function setEnabled(next: boolean) {
  enabled = next;
  try {
    localStorage.setItem(STORAGE_KEY, next ? "on" : "off");
  } catch {
    /* the choice still applies for this visit */
  }
  listeners.forEach((listener) => listener());
  if (next) playSound("tap");
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

/** Sound on/off, for the settings controls. */
export function useSoundSetting(): { enabled: boolean; toggle: () => void } {
  const value = useSyncExternalStore(subscribe, () => enabled, () => true);
  const toggle = useCallback(() => setEnabled(!enabled), []);
  return { enabled: value, toggle };
}
