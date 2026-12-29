import { Play, Plus, Search } from "lucide-react";
import { useMemo, useState } from "react";
import { Chip, Monogram } from "@/components/madeira/bits";
import { signatureStatus, type Game, type StoreName } from "@/lib/madeira/model";
import { useMadeira } from "@/lib/madeira/store";

export function Library({
  onOpen,
  onPlay,
  onAdd,
}: {
  onOpen: (id: string) => void;
  onPlay: (id: string) => void;
  onAdd: () => void;
}) {
  const games = useMadeira((s) => s.games);
  const jitOn = useMadeira((s) => s.jitOn);
  const ios = useMadeira((s) => s.ios);
  const signing = useMadeira((s) => s.signing);
  const signedAt = useMadeira((s) => s.signedAt);
  const [query, setQuery] = useState("");
  const [onlyReady, setOnlyReady] = useState(false);
  const [store, setStore] = useState<StoreName | "All">("All");
  const sig = signatureStatus(signing, signedAt, Date.now());
  const stores = useMemo(() => {
    const names = new Set(games.map((g) => g.store));
    return [...names];
  }, [games]);

  const shown = useMemo(() => {
    const q = query.trim().toLowerCase();
    return games.filter((g) => {
      if (store !== "All" && g.store !== store) return false;
      if (onlyReady && !jitOn) return false;
      if (!q) return true;
      return (
        g.title.toLowerCase().includes(q) ||
        g.store.toLowerCase().includes(q) ||
        g.exe.toLowerCase().includes(q)
      );
    });
  }, [games, query, onlyReady, jitOn, store]);

  return (
    <div className="flex flex-col gap-5">
      <header className="flex items-end justify-between gap-4">
        <div>
          <p className="text-xs font-medium tracking-widest text-muted uppercase">iOS {ios}</p>
          <h1 className="font-display text-4xl leading-none tracking-tight">Library</h1>
        </div>
        <button type="button" className="btn btn-primary" onClick={onAdd}>
          <Plus className="h-4 w-4" aria-hidden />
          Add
        </button>
      </header>

      <div className="flex flex-wrap gap-2">
        <Chip tone={jitOn ? "laurel" : "quiet"}>{jitOn ? "JIT on · no script" : "JIT off"}</Chip>
        <Chip tone={sig.kind === "expired" ? "gold" : "quiet"}>
          {sig.kind === "paid"
            ? "Paid certificate"
            : sig.kind === "expired"
              ? "Signature expired"
              : `${sig.days} day${sig.days === 1 ? "" : "s"} left`}
        </Chip>
      </div>

      {sig.kind === "expired" ? (
        <p className="rounded-card border border-line bg-surface px-4 py-3 text-sm text-muted">
          A free Apple ID signs for 7 days. Refresh in SideStore, AltStore, Sideloadly, or Plume.
          Games and saves stay. Mark it refreshed under More.
        </p>
      ) : null}

      <div className="flex gap-2">
        <label className="relative min-w-0 flex-1">
          <span className="sr-only">Search games</span>
          <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-muted" />
          <input
            className="field pl-10"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search the library"
          />
        </label>
        <button
          type="button"
          className={onlyReady ? "btn btn-laurel" : "btn btn-quiet"}
          onClick={() => setOnlyReady((v) => !v)}
          aria-pressed={onlyReady}
        >
          Ready
        </button>
      </div>

      {stores.length > 1 ? (
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            className={store === "All" ? "btn btn-primary" : "btn btn-quiet"}
            aria-pressed={store === "All"}
            onClick={() => setStore("All")}
          >
            All
          </button>
          {stores.map((name) => (
            <button
              key={name}
              type="button"
              className={store === name ? "btn btn-primary" : "btn btn-quiet"}
              aria-pressed={store === name}
              onClick={() => setStore(name)}
            >
              {name}
            </button>
          ))}
        </div>
      ) : null}

      {shown.length === 0 ? (
        <p className="rounded-card border border-line bg-surface px-4 py-8 text-center text-muted">
          {onlyReady && !jitOn
            ? "Nothing is ready until classic JIT is on."
            : "No games match."}
        </p>
      ) : (
        <ul className="overflow-hidden rounded-card border border-line bg-surface">
          {shown.map((game) => (
            <li key={game.id} className="border-b border-line last:border-b-0">
              <GameRow game={game} onOpen={() => onOpen(game.id)} onPlay={() => onPlay(game.id)} />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function GameRow({ game, onOpen, onPlay }: { game: Game; onOpen: () => void; onPlay: () => void }) {
  return (
    <div className="flex items-center gap-3 px-3 py-3">
      <button type="button" className="row-btn flex min-w-0 flex-1 items-center gap-3 text-left" onClick={onOpen}>
        <Monogram title={game.title} tone={game.tone} />
        <span className="min-w-0">
          <span className="block truncate font-medium">{game.title}</span>
          <span className="block truncate text-sm text-muted">
            {game.store} · {game.bits === 32 ? "WoW64 · " : ""}
            {game.graphics === "dxmt" ? "DXMT" : "D3D12"} · {game.memoryGb} GB
            {game.onExternal ? " · external" : ""}
          </span>
        </span>
      </button>
      <button type="button" className="icon-btn" aria-label={`Play ${game.title}`} onClick={onPlay}>
        <Play className="h-4 w-4" aria-hidden />
      </button>
    </div>
  );
}
