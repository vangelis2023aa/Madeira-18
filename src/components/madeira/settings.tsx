import { useState } from "react";
import { Panel } from "@/components/madeira/bits";
import { IOS_BUILDS, setupNote, signatureStatus, type IosBuild } from "@/lib/madeira/model";
import { useMadeira } from "@/lib/madeira/store";

export function Settings() {
  const ios = useMadeira((s) => s.ios);
  const signing = useMadeira((s) => s.signing);
  const signedAt = useMadeira((s) => s.signedAt);
  const memoryPlus = useMadeira((s) => s.memoryPlus);
  const touch = useMadeira((s) => s.touch);
  const developerMode = useMadeira((s) => s.developerMode);
  const vpn = useMadeira((s) => s.vpn);
  const pairing = useMadeira((s) => s.pairing);
  const jitOn = useMadeira((s) => s.jitOn);
  const setIos = useMadeira((s) => s.setIos);
  const setSigning = useMadeira((s) => s.setSigning);
  const refreshSignature = useMadeira((s) => s.refreshSignature);
  const setFlag = useMadeira((s) => s.setFlag);
  const resetDesk = useMadeira((s) => s.resetDesk);
  const [confirm, setConfirm] = useState(false);
  const [copied, setCopied] = useState(false);
  const sig = signatureStatus(signing, signedAt, Date.now());

  async function copyNote() {
    const text = setupNote({ ios, jitOn, vpn, pairing, developerMode, signing });
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  }

  return (
    <div className="flex flex-col gap-5">
      <header>
        <p className="text-xs font-medium tracking-widest text-muted uppercase">Desk</p>
        <h1 className="font-display text-4xl tracking-tight">Settings</h1>
      </header>

      <Panel>
        <h2 className="font-medium">iOS version</h2>
        <p className="mt-1 text-sm text-muted">
          Every 18.x build uses classic JIT. Changing version clears the flag so you enable it again.
        </p>
        <div className="mt-3 flex flex-wrap gap-2">
          {IOS_BUILDS.map((build) => (
            <button
              key={build}
              type="button"
              className={ios === build ? "btn btn-primary" : "btn btn-quiet"}
              onClick={() => setIos(build as IosBuild)}
              aria-pressed={ios === build}
            >
              {build}
            </button>
          ))}
        </div>
        <p className="mt-4 text-sm text-muted">
          iOS 26 is not offered. That release needs a debugger that stays attached and a script named
          madeira-jit.js. This desk does not ship that script.
        </p>
      </Panel>

      <Panel>
        <h2 className="font-medium">Signing</h2>
        <div className="mt-3 grid grid-cols-2 gap-2">
          <button
            type="button"
            className={signing === "free" ? "btn btn-primary" : "btn btn-quiet"}
            onClick={() => setSigning("free")}
            aria-pressed={signing === "free"}
          >
            Free Apple ID
          </button>
          <button
            type="button"
            className={signing === "paid" ? "btn btn-primary" : "btn btn-quiet"}
            onClick={() => setSigning("paid")}
            aria-pressed={signing === "paid"}
          >
            Paid certificate
          </button>
        </div>
        <p className="mt-3 text-sm text-muted">
          {sig.kind === "paid"
            ? "A paid certificate does not expire every week."
            : sig.kind === "expired"
              ? "This signature has lapsed. Refresh it with the same sideloader, then mark it here."
              : `About ${sig.days} day${sig.days === 1 ? "" : "s"} left on this free signature.`}
        </p>
        {signing === "free" ? (
          <button type="button" className="btn btn-quiet mt-3" onClick={refreshSignature}>
            I refreshed the signature
          </button>
        ) : null}
      </Panel>

      <Panel>
        <h2 className="font-medium">Update</h2>
        <p className="mt-1 text-sm text-muted">
          This line is Madeira for iOS 18. An update refreshes the desk and keeps games and saves. It does
          not download the iOS 26 debugger script.
        </p>
        <p className="mt-3 text-sm">Installed build · 18.6 classic</p>
      </Panel>

      <Panel className="flex flex-col gap-3">
        <Toggle
          label="Memory+"
          hint="Keep the increased-memory entitlement. It does not raise the JIT region above one MAP_JIT pool."
          on={memoryPlus}
          onToggle={() => setFlag("memoryPlus", !memoryPlus)}
        />
        <Toggle
          label="Touch controls"
          hint="On when no Bluetooth pad is connected. Controllers still work beside touch."
          on={touch}
          onToggle={() => setFlag("touch", !touch)}
        />
      </Panel>

      <Panel>
        <h2 className="font-medium">What the native build changes</h2>
        <ul className="mt-3 space-y-2 text-sm text-muted">
          <li>Minimum system is iOS 18.0, not 26.</li>
          <li>JIT is fixed to attach, CS_DEBUGGED, detach.</li>
          <li>Do not bundle or send madeira-jit.js.</li>
          <li>Do not wait for a debugger to stay connected after the flag is set.</li>
          <li>Create the code pool with MAP_JIT instead of breakpoint marks.</li>
          <li>Skip the built-in helper that has to remain attached.</li>
        </ul>
      </Panel>

      <div className="flex flex-wrap gap-2">
        <button type="button" className="btn btn-quiet" onClick={() => void copyNote()}>
          {copied ? "Copied" : "Copy setup note"}
        </button>
        {confirm ? (
          <>
            <button type="button" className="btn btn-primary" onClick={resetDesk}>
              Reset desk
            </button>
            <button type="button" className="btn btn-line" onClick={() => setConfirm(false)}>
              Cancel
            </button>
          </>
        ) : (
          <button type="button" className="btn btn-line" onClick={() => setConfirm(true)}>
            Reset desk
          </button>
        )}
      </div>
      <p className="text-xs text-muted">
        A desk for the iOS 18 path of Madeira. This preview does not run Wine, FEX, or DXMT.
      </p>
    </div>
  );
}

function Toggle({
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
    <button type="button" className="row-btn flex items-start justify-between gap-4 text-left" onClick={onToggle} aria-pressed={on}>
      <span>
        <span className="block font-medium">{label}</span>
        <span className="block text-sm text-muted">{hint}</span>
      </span>
      <span className={on ? "mt-1 h-7 w-12 shrink-0 rounded-full bg-laurel p-1" : "mt-1 h-7 w-12 shrink-0 rounded-full bg-raised p-1"}>
        <span className={on ? "block h-5 w-5 translate-x-5 rounded-full bg-laurel-fg transition-transform" : "block h-5 w-5 rounded-full bg-fg transition-transform"} />
      </span>
    </button>
  );
}
