import { Cpu, Ellipsis, Leaf, Library, Monitor, ShoppingBag } from "lucide-react";
import { useEffect, useState } from "react";
import { AddGame } from "@/components/madeira/add-game";
import { Desktop } from "@/components/madeira/desktop";
import { Detail } from "@/components/madeira/detail";
import { JitDesk } from "@/components/madeira/jit";
import { Library as GameLibrary } from "@/components/madeira/library";
import { More, type MorePage } from "@/components/madeira/more";
import { Session } from "@/components/madeira/session";
import { Stores } from "@/components/madeira/stores";
import { useMadeira } from "@/lib/madeira/store";
import { cn } from "@/lib/utils";

type Tab = "library" | "store" | "desk" | "jit" | "more";
type Screen =
  | { name: "tabs"; tab: Tab }
  | { name: "detail"; id: string }
  | { name: "session"; id: string };

const TABS: { id: Tab; label: string; icon: typeof Library }[] = [
  { id: "library", label: "Library", icon: Library },
  { id: "store", label: "Store", icon: ShoppingBag },
  { id: "desk", label: "Desk", icon: Monitor },
  { id: "jit", label: "JIT", icon: Cpu },
  { id: "more", label: "More", icon: Ellipsis },
];

export function Desk() {
  const seenIntro = useMadeira((s) => s.seenIntro);
  const dismissIntro = useMadeira((s) => s.dismissIntro);
  const jitOn = useMadeira((s) => s.jitOn);
  const ios = useMadeira((s) => s.ios);
  const games = useMadeira((s) => s.games);
  const [screen, setScreen] = useState<Screen>({ name: "tabs", tab: "library" });
  const [adding, setAdding] = useState(false);
  const [pendingId, setPendingId] = useState<string | null>(null);
  const [morePage, setMorePage] = useState<MorePage>("hub");

  const tab = screen.name === "tabs" ? screen.tab : null;
  const pending = games.find((g) => g.id === pendingId);

  useEffect(() => {
    void useMadeira.persist.rehydrate();
  }, []);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") setAdding(false);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  function goTab(next: Tab) {
    if (next === "more") setMorePage("hub");
    setScreen({ name: "tabs", tab: next });
  }

  function play(id: string) {
    if (!jitOn) {
      setPendingId(id);
      goTab("jit");
      return;
    }
    setPendingId(null);
    setScreen({ name: "session", id });
  }

  return (
    <div className="min-h-screen bg-bg text-fg">
      <aside className="fixed inset-y-0 left-0 z-20 hidden w-60 flex-col border-r border-line bg-surface px-4 py-6 lg:flex">
        <Brand ios={ios} jitOn={jitOn} />
        <nav className="mt-8 flex flex-col gap-1" aria-label="Sections">
          {TABS.map((item) => (
            <button
              key={item.id}
              type="button"
              className={cn(
                "flex min-h-11 items-center gap-3 rounded-2xl px-3 text-left font-medium",
                tab === item.id ? "bg-raised text-fg" : "text-muted",
              )}
              onClick={() => goTab(item.id)}
              aria-current={tab === item.id ? "page" : undefined}
            >
              <item.icon className="h-4 w-4" aria-hidden />
              {item.label}
            </button>
          ))}
        </nav>
        <p className="mt-auto text-xs leading-relaxed text-muted">
          iOS 18 classic JIT. The debugger leaves. madeira-jit.js is not in this build.
        </p>
      </aside>

      <div className="lg:pl-60">
        <div className="mx-auto flex min-h-screen w-full max-w-3xl flex-col px-4 pt-5 pb-28 lg:px-8 lg:pt-8 lg:pb-16">
          <div className="mb-6 flex items-center justify-between lg:hidden">
            <Brand ios={ios} jitOn={jitOn} compact />
          </div>
          {screen.name === "tabs" && screen.tab === "library" ? (
            <GameLibrary
              onOpen={(id) => setScreen({ name: "detail", id })}
              onPlay={play}
              onAdd={() => setAdding(true)}
            />
          ) : null}
          {screen.name === "tabs" && screen.tab === "store" ? <Stores /> : null}
          {screen.name === "tabs" && screen.tab === "desk" ? (
            <Desktop onOpen={(id) => setScreen({ name: "detail", id })} />
          ) : null}
          {screen.name === "tabs" && screen.tab === "jit" ? (
            <JitDesk
              followup={
                pending
                  ? {
                      title: pending.title,
                      onPlay: () => {
                        setPendingId(null);
                        setScreen({ name: "session", id: pending.id });
                      },
                    }
                  : undefined
              }
            />
          ) : null}
          {screen.name === "tabs" && screen.tab === "more" ? <More page={morePage} onPage={setMorePage} /> : null}
          {screen.name === "detail" ? (
            <Detail id={screen.id} onBack={() => goTab("library")} onPlay={() => play(screen.id)} />
          ) : null}
          {screen.name === "session" ? (
            <Session id={screen.id} onBack={() => setScreen({ name: "detail", id: screen.id })} />
          ) : null}
        </div>
      </div>

      <nav
        className="safe-bottom fixed inset-x-0 bottom-0 z-20 border-t border-line bg-surface lg:hidden"
        aria-label="Sections"
      >
        <div className="mx-auto grid max-w-lg grid-cols-5">
          {TABS.map((item) => (
            <button
              key={item.id}
              type="button"
              className={cn(
                "flex min-h-14 flex-col items-center justify-center gap-1 text-xs font-medium",
                tab === item.id ? "text-primary" : "text-muted",
              )}
              onClick={() => goTab(item.id)}
              aria-current={tab === item.id ? "page" : undefined}
            >
              <item.icon className="h-5 w-5" aria-hidden />
              {item.label}
            </button>
          ))}
        </div>
      </nav>

      {adding ? <AddGame onClose={() => setAdding(false)} /> : null}
      {!seenIntro ? (
        <Intro
          onJit={() => {
            dismissIntro();
            goTab("jit");
          }}
          onLibrary={() => {
            dismissIntro();
            goTab("library");
          }}
        />
      ) : null}
    </div>
  );
}

