import { useState } from "react";
import { Panel } from "@/components/madeira/bits";
import { STORE_COPY, STORE_IDS, type StoreName } from "@/lib/madeira/model";
import { useMadeira } from "@/lib/madeira/store";

export function Stores() {
  const accounts = useMadeira((s) => s.accounts);
  const games = useMadeira((s) => s.games);
  const signIn = useMadeira((s) => s.signIn);
  const signOut = useMadeira((s) => s.signOut);
  const syncStore = useMadeira((s) => s.syncStore);
  const updateGame = useMadeira((s) => s.updateGame);
  const [guard, setGuard] = useState("");
  const [steamStep, setSteamStep] = useState<"name" | "password" | "guard" | "qr">("name");
  const [password, setPassword] = useState("");

  const [drafts, setDrafts] = useState<Partial<Record<StoreName, string>>>({});
  const [note, setNote] = useState<string | null>(null);
  const steamOnline = useMadeira((s) => s.steamOnline);
  const setFlag = useMadeira((s) => s.setFlag);
  const steamGames = games.filter((g) => g.store === "Steam" || g.store === "GOG");

  return (
    <div className="flex flex-col gap-5">
      <header>
        <p className="text-xs font-medium tracking-widest text-muted uppercase">Libraries</p>
        <h1 className="font-display text-4xl tracking-tight">Stores</h1>
        <p className="mt-2 max-w-prose text-muted">
          Steam, Epic, GOG, itch, EA, Amazon, Xbox, and Game Jolt. The password and Steam Guard code are
          not saved. Sync adds games you already own. Nothing is downloaded in this preview.
        </p>
      </header>

      {note ? <p className="text-sm text-primary">{note}</p> : null}

      <ul className="flex flex-col gap-3">
        {STORE_IDS.map((store) => {
          const account = accounts[store] ?? "";
          const signed = store === "Local" || account.length > 0;
          return (
            <li key={store}>
              <Panel>
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <h2 className="font-medium">{store}</h2>
                    <p className="mt-1 text-sm text-muted">{STORE_COPY[store]}</p>
                  </div>
                  <span className="text-xs text-muted">{signed ? "Signed in" : "Signed out"}</span>
                </div>
                {store === "Local" ? (
                  <p className="mt-3 text-sm">Use Add in the library for a folder, a zip, or Battle.net.</p>
                ) : signed ? (
                  <div className="mt-3 flex flex-wrap gap-2">
                    <span className="text-sm">{account}</span>
                    <button
                      type="button"
                      className="btn btn-primary"
                      onClick={() => {
                        const added = syncStore(store);
                        setNote(added ? `Added ${added} from ${store}.` : `${store} is already in the library.`);
                      }}
                    >
                      Sync library
                    </button>
                    <button type="button" className="btn btn-quiet" onClick={() => signOut(store)}>
                      Sign out
                    </button>
                  </div>
                ) : store === "Steam" ? (
                  <SteamSignIn
                    step={steamStep}
                    name={drafts.Steam ?? ""}
                    password={password}
                    guard={guard}
                    onName={(value) => setDrafts((d) => ({ ...d, Steam: value }))}
                    onPassword={setPassword}
                    onGuard={setGuard}
                    onStep={setSteamStep}
                    onDone={(name) => {
                      signIn("Steam", name);
                      setPassword("");
                      setGuard("");
                      setSteamStep("name");
                      setNote(`Steam is signed in as ${name}.`);
                    }}
                    onError={setNote}
                  />
                ) : (
                  <form
                    className="mt-3 flex flex-col gap-2 sm:flex-row"
                    onSubmit={(event) => {
                      event.preventDefault();
                      const name = (drafts[store] ?? "").trim();
                      if (!name) {
                        setNote(`Enter the ${store} account name.`);
                        return;
                      }
                      signIn(store, name);
                      setNote(`${store} is signed in as ${name}.`);
                    }}
                  >
                    <input
                      className="field"
                      aria-label={`${store} account`}
                      placeholder="Account name"
                      value={drafts[store] ?? ""}
                      onChange={(e) => setDrafts((d) => ({ ...d, [store]: e.target.value }))}
                    />
                    <button type="submit" className="btn btn-primary">
                      Sign in
                    </button>
                  </form>
                )}
              </Panel>
            </li>
          );
        })}
      </ul>

      <Panel>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-medium">Steam connection</h2>
            <p className="mt-1 text-sm text-muted">
              {steamOnline
                ? "Steam is online. A stuck client can still be skipped from the game page."
                : "Steam is offline. Games that do not need the client can start from their executable."}
            </p>
          </div>
          <button
            type="button"
            className={steamOnline ? "btn btn-laurel" : "btn btn-quiet"}
            aria-pressed={steamOnline}
            onClick={() => setFlag("steamOnline", !steamOnline)}
          >
            {steamOnline ? "Online" : "Offline"}
          </button>
        </div>
      </Panel>

      <Panel>
        <h2 className="font-medium">Cloud saves</h2>
        <p className="mt-1 text-sm text-muted">
          Steam Cloud and GOG cloud. Before a sync replaces a file, Madeira keeps a backup on the prefix.
        </p>
        <ul className="mt-3 divide-y divide-line">
          {steamGames.map((game) => (
            <li key={game.id} className="flex flex-wrap items-center justify-between gap-2 py-3">
              <span>
                <span className="block font-medium">{game.title}</span>
                <span className="text-sm text-muted">
                  {game.store}
                  {game.cloudKept ? " · backup on" : ""}
                </span>
              </span>
              <button
                type="button"
                className={game.cloud ? "btn btn-laurel" : "btn btn-quiet"}
                aria-pressed={game.cloud}
                onClick={() => updateGame(game.id, { cloud: !game.cloud })}
              >
                {game.cloud ? "Cloud on" : "Cloud off"}
              </button>
            </li>
          ))}
        </ul>
      </Panel>
    </div>
  );
}

