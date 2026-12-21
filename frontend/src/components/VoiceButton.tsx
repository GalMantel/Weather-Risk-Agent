import { Mic, Square } from "lucide-react";
import { useRef, useState } from "react";
import { cx } from "./ui";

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
    <button type="button" onClick={toggle} aria-pressed={listening} title="Voice input" aria-label="Voice input"
      className={cx("relative size-8 rounded-xl grid place-items-center transition-colors cursor-pointer",
        listening ? "bg-critical text-white" : "text-muted hover:text-fg hover:bg-surface-2")}>
      {listening && <span className="absolute inset-0 rounded-xl bg-critical animate-ping opacity-40" />}
      {listening ? <Square className="size-3.5 relative" /> : <Mic className="size-4" />}
    </button>
  );
}

export function speak(text: string) {
  if ("speechSynthesis" in window) {
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(new SpeechSynthesisUtterance(text));
  }
}
