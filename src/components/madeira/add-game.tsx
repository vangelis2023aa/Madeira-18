import { useState } from "react";
import { STORE_IDS, type GameOrigin, type StoreName } from "@/lib/madeira/model";
import { useMadeira } from "@/lib/madeira/store";

const ORIGINS: { id: GameOrigin; label: string }[] = [
  { id: "shelf", label: "A store" },
  { id: "folder", label: "A folder" },
  { id: "zip", label: "A zip" },
  { id: "battlenet", label: "Battle.net" },
];

export function AddGame({ onClose }: { onClose: () => void }) {
  const addGame = useMadeira((s) => s.addGame);
  const [title, setTitle] = useState("");
  const [store, setStore] = useState<StoreName>("Steam");
  const [origin, setOrigin] = useState<GameOrigin>("shelf");
  const [exe, setExe] = useState("");
  const [blurb, setBlurb] = useState("");
  const [bits, setBits] = useState<32 | 64>(64);
  const [error, setError] = useState<string | null>(null);

  const stores = origin === "shelf" ? STORE_IDS.filter((name) => name !== "Local") : (["Local"] as const);
  const chosen: StoreName = origin === "shelf" ? store : "Local";

  function save() {
    if (!title.trim()) {
      setError("Give the game a name.");
      return;
    }
    addGame({
      title,
      store: chosen,
      exe,
      blurb:
        blurb.trim() ||
        (origin === "battlenet"
          ? "Battle.net install. Starts from the copied folder."
          : origin === "zip"
            ? "Unpacked from a zip on this iPhone."
            : origin === "folder"
              ? "Copied from a folder."
              : "Added from a store you own."),
      bits,
      origin,
    });
    onClose();
  }

  return (
    <div className="fixed inset-0 z-30 flex items-end justify-center bg-bg/80 p-3 sm:items-center" role="presentation">
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="add-title"
        className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-card border border-line bg-surface p-5"
      >
        <h2 id="add-title" className="font-display text-3xl tracking-tight">
          Add a game
        </h2>
        <p className="mt-1 text-sm text-muted">From a store, a folder, a zip, or Battle.net. Only the launch ticket is kept here.</p>
        <p className="mt-4 text-sm font-medium">Where it came from</p>
        <div className="mt-2 flex flex-wrap gap-2">
          {ORIGINS.map((item) => (
            <button
              key={item.id}
              type="button"
              className={origin === item.id ? "btn btn-primary" : "btn btn-quiet"}
              aria-pressed={origin === item.id}
              onClick={() => setOrigin(item.id)}
            >
              {item.label}
            </button>
          ))}
        </div>
        <label className="mt-4 block text-sm font-medium" htmlFor="game-title">
          Name
        </label>
        <input id="game-title" className="field mt-2" value={title} onChange={(e) => setTitle(e.target.value)} />
        {origin === "shelf" ? (
          <>
            <p className="mt-4 text-sm font-medium">Store</p>
            <div className="mt-2 flex flex-wrap gap-2">
              {stores.map((name) => (
                <button
                  key={name}
                  type="button"
                  className={store === name ? "btn btn-primary" : "btn btn-quiet"}
                  onClick={() => setStore(name)}
                  aria-pressed={store === name}
                >
                  {name}
                </button>
              ))}
            </div>
          </>
        ) : (
          <p className="mt-4 text-sm text-muted">
            {origin === "battlenet"
              ? "Point this at the game folder Battle.net already copied. The launcher itself is not required to start."
              : "The files stay in the prefix on this iPhone."}
          </p>
        )}
        <p className="mt-4 text-sm font-medium">Windows build</p>
        <div className="mt-2 flex gap-2">
          {([64, 32] as const).map((value) => (
            <button
              key={value}
              type="button"
              className={bits === value ? "btn btn-laurel" : "btn btn-quiet"}
              aria-pressed={bits === value}
              onClick={() => setBits(value)}
            >
              {value === 32 ? "32-bit" : "64-bit"}
            </button>
          ))}
        </div>
        <label className="mt-4 block text-sm font-medium" htmlFor="game-exe">
          Windows path
        </label>
        <input
          id="game-exe"
          className="field mt-2 text-sm"
          value={exe}
          placeholder="C:\Games\…\game.exe"
          onChange={(e) => setExe(e.target.value)}
          spellCheck={false}
        />
        <label className="mt-4 block text-sm font-medium" htmlFor="game-note">
          Note
        </label>
        <input id="game-note" className="field mt-2" value={blurb} onChange={(e) => setBlurb(e.target.value)} />
        {error ? <p className="mt-3 text-sm text-primary">{error}</p> : null}
        <div className="mt-5 flex gap-2">
          <button type="button" className="btn btn-primary flex-1" onClick={save}>
            Add to library
          </button>
          <button type="button" className="btn btn-quiet flex-1" onClick={onClose}>
            Cancel
          </button>
        </div>
      </div>
    </div>
  );
}