function SteamSignIn({
  step,
  name,
  password,
  guard,
  onName,
  onPassword,
  onGuard,
  onStep,
  onDone,
  onError,
}: {
  step: "name" | "password" | "guard" | "qr";
  name: string;
  password: string;
  guard: string;
  onName: (value: string) => void;
  onPassword: (value: string) => void;
  onGuard: (value: string) => void;
  onStep: (step: "name" | "password" | "guard" | "qr") => void;
  onDone: (name: string) => void;
  onError: (message: string) => void;
}) {
  if (step === "qr") {
    return (
      <div className="mt-3 flex flex-col gap-3">
        <p className="text-sm text-muted">Open the Steam app and confirm Madeira. The code is not stored.</p>
        <p className="rounded-2xl border border-line bg-bg px-4 py-6 text-center font-display text-3xl tracking-widest">
          M18
        </p>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => onDone(name.trim() || "Steam")}
          >
            I confirmed in Steam
          </button>
          <button type="button" className="btn btn-quiet" onClick={() => onStep("name")}>
            Use a password
          </button>
        </div>
      </div>
    );
  }

  return (
    <form
      className="mt-3 flex flex-col gap-2"
      onSubmit={(event) => {
        event.preventDefault();
        if (step === "name") {
          if (!name.trim()) {
            onError("Enter the Steam account name.");
            return;
          }
          onStep("password");
          return;
        }
        if (step === "password") {
          if (!password) {
            onError("Enter the Steam password. It is not saved.");
            return;
          }
          onStep("guard");
          return;
        }
        if (guard.trim().length < 5) {
          onError("Enter the Steam Guard code from your mail or authenticator.");
          return;
        }
        onDone(name.trim());
      }}
    >
      {step === "name" ? (
        <input
          className="field"
          aria-label="Steam account"
          placeholder="Account name"
          value={name}
          onChange={(e) => onName(e.target.value)}
          autoComplete="username"
        />
      ) : null}
      {step === "password" ? (
        <input
          className="field"
          aria-label="Steam password"
          placeholder="Password, not saved"
          type="password"
          value={password}
          onChange={(e) => onPassword(e.target.value)}
          autoComplete="current-password"
        />
      ) : null}
      {step === "guard" ? (
        <input
          className="field"
          aria-label="Steam Guard code"
          placeholder="Steam Guard code"
          value={guard}
          onChange={(e) => onGuard(e.target.value)}
          inputMode="text"
          autoComplete="one-time-code"
        />
      ) : null}
      <div className="flex flex-wrap gap-2">
        <button type="submit" className="btn btn-primary">
          {step === "guard" ? "Sign in" : "Continue"}
        </button>
        {step === "name" ? (
          <button type="button" className="btn btn-quiet" onClick={() => onStep("qr")}>
            Use a confirmation instead
          </button>
        ) : (
          <button type="button" className="btn btn-quiet" onClick={() => onStep("name")}>
            Back
          </button>
        )}
      </div>
    </form>
  );
}
