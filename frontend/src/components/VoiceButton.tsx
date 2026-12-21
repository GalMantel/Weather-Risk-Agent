import { useRef, useState } from "react";

// Minimal typing for the (non-standard) Web Speech API.
interface Recognition {
  lang: string; interimResults: boolean;
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onend: (() => void) | null; onerror: (() => void) | null;
  start(): void; stop(): void;
}
type RecognitionCtor = new () => Recognition;

function getCtor(): RecognitionCtor | undefined {
  const w = window as unknown as { SpeechRecognition?: RecognitionCtor; webkitSpeechRecognition?: RecognitionCtor };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition;
}

export function VoiceButton({ onText }: { onText: (t: string) => void }) {
  const Ctor = getCtor();
  const [listening, setListening] = useState(false);
  const rec = useRef<Recognition | null>(null);
  if (!Ctor) return null; // hidden when unsupported

  const toggle = () => {
    if (listening) { rec.current?.stop(); return; }
    const r = new Ctor();
    r.lang = "en-US";
    r.interimResults = false;
    r.onresult = (e) => onText(e.results[0][0].transcript);
    r.onend = () => setListening(false);
    r.onerror = () => setListening(false);
    rec.current = r;
    setListening(true);
    r.start();
  };
  return (
    <button type="button" onClick={toggle} aria-pressed={listening} title="Voice input">
      {listening ? "Stop" : "Mic"}
    </button>
  );
}

export function speak(text: string) {
  if ("speechSynthesis" in window) window.speechSynthesis.speak(new SpeechSynthesisUtterance(text));
}
