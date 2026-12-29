import { ChevronLeft } from "lucide-react";
import { useState } from "react";
import { Panel } from "@/components/madeira/bits";
import { Settings } from "@/components/madeira/settings";
import { useMadeira } from "@/lib/madeira/store";

export type MorePage = "hub" | "controls" | "storage" | "report" | "install" | "settings";

const LINKS: { id: MorePage; title: string; hint: string }[] = [
  { id: "controls", title: "Controls and touch", hint: "Pad, keyboard, mouse, trackpad, rumble." },
  { id: "storage", title: "Storage", hint: "On-iPhone prefix, or an external drive." },
  { id: "report", title: "Report", hint: "Keep a note with the JIT log." },
  { id: "install", title: "Install the IPA", hint: "iOS 18, unsigned archive, no debugger script." },
  { id: "settings", title: "Settings", hint: "Version, signing, Memory+." },
];

export function More({ page, onPage }: { page: MorePage; onPage: (page: MorePage) => void }) {
  if (page === "settings") {
    return (
      <div className="flex flex-col gap-4">
        <Back onBack={() => onPage("hub")} />
        <Settings />
      </div>
    );
  }
  if (page === "controls") return <Controls onBack={() => onPage("hub")} />;
  if (page === "storage") return <Storage onBack={() => onPage("hub")} />;
  if (page === "report") return <Report onBack={() => onPage("hub")} />;
  if (page === "install") return <Install onBack={() => onPage("hub")} />;

  return (
    <div className="flex flex-col gap-5">
      <header>
        <p className="text-xs font-medium tracking-widest text-muted uppercase">Rest of the desk</p>
        <h1 className="font-display text-4xl tracking-tight">More</h1>
      </header>
      <ul className="overflow-hidden rounded-card border border-line bg-surface">
        {LINKS.map((link) => (
          <li key={link.id} className="border-b border-line last:border-b-0">
            <button type="button" className="row-btn w-full px-4 py-4 text-left" onClick={() => onPage(link.id)}>
              <span className="block font-medium">{link.title}</span>
              <span className="block text-sm text-muted">{link.hint}</span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Back({ onBack }: { onBack: () => void }) {
  return (
    <button type="button" className="btn btn-quiet self-start" onClick={onBack}>
      <ChevronLeft className="h-4 w-4" aria-hidden />
      More
    </button>
  );
}

function Controls({ onBack }: { onBack: () => void }) {
  const touch = useMadeira((s) => s.touch);
  const controller = useMadeira((s) => s.controller);
  const pointer = useMadeira((s) => s.pointer);
  const keyboard = useMadeira((s) => s.keyboard);
  const rumble = useMadeira((s) => s.rumble);
  const setFlag = useMadeira((s) => s.setFlag);

  const rows = [
    ["touch", "Touch controls", "On when no pad is connected. Layout is per game on the game page.", touch],
    ["controller", "Bluetooth controller", "Works on the shelf and in the Madeira menu.", controller],
    ["pointer", "Mouse and trackpad", "Pointer and clicks pass through to Windows.", pointer],
    ["keyboard", "Keyboard", "Hardware keyboard, including the iPad one.", keyboard],
    ["rumble", "Rumble", "If the pad cannot rumble, the iPhone does, once you confirm you felt it.", rumble],
  ] as const;

  return (
    <div className="flex flex-col gap-4">
      <Back onBack={onBack} />
      <h1 className="font-display text-4xl tracking-tight">Controls</h1>
      <Panel className="flex flex-col gap-3">
        {rows.map(([key, label, hint, on]) => (
          <button
            key={key}
            type="button"
            className="row-btn flex items-start justify-between gap-3 text-left"
            aria-pressed={on}
            onClick={() => setFlag(key, !on)}
          >
            <span>
              <span className="block font-medium">{label}</span>
              <span className="block text-sm text-muted">{hint}</span>
            </span>
            <span className={on ? "text-sm font-medium text-laurel" : "text-sm text-muted"}>{on ? "On" : "Off"}</span>
          </button>
        ))}
      </Panel>
      <p className="text-sm text-muted">
        A game can also turn the pad into mouse and keyboard. That switch is on the game page.
      </p>
    </div>
  );
}

function Storage({ onBack }: { onBack: () => void }) {
  const externalName = useMadeira((s) => s.externalName);
  const games = useMadeira((s) => s.games);
  const setExternal = useMadeira((s) => s.setExternal);
  const [name, setName] = useState(externalName);
  const moved = games.filter((g) => g.onExternal).length;

  return (
    <div className="flex flex-col gap-4">
      <Back onBack={onBack} />
      <h1 className="font-display text-4xl tracking-tight">Storage</h1>
      <Panel>
        <h2 className="font-medium">This iPhone</h2>
        <p className="mt-1 text-sm text-muted">
          {games.length - moved} game{games.length - moved === 1 ? "" : "s"} on C:. Saves stay in the prefix
          even when a free Apple ID signature expires.
        </p>
      </Panel>
      <Panel>
        <h2 className="font-medium">External drive</h2>
        <p className="mt-1 text-sm text-muted">Plug in a drive, name it, then move a game from its page.</p>
        <label className="mt-3 block text-sm font-medium" htmlFor="drive">
          Drive name
        </label>
        <input
          id="drive"
          className="field mt-2"
          value={name}
          placeholder="Untitled"
          onChange={(e) => setName(e.target.value)}
        />
        <div className="mt-3 flex flex-wrap gap-2">
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => {
              setExternal(name);
            }}
          >
            {name.trim() ? "Use this drive" : "Disconnect"}
          </button>
          {externalName ? (
            <button
              type="button"
              className="btn btn-quiet"
              onClick={() => {
                setName("");
                setExternal("");
              }}
            >
              Disconnect
            </button>
          ) : null}
        </div>
        <p className="mt-3 text-sm text-muted">
          {externalName ? `E: is ${externalName}. ${moved} on it.` : "No drive connected."}
        </p>
      </Panel>
    </div>
  );
}

function Report({ onBack }: { onBack: () => void }) {
  const reports = useMadeira((s) => s.reports);
  const jitLog = useMadeira((s) => s.jitLog);
  const addReport = useMadeira((s) => s.addReport);
  const [body, setBody] = useState("");
  const [withLog, setWithLog] = useState(true);
  const [saved, setSaved] = useState(false);

  return (
    <div className="flex flex-col gap-4">
      <Back onBack={onBack} />
      <h1 className="font-display text-4xl tracking-tight">Report</h1>
      <p className="text-muted">Say what happened. The note stays on this iPhone with the log, if you include it.</p>
      <textarea
        className="field min-h-28"
        value={body}
        placeholder="The game closed at the menu."
        onChange={(e) => setBody(e.target.value)}
      />
      <button type="button" className="btn btn-quiet self-start" aria-pressed={withLog} onClick={() => setWithLog((v) => !v)}>
        {withLog ? "JIT log included" : "JIT log left out"}
      </button>
      <button
        type="button"
        className="btn btn-primary self-start"
        onClick={() => {
          if (!body.trim()) return;
          addReport(body, withLog);
          setBody("");
          setSaved(true);
        }}
      >
        Save report
      </button>
      {saved ? <p className="text-sm text-muted">Saved. A native build can export this with the log.</p> : null}
      <ul className="flex flex-col gap-3">
        {reports.map((report) => (
          <li key={report.id}>
            <Panel>
              <p className="text-sm">{report.body}</p>
              <p className="mt-2 text-xs text-muted">
                {new Date(report.at).toLocaleString()}
                {report.withLog ? ` · log ${jitLog.length ? "attached" : "empty"}` : ""}
              </p>
            </Panel>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Install({ onBack }: { onBack: () => void }) {
  return (
    <div className="flex flex-col gap-4">
      <Back onBack={onBack} />
      <h1 className="font-display text-4xl tracking-tight">Install</h1>
      <Panel>
        <h2 className="font-medium">What the IPA is</h2>
        <p className="mt-2 text-sm text-muted">
          This desk, wrapped for iPhone and iPad on iOS 18.0 or later. SideStore, AltStore, Sideloadly, or
          Plume signs it with your Apple ID. Wine, FEX, and DXMT are not inside the archive — those are the
          native runtime and are not part of this preview. The archive does not contain madeira-jit.js.
        </p>
      </Panel>
      <Panel>
        <h2 className="font-medium">How the archive is made</h2>
        <ol className="mt-2 list-decimal space-y-2 pl-5 text-sm text-muted">
          <li>Put this project on GitHub.</li>
          <li>Run the iOS IPA action. It uses a Mac with Xcode, which this preview does not have.</li>
          <li>Download the unsigned IPA from the action’s artifacts.</li>
          <li>Sideload it. A free Apple ID lasts 7 days. Refresh from the same installer. Games and saves stay.</li>
        </ol>
        <p className="mt-3 text-sm text-muted">
          Minimum system is iOS 18.0. The app asks for the debugged permission a sideload already grants,
          then releases the debugger. It does not wait for a script.
        </p>
      </Panel>
    </div>
  );
}
