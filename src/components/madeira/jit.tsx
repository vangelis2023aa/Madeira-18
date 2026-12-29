import { Check } from "lucide-react";
import { useEffect, useState } from "react";
import { Chip, Panel } from "@/components/madeira/bits";
import { classicJitLog, jitBlockers } from "@/lib/madeira/model";
import { useMadeira } from "@/lib/madeira/store";

export function JitDesk({ followup }: { followup?: { title: string; onPlay: () => void } }) {
  const ios = useMadeira((s) => s.ios);
  const developerMode = useMadeira((s) => s.developerMode);
  const vpn = useMadeira((s) => s.vpn);
  const pairing = useMadeira((s) => s.pairing);
  const jitOn = useMadeira((s) => s.jitOn);
  const jitLog = useMadeira((s) => s.jitLog);
  const setFlag = useMadeira((s) => s.setFlag);
  const markJit = useMadeira((s) => s.markJit);
  const releaseJit = useMadeira((s) => s.releaseJit);

  const [running, setRunning] = useState(false);
  const [shown, setShown] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [pendingLog, setPendingLog] = useState<string[]>([]);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!running) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduce || shown >= pendingLog.length) {
      markJit(pendingLog);
      setRunning(false);
      setShown(pendingLog.length);
      return;
    }
    const t = window.setTimeout(() => setShown((n) => n + 1), 260);
    return () => window.clearTimeout(t);
  }, [running, shown, pendingLog, markJit]);

  function enable() {
    const blockers = jitBlockers({ developerMode, vpn, pairing });
    if (blockers.length) {
      setError(blockers[0] ?? "Setup is incomplete.");
      return;
    }
    setError(null);
    const log = classicJitLog(ios);
    setPendingLog(log);
    setShown(0);
    setRunning(true);
  }

  const visible = running ? pendingLog.slice(0, shown) : jitLog;

  return (
    <div className="flex flex-col gap-5">
      <header>
        <p className="text-xs font-medium tracking-widest text-muted uppercase">iOS {ios}</p>
        <h1 className="font-display text-4xl leading-tight tracking-tight">One attach. Then it leaves.</h1>
        <p className="mt-3 max-w-prose text-muted">
          iOS 18 keeps the debugged flag after the debugger detaches. FEX writes its own code into one
          MAP_JIT region. The script iOS 26 has to keep loaded is not used.
        </p>
      </header>

      <div className="flex flex-wrap gap-2">
        <Chip tone={jitOn ? "laurel" : "quiet"}>{jitOn ? "JIT on" : running ? "Starting JIT" : "JIT off"}</Chip>
        <Chip>Script not loaded</Chip>
        <Chip>StikDebug one-shot</Chip>
      </div>

      <Panel>
        <h2 className="font-medium">Method</h2>
        <p className="mt-1 text-sm text-muted">
          Automatic on iOS 18 is a one-shot attach through StikDebug or the loopback helper. Built-in
          StikJIT stays off: that path is iOS 26 and it keeps madeira-jit.js loaded.
        </p>
        <div className="mt-3 flex flex-wrap gap-2">
          <span className="btn btn-primary">Classic</span>
          <span className="btn btn-quiet opacity-60">Built-in · iOS 26</span>
        </div>
      </Panel>

      <div className="grid gap-3 sm:grid-cols-2">
        <Panel>
          <h2 className="font-medium">This build · iOS 18</h2>
          <ul className="mt-3 space-y-2 text-sm text-muted">
            <li>Attach, set CS_DEBUGGED, detach.</li>
            <li>One MAP_JIT region for the process.</li>
            <li>Write or execute via pthread_jit_write_protect_np, or TPRO.</li>
            <li>StikDebug’s own app list is enough.</li>
          </ul>
        </Panel>
        <Panel className="opacity-80">
          <h2 className="font-medium">Not used · iOS 26</h2>
          <ul className="mt-3 space-y-2 text-sm text-muted">
            <li>Trusted Execution Monitor ignores a detached flag.</li>
            <li>The debugger must stay for the whole session.</li>
            <li className="line-through decoration-muted">madeira-jit.js</li>
            <li>Breakpoints ask the script to mark pages executable.</li>
          </ul>
        </Panel>
      </div>

      <Panel className="flex flex-col gap-3">
        <h2 className="font-medium">Before you enable</h2>
        <CheckRow
          label="Developer Mode"
          hint="Settings → Privacy & Security → Developer Mode, then reboot."
          on={developerMode}
          onToggle={() => setFlag("developerMode", !developerMode)}
        />
        <CheckRow
          label="Loopback VPN"
          hint="SideStore’s WireGuard tunnel, or LocalDevVPN if you still have it. Wi-Fi."
          on={vpn}
          onToggle={() => setFlag("vpn", !vpn)}
        />
        <CheckRow
          label="Pairing file"
          hint="Import the file made for this iPhone. In-app pairing is an iOS 27 feature, so 18 does not use it."
          on={pairing}
          onToggle={() => setFlag("pairing", !pairing)}
        />
        {error ? <p className="text-sm text-primary">{error}</p> : null}
        <div className="flex flex-wrap gap-2 pt-1">
          {jitOn && !running ? (
            <button type="button" className="btn btn-line" onClick={releaseJit}>
              Release JIT
            </button>
          ) : (
            <button type="button" className="btn btn-primary" onClick={enable} disabled={running}>
              {running ? "Starting JIT" : "Enable JIT"}
            </button>
          )}
          {jitOn && followup ? (
            <button type="button" className="btn btn-laurel" onClick={followup.onPlay}>
              Play {followup.title}
            </button>
          ) : null}
        </div>
        <p className="text-xs text-muted">
          This preview records the iOS 18 sequence. It does not send a script, and it does not talk to
          debugserver.
        </p>
      </Panel>

      <Panel>
        <h2 className="font-medium">Log</h2>
        <ol className="mt-3 space-y-1 text-sm" aria-live="polite">
          {visible.length === 0 ? (
            <li className="text-muted">Empty until you enable.</li>
          ) : (
            visible.map((line) => (
              <li key={line} className="text-fg">
                {line}
              </li>
            ))
          )}
        </ol>
      </Panel>

      <button type="button" className="btn btn-quiet self-start" onClick={() => setOpen((v) => !v)} aria-expanded={open}>
        {open ? "Hide how it works" : "How iOS 18 JIT works"}
      </button>
      {open ? (
        <div className="max-w-prose space-y-3 text-sm text-muted">
          <p>
            Sideloading with a free or paid Apple ID gives the app get-task-allow. That is the permission a
            debugger needs. It is not a jailbreak.
          </p>
          <p>
            A helper such as StikDebug reaches the phone’s debugserver through the loopback VPN, attaches to
            this process, and the kernel sets CS_DEBUGGED. On iOS 18 the helper then detaches. The flag stays.
          </p>
          <p>
            The process maps a single MAP_JIT region and flips each thread between writing and executing. iOS
            18 can use TPRO for that switch. No second process has to sit there marking pages.
          </p>
          <p>
            iOS 26’s Trusted Execution Monitor does not honor that shortcut. There, Madeira keeps a debugger
            attached and feeds it madeira-jit.js. This build never loads that file.
          </p>
        </div>
      ) : null}
    </div>
  );
}

function CheckRow({
  label,
  hint,
  on,
  onToggle,
}: {
  label: string;
  hint: string;
  on: boolean;
  onToggle: () => void;
}) {
  return (
    <button
      type="button"
      className="row-btn flex items-start gap-3 rounded-2xl bg-bg px-3 py-3 text-left"
      onClick={onToggle}
      aria-pressed={on}
    >
      <span
        className={
          on
            ? "mt-0.5 grid h-6 w-6 shrink-0 place-items-center rounded-full bg-laurel text-laurel-fg"
            : "mt-0.5 grid h-6 w-6 shrink-0 place-items-center rounded-full bg-raised text-muted"
        }
        aria-hidden
      >
        {on ? <Check className="h-3.5 w-3.5" /> : null}
      </span>
      <span>
        <span className="block font-medium text-fg">{label}</span>
        <span className="block text-sm text-muted">{hint}</span>
      </span>
    </button>
  );
}
