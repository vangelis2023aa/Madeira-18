import { ChevronLeft, Trash2 } from "lucide-react";
import { useMemo, useState } from "react";
import { Panel } from "@/components/madeira/bits";
import {
  FIXES,
  LANGUAGES,
  graphicsLabel,
  type GraphicsApi,
  type SteamTarget,
} from "@/lib/madeira/model";
import { useMadeira } from "@/lib/madeira/store";

const MEMORY = [2, 3, 4, 6, 8];
const CAPS = [0, 30, 60, 120] as const;
const TARGETS: { id: SteamTarget; label: string }[] = [
  { id: "game", label: "The game" },
  { id: "client", label: "Steam first" },
  { id: "skip", label: "Skip launcher" },
];

export function Detail({
  id,
  onBack,
  onPlay,
}: {
  id: string;
  onBack: () => void;
  onPlay: () => void;
}) {
  const game = useMadeira((s) => s.games.find((g) => g.id === id));
  const updateGame = useMadeira((s) => s.updateGame);
  const removeGame = useMadeira((s) => s.removeGame);
  const addMod = useMadeira((s) => s.addMod);
  const removeMod = useMadeira((s) => s.removeMod);
  const resetGame = useMadeira((s) => s.resetGame);
  const addReport = useMadeira((s) => s.addReport);
  const externalName = useMadeira((s) => s.externalName);
  const jitOn = useMadeira((s) => s.jitOn);
  const [confirm, setConfirm] = useState(false);
  const [mod, setMod] = useState("");
  const [query, setQuery] = useState("");
  const [help, setHelp] = useState("");
  const [note, setNote] = useState<string | null>(null);

  const fixes = useMemo(() => {
    const q = query.trim().toLowerCase();
    return FIXES.filter((fix) => !q || fix.title.toLowerCase().includes(q) || fix.detail.toLowerCase().includes(q));
  }, [query]);

  if (!game) {
    return (
      <div className="flex flex-col gap-4">
        <button type="button" className="btn btn-quiet self-start" onClick={onBack}>
          <ChevronLeft className="h-4 w-4" aria-hidden />
          Library
        </button>
        <p className="text-muted">That game is no longer in the library.</p>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-5">
      <button type="button" className="btn btn-quiet self-start" onClick={onBack}>
        <ChevronLeft className="h-4 w-4" aria-hidden />
        Library
      </button>

      <header>
        <p className="text-xs font-medium tracking-widest text-muted uppercase">
          {game.store}
          {game.origin === "folder" ? " · folder" : ""}
          {game.origin === "zip" ? " · zip" : ""}
          {game.origin === "battlenet" ? " · Battle.net" : ""}
        </p>
        <h1 className="font-display text-4xl leading-tight tracking-tight">{game.title}</h1>
        <p className="mt-2 max-w-prose text-muted">{game.blurb}</p>
      </header>

      <button type="button" className="btn btn-primary w-full" onClick={onPlay}>
        {jitOn ? "Play" : "Enable JIT and play"}
      </button>
      <p className="text-sm text-muted">
        {jitOn
          ? "Classic JIT is already on. The debugger is not attached, and no script is loaded."
          : "Play turns on iOS 18 JIT first: one attach, CS_DEBUGGED, then detach. No script."}
      </p>

      {note ? <p className="text-sm text-primary">{note}</p> : null}

      <Panel>
        <h2 className="font-medium">Graphics</h2>
        <div className="mt-3 grid grid-cols-2 gap-2">
          {(["dxmt", "d3d12"] as GraphicsApi[]).map((api) => (
            <button
              key={api}
              type="button"
              className={game.graphics === api ? "btn btn-laurel" : "btn btn-quiet"}
              onClick={() => updateGame(game.id, { graphics: api })}
              aria-pressed={game.graphics === api}
            >
              {api === "dxmt" ? "DXMT" : "D3D12"}
            </button>
          ))}
        </div>
        <p className="mt-3 text-sm text-muted">{graphicsLabel(game.graphics)}</p>
        <div className="mt-4 flex flex-wrap gap-2">
          <button
            type="button"
            className={game.vsync ? "btn btn-laurel" : "btn btn-quiet"}
            aria-pressed={game.vsync}
            onClick={() => updateGame(game.id, { vsync: !game.vsync })}
          >
            {game.vsync ? "VSync on" : "VSync off"}
          </button>
          {CAPS.map((cap) => (
            <button
              key={cap}
              type="button"
              className={game.frameCap === cap ? "btn btn-primary" : "btn btn-quiet"}
              aria-pressed={game.frameCap === cap}
              onClick={() => updateGame(game.id, { frameCap: cap })}
            >
              {cap === 0 ? "No cap" : `${cap}`}
            </button>
          ))}
        </div>
      </Panel>

      <Panel>
        <h2 className="font-medium">Memory and CPU</h2>
        <div className="mt-3 flex flex-wrap gap-2">
          {MEMORY.map((gb) => (
            <button
              key={gb}
              type="button"
              className={game.memoryGb === gb ? "btn btn-primary" : "btn btn-quiet"}
              onClick={() => updateGame(game.id, { memoryGb: gb })}
              aria-pressed={game.memoryGb === gb}
            >
              {gb} GB
            </button>
          ))}
        </div>
        <div className="mt-3 grid grid-cols-2 gap-2">
          {([64, 32] as const).map((bits) => (
            <button
              key={bits}
              type="button"
              className={game.bits === bits ? "btn btn-laurel" : "btn btn-quiet"}
              aria-pressed={game.bits === bits}
              onClick={() => updateGame(game.id, { bits })}
            >
              {bits === 32 ? "32-bit · WoW64" : "64-bit"}
            </button>
          ))}
        </div>
        <p className="mt-3 text-sm text-muted">
          Jetsam still applies on iOS 18. Memory+ is the increased-memory entitlement, not extra RAM.
        </p>
      </Panel>

      <Panel>
        <h2 className="font-medium">Language</h2>
        <div className="mt-3 flex flex-wrap gap-2">
          {LANGUAGES.map((language) => (
            <button
              key={language}
              type="button"
              className={game.language === language ? "btn btn-primary" : "btn btn-quiet"}
              aria-pressed={game.language === language}
              onClick={() => updateGame(game.id, { language })}
            >
              {language}
            </button>
          ))}
        </div>
      </Panel>

      {game.store === "Steam" ? (
        <Panel>
          <h2 className="font-medium">What Steam starts</h2>
          <p className="mt-1 text-sm text-muted">If the game closes at the launcher, start the executable itself.</p>
          <div className="mt-3 flex flex-wrap gap-2">
            {TARGETS.map((target) => (
              <button
                key={target.id}
                type="button"
                className={game.steamTarget === target.id ? "btn btn-primary" : "btn btn-quiet"}
                aria-pressed={game.steamTarget === target.id}
                onClick={() => updateGame(game.id, { steamTarget: target.id })}
              >
                {target.label}
              </button>
            ))}
          </div>
        </Panel>
      ) : null}

      <Panel>
        <label className="block font-medium" htmlFor="args">
          Launch options
        </label>
        <input
          id="args"
          className="field mt-3 text-sm"
          value={game.launchArgs}
          placeholder="-windowed"
          spellCheck={false}
          onChange={(e) => updateGame(game.id, { launchArgs: e.target.value })}
        />
        <label className="mt-4 block font-medium" htmlFor="exe">
          Windows path
        </label>
        <input
          id="exe"
          className="field mt-3 text-sm"
          value={game.exe}
          onChange={(e) => updateGame(game.id, { exe: e.target.value })}
          spellCheck={false}
        />
      </Panel>

      <Panel>
        <h2 className="font-medium">Runtimes</h2>
        <p className="mt-1 text-sm text-muted">Install these when the game asks, then start it again.</p>
        <div className="mt-3 flex flex-wrap gap-2">
          <button
            type="button"
            className={game.vc ? "btn btn-laurel" : "btn btn-quiet"}
            aria-pressed={game.vc}
            onClick={() => updateGame(game.id, { vc: !game.vc })}
          >
            {game.vc ? "Visual C++ installed" : "Install Visual C++"}
          </button>
          <button
            type="button"
            className={game.dotnet ? "btn btn-laurel" : "btn btn-quiet"}
            aria-pressed={game.dotnet}
            onClick={() => updateGame(game.id, { dotnet: !game.dotnet })}
          >
            {game.dotnet ? ".NET installed" : "Install .NET"}
          </button>
        </div>
      </Panel>

      <Panel>
        <h2 className="font-medium">Controls for this game</h2>
        <button
          type="button"
          className={game.padAsMouse ? "btn btn-laurel mt-3" : "btn btn-quiet mt-3"}
          aria-pressed={game.padAsMouse}
          onClick={() => updateGame(game.id, { padAsMouse: !game.padAsMouse })}
        >
          {game.padAsMouse ? "Pad is mouse and keyboard" : "Pad is a controller"}
        </button>
      </Panel>

      {(game.store === "Steam" || game.store === "GOG") && (
        <Panel>
          <h2 className="font-medium">Cloud saves</h2>
          <p className="mt-1 text-sm text-muted">A copy is kept before a sync replaces a file.</p>
          <div className="mt-3 flex flex-wrap gap-2">
            <button
              type="button"
              className={game.cloud ? "btn btn-laurel" : "btn btn-quiet"}
              aria-pressed={game.cloud}
              onClick={() => updateGame(game.id, { cloud: !game.cloud })}
            >
              {game.cloud ? "Cloud on" : "Cloud off"}
            </button>
            <button
              type="button"
              className={game.cloudKept ? "btn btn-primary" : "btn btn-quiet"}
              aria-pressed={game.cloudKept}
              onClick={() => updateGame(game.id, { cloudKept: !game.cloudKept })}
            >
              {game.cloudKept ? "Backup on" : "Backup off"}
            </button>
          </div>
        </Panel>
      )}

      <Panel>
        <h2 className="font-medium">Mods</h2>
        <form
          className="mt-3 flex flex-col gap-2 sm:flex-row"
          onSubmit={(event) => {
            event.preventDefault();
            addMod(game.id, mod);
            setMod("");
          }}
        >
          <input
            className="field"
            aria-label="Mod name"
            placeholder="Mod folder name"
            value={mod}
            onChange={(e) => setMod(e.target.value)}
          />
          <button type="submit" className="btn btn-primary">
            Add mod
          </button>
        </form>
        {game.mods.length === 0 ? (
          <p className="mt-3 text-sm text-muted">No mods.</p>
        ) : (
          <ul className="mt-3 divide-y divide-line">
            {game.mods.map((name) => (
              <li key={name} className="flex items-center justify-between gap-3 py-2">
                <span className="text-sm">{name}</span>
                <button type="button" className="btn btn-quiet" onClick={() => removeMod(game.id, name)}>
                  Remove
                </button>
              </li>
            ))}
          </ul>
        )}
      </Panel>

      <Panel>
        <h2 className="font-medium">Where it lives</h2>
        <p className="mt-1 text-sm text-muted">
          {game.onExternal && externalName
            ? `On ${externalName}.`
            : externalName
              ? `On this iPhone. ${externalName} is connected.`
              : "On this iPhone. Connect a drive under More → Storage to move it."}
        </p>
        {externalName ? (
          <button
            type="button"
            className="btn btn-quiet mt-3"
            onClick={() => updateGame(game.id, { onExternal: !game.onExternal })}
          >
            {game.onExternal ? "Move to this iPhone" : `Move to ${externalName}`}
          </button>
        ) : null}
      </Panel>

      <Panel>
        <h2 className="font-medium">Search fixes</h2>
        <input
          className="field mt-3"
          aria-label="Search fixes"
          placeholder="launcher, Visual C++, windowed"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <ul className="mt-3 divide-y divide-line">
          {fixes.map((fix) => (
            <li key={fix.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
              <span>
                <span className="block font-medium">{fix.title}</span>
                <span className="block text-sm text-muted">{fix.detail}</span>
              </span>
              <button
                type="button"
                className="btn btn-quiet"
                onClick={() => {
                  updateGame(game.id, fix.patch);
                  setNote(`Applied “${fix.title}”.`);
                }}
              >
                Apply
              </button>
            </li>
          ))}
        </ul>
      </Panel>

      <Panel className="flex flex-col gap-3">
        <h2 className="font-medium">Files</h2>
        <p className="text-sm text-muted">
          {game.verified ? "Files match the last check." : "Not checked since it was added."}
        </p>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => {
              updateGame(game.id, { verified: true });
              setNote("Files match.");
            }}
          >
            Verify files
          </button>
          <button
            type="button"
            className="btn btn-quiet"
            onClick={() => {
              resetGame(game.id);
              setNote("Back to the recommended settings.");
            }}
          >
            Reset to recommended
          </button>
        </div>
      </Panel>

      <Panel>
        <h2 className="font-medium">Get help</h2>
        <p className="mt-1 text-sm text-muted">The note stays on this iPhone, with the game name on it.</p>
        <textarea
          className="field mt-3 min-h-24"
          aria-label="Help note"
          placeholder="It closes at the menu."
          value={help}
          onChange={(e) => setHelp(e.target.value)}
        />
        <button
          type="button"
          className="btn btn-quiet mt-3"
          onClick={() => {
            if (!help.trim()) return;
            addReport(`${game.title}: ${help.trim()}`, true);
            setHelp("");
            setNote("Saved with the JIT log.");
          }}
        >
          Save with the log
        </button>
      </Panel>

      {confirm ? (
        <div className="flex gap-2">
          <button
            type="button"
            className="btn btn-primary flex-1"
            onClick={() => {
              removeGame(game.id);
              onBack();
            }}
          >
            Remove
          </button>
          <button type="button" className="btn btn-quiet flex-1" onClick={() => setConfirm(false)}>
            Keep
          </button>
        </div>
      ) : (
        <button type="button" className="btn btn-line self-start" onClick={() => setConfirm(true)}>
          <Trash2 className="h-4 w-4" aria-hidden />
          Remove from library
        </button>
      )}
    </div>
  );
}
