import { ChevronLeft } from "lucide-react";
import { useEffect, useState } from "react";
import { Panel } from "@/components/madeira/bits";
import { bootLog, graphicsLabel } from "@/lib/madeira/model";
import { useMadeira } from "@/lib/madeira/store";

const PAD = ["↑", "↓", "←", "→", "A", "B", "X", "Y"] as const;

export function Session({ id, onBack }: { id: string; onBack: () => void }) {
  const game = useMadeira((s) => s.games.find((g) => g.id === id));
  const ios = useMadeira((s) => s.ios);
  const touch = useMadeira((s) => s.touch);
  const controller = useMadeira((s) => s.controller);
  const memoryPlus = useMadeira((s) => s.memoryPlus);
  const steamOnline = useMadeira((s) => s.steamOnline);
  const muted = useMadeira((s) => s.muted);
  const [shown, setShown] = useState(0);
  const [inputs, setInputs] = useState<string[]>([]);

  const lines = game ? bootLog(game, { ios, memoryPlus, steamOnline }) : [];

  useEffect(() => {
    if (!lines.length) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduce) {
      setShown(lines.length);
      return;
    }
    if (shown >= lines.length) return;
    const t = window.setTimeout(() => setShown((n) => n + 1), 220);
    return () => window.clearTimeout(t);
  }, [shown, lines.length]);

  if (!game) {
    return (
      <div className="flex flex-col gap-4">
        <button type="button" className="btn btn-quiet self-start" onClick={onBack}>
          <ChevronLeft className="h-4 w-4" aria-hidden />
          Back
        </button>
        <p className="text-muted">That game is gone.</p>
      </div>
    );
  }

  const ready = shown >= lines.length;
  const offline = game.store === "Steam" && !steamOnline;

  return (
    <div className="flex flex-col gap-5">
      <button type="button" className="btn btn-quiet self-start" onClick={onBack}>
        <ChevronLeft className="h-4 w-4" aria-hidden />
        Game
      </button>
      <header>
        <p className="text-xs font-medium tracking-widest text-muted uppercase">
          {ready ? "In the prefix" : "Starting"}
        </p>
        <h1 className="font-display text-4xl leading-tight tracking-tight">{game.title}</h1>
        <p className="mt-3 max-w-prose text-muted">
          {offline
            ? "Steam is offline. A game that does not need the client can still start from its executable."
            : "Live log from the iOS 18 start. The debugger is already gone. No script is loaded."}
        </p>
      </header>

      <div className="overflow-hidden rounded-card border border-line bg-surface">
        <div className="flex items-center justify-between border-b border-line px-4 py-3 text-sm">
          <span className="font-medium">{ready ? "Window ready" : "Starting JIT"}</span>
          <span className="text-muted">{muted ? "Muted" : graphicsLabel(game.graphics)}</span>
        </div>
        <div className="grid min-h-48 place-items-center bg-bg px-6 py-10 text-center">
          <div>
            <p className="font-display text-6xl leading-none">{game.title.slice(0, 1)}</p>
            <p className="mt-3 text-sm text-muted">
              {ready
                ? "On a signed iPhone the game replaces this window. FEX is not running in the preview."
                : "Attaching is already finished. Wine is opening the executable."}
            </p>
          </div>
        </div>
      </div>

      <Panel>
        <h2 className="font-medium">Live log</h2>
        <ol className="mt-3 space-y-1 text-sm" aria-live="polite">
          {lines.slice(0, shown).map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ol>
        {inputs.length ? (
          <ul className="mt-3 space-y-1 text-sm text-muted">
            {inputs.slice(-6).map((line, index) => (
              <li key={`${line}-${index}`}>{line}</li>
            ))}
          </ul>
        ) : null}
      </Panel>

      {touch ? (
        <Panel>
          <h2 className="font-medium">Touch</h2>
          <p className="mt-1 text-sm text-muted">
            {controller
              ? game.padAsMouse
                ? "The pad is mapped to mouse and keyboard for this game. Touch stays as a fallback."
                : "Touch is on until a Bluetooth pad takes over."
              : "No pad. Touch is the control."}
          </p>
          <div className="mt-3 grid grid-cols-4 gap-2">
            {PAD.map((key) => (
              <button
                key={key}
                type="button"
                className="btn btn-quiet"
                onClick={() => setInputs((list) => [...list, `input     ${key}`])}
              >
                {key}
              </button>
            ))}
          </div>
        </Panel>
      ) : (
        <p className="text-sm text-muted">Touch controls are off. A Bluetooth controller is the input.</p>
      )}

      <button type="button" className="btn btn-primary self-start" onClick={onBack}>
        Quit
      </button>
    </div>
  );
}
