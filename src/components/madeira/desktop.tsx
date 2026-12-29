import { Panel } from "@/components/madeira/bits";
import { Monogram } from "@/components/madeira/bits";
import { useMadeira } from "@/lib/madeira/store";

export function Desktop({ onOpen }: { onOpen: (id: string) => void }) {
  const games = useMadeira((s) => s.games);
  const externalName = useMadeira((s) => s.externalName);
  const volume = useMadeira((s) => s.volume);
  const muted = useMadeira((s) => s.muted);
  const setVolume = useMadeira((s) => s.setVolume);
  const setFlag = useMadeira((s) => s.setFlag);

  return (
    <div className="flex flex-col gap-5">
      <header>
        <p className="text-xs font-medium tracking-widest text-muted uppercase">Prefix</p>
        <h1 className="font-display text-4xl tracking-tight">Desktop</h1>
        <p className="mt-2 text-muted">C:\Users\Madeira · Wine ARM64EC, with WoW64 for 32-bit games.</p>
      </header>

      <Panel>
        <div className="flex items-center justify-between gap-3">
          <h2 className="font-medium">Sound</h2>
          <button
            type="button"
            className={muted ? "btn btn-quiet" : "btn btn-laurel"}
            aria-pressed={!muted}
            onClick={() => setFlag("muted", !muted)}
          >
            {muted ? "Muted" : "On"}
          </button>
        </div>
        <label className="mt-3 block text-sm text-muted" htmlFor="volume">
          Volume {muted ? "(muted)" : volume}
        </label>
        <input
          id="volume"
          className="mt-2 w-full accent-primary"
          type="range"
          min={0}
          max={100}
          value={volume}
          onChange={(e) => setVolume(Number(e.target.value))}
        />
      </Panel>

      <Panel>
        <h2 className="font-medium">Games</h2>
        <ul className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3">
          {games.map((game) => (
            <li key={game.id}>
              <button
                type="button"
                className="row-btn flex w-full items-center gap-3 rounded-2xl bg-bg px-3 py-3 text-left"
                onClick={() => onOpen(game.id)}
              >
                <Monogram title={game.title} tone={game.tone} />
                <span className="min-w-0">
                  <span className="block truncate font-medium">{game.title}</span>
                  <span className="block truncate text-sm text-muted">
                    {game.onExternal && externalName ? "E:" : "C:"}
                    {game.bits === 32 ? " · 32-bit" : ""}
                  </span>
                </span>
              </button>
            </li>
          ))}
        </ul>
      </Panel>

      <Panel>
        <h2 className="font-medium">Drives</h2>
        <ul className="mt-3 space-y-2 text-sm">
          <li>C: · this iPhone · prefix and saves</li>
          <li>{externalName ? `E: · ${externalName}` : "E: · no external drive"}</li>
        </ul>
        <h3 className="mt-4 font-medium">Saves</h3>
        <ul className="mt-2 space-y-2 text-sm text-muted">
          {games.map((game) => (
            <li key={game.id} className="break-all">
              {game.onExternal && externalName ? "E:" : "C:"}
              \Users\Madeira\Documents\{game.title}
              {game.cloud ? " · cloud" : ""}
              {game.mods.length ? ` · ${game.mods.length} mod${game.mods.length === 1 ? "" : "s"}` : ""}
            </li>
          ))}
        </ul>
      </Panel>
    </div>
  );
}