function Brand({ ios, jitOn, compact = false }: { ios: string; jitOn: boolean; compact?: boolean }) {
  return (
    <div className="flex items-center gap-3">
      <span className="grid h-10 w-10 place-items-center rounded-2xl bg-primary text-primary-fg">
        <Leaf className="h-5 w-5" aria-hidden />
      </span>
      <span>
        <span className={cn("block font-display leading-none tracking-tight", compact ? "text-2xl" : "text-3xl")}>
          Madeira
        </span>
        <span className="text-xs text-muted">
          iOS {ios} · {jitOn ? "JIT on" : "JIT off"}
        </span>
      </span>
    </div>
  );
}

function Intro({ onJit, onLibrary }: { onJit: () => void; onLibrary: () => void }) {
  return (
    <div className="fixed inset-0 z-40 flex items-end justify-center bg-bg/90 p-3 sm:items-center">
      <div
        className="w-full max-w-lg rounded-card border border-line bg-surface p-6"
        role="dialog"
        aria-modal="true"
        aria-labelledby="intro-title"
      >
        <p className="text-xs font-medium tracking-widest text-muted uppercase">iOS 18</p>
        <h2 id="intro-title" className="mt-2 font-display text-4xl leading-tight tracking-tight">
          Windows games, the older JIT.
        </h2>
        <p className="mt-3 text-muted">
          iOS 26 has to keep a debugger script attached for the whole session. iOS 18 does not. One attach
          sets CS_DEBUGGED, the debugger leaves, and FEX writes its own code.
        </p>
        <div className="mt-6 flex flex-col gap-2 sm:flex-row">
          <button type="button" className="btn btn-primary flex-1" onClick={onJit}>
            Set up JIT
          </button>
          <button type="button" className="btn btn-quiet flex-1" onClick={onLibrary}>
            Open the library
          </button>
        </div>
      </div>
    </div>
  );
}
