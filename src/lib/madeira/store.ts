import { create } from "zustand";
import { persist } from "zustand/middleware";
import {
  OWNED,
  SEED_GAMES,
  blankAccounts,
  completeGame,
  type CoverTone,
  type Game,
  type GameOrigin,
  type GraphicsApi,
  type IosBuild,
  type Report,
  type Signing,
  type StoreName,
} from "@/lib/madeira/model";

type FlagKey =
  | "developerMode"
  | "vpn"
  | "pairing"
  | "memoryPlus"
  | "touch"
  | "controller"
  | "pointer"
  | "keyboard"
  | "rumble"
  | "muted"
  | "steamOnline";

type MadeiraState = {
  ios: IosBuild;
  developerMode: boolean;
  vpn: boolean;
  pairing: boolean;
  jitOn: boolean;
  jitLog: string[];
  signing: Signing;
  signedAt: number;
  memoryPlus: boolean;
  touch: boolean;
  controller: boolean;
  pointer: boolean;
  keyboard: boolean;
  rumble: boolean;
  muted: boolean;
  steamOnline: boolean;
  volume: number;
  externalName: string;
  accounts: Record<StoreName, string>;
  reports: Report[];
  seenIntro: boolean;
  games: Game[];
  setIos: (ios: IosBuild) => void;
  setFlag: (key: FlagKey, value: boolean) => void;
  setVolume: (volume: number) => void;
  setExternal: (name: string) => void;
  signIn: (store: StoreName, name: string) => void;
  signOut: (store: StoreName) => void;
  syncStore: (store: StoreName) => number;
  markJit: (log: string[]) => void;
  releaseJit: () => void;
  setSigning: (signing: Signing) => void;
  refreshSignature: () => void;
  dismissIntro: () => void;
  updateGame: (id: string, patch: Partial<Game>) => void;
  addMod: (id: string, name: string) => void;
  removeMod: (id: string, name: string) => void;
  resetGame: (id: string) => void;
  addGame: (input: {
    title: string;
    store: StoreName;
    exe: string;
    blurb: string;
    bits?: 32 | 64;
    origin?: GameOrigin;
  }) => void;
  removeGame: (id: string) => void;
  addReport: (body: string, withLog: boolean) => void;
  resetDesk: () => void;
};

const TONES: CoverTone[] = ["gold", "laurel", "mist"];

const fresh = () => ({
  ios: "18.6" as IosBuild,
  developerMode: false,
  vpn: false,
  pairing: false,
  jitOn: false,
  jitLog: [] as string[],
  signing: "free" as Signing,
  signedAt: Date.now(),
  memoryPlus: true,
  touch: true,
  controller: true,
  pointer: true,
  keyboard: true,
  rumble: true,
  muted: false,
  steamOnline: true,
  volume: 70,
  externalName: "",
  accounts: blankAccounts(),
  reports: [] as Report[],
  seenIntro: false,
  games: SEED_GAMES,
});

function persistedSlice(s: ReturnType<typeof fresh> & Partial<MadeiraState>) {
  return {
    ios: s.ios,
    developerMode: s.developerMode,
    vpn: s.vpn,
    pairing: s.pairing,
    jitOn: s.jitOn,
    jitLog: s.jitLog,
    signing: s.signing,
    signedAt: s.signedAt,
    memoryPlus: s.memoryPlus,
    touch: s.touch,
    controller: s.controller,
    pointer: s.pointer,
    keyboard: s.keyboard,
    rumble: s.rumble,
    muted: s.muted,
    steamOnline: s.steamOnline,
    volume: s.volume,
    externalName: s.externalName,
    accounts: s.accounts,
    reports: s.reports,
    seenIntro: s.seenIntro,
    games: s.games,
  };
}

export const useMadeira = create<MadeiraState>()(
  persist(
    (set) => ({
      ...fresh(),
      setIos: (ios) => set({ ios, jitOn: false, jitLog: [] }),
      setFlag: (key, value) => set({ [key]: value }),
      setVolume: (volume) => set({ volume: Math.min(100, Math.max(0, Math.round(volume))) }),
      setExternal: (name) => set({ externalName: name.trim() }),
      signIn: (store, name) =>
        set((s) => ({
          accounts: { ...s.accounts, [store]: name.trim() },
        })),
      signOut: (store) =>
        set((s) => ({
          accounts: { ...s.accounts, [store]: store === "Local" ? "This iPhone" : "" },
        })),
      syncStore: (store) => {
        let added = 0;
        set((s) => {
          if (store !== "Local" && !s.accounts[store]) return s;
          const have = new Set(s.games.map((g) => g.title));
          const next = OWNED[store]
            .filter((item) => !have.has(item.title))
            .map((item, index) =>
              completeGame({
                id: crypto.randomUUID(),
                title: item.title,
                store,
                exe: `C:\\Games\\${item.title}\\game.exe`,
                blurb: item.blurb,
                tone: TONES[(s.games.length + index) % TONES.length] ?? "gold",
                graphics: item.graphics ?? "dxmt",
                memoryGb: item.memoryGb ?? 4,
                bits: item.bits ?? 64,
              }),
            );
          added = next.length;
          if (!next.length) return s;
          return { games: [...next, ...s.games] };
        });
        return added;
      },
      markJit: (log) => set({ jitOn: true, jitLog: log }),
      releaseJit: () => set({ jitOn: false, jitLog: [] }),
      setSigning: (signing) => set({ signing, signedAt: Date.now() }),
      refreshSignature: () => set({ signedAt: Date.now() }),
      dismissIntro: () => set({ seenIntro: true }),
      updateGame: (id, patch) =>
        set((s) => ({
          games: s.games.map((g) => (g.id === id ? completeGame({ ...g, ...patch }) : g)),
        })),
      addMod: (id, name) =>
        set((s) => ({
          games: s.games.map((g) => {
            const mod = name.trim();
            if (g.id !== id || !mod || g.mods.includes(mod)) return g;
            return { ...g, mods: [...g.mods, mod] };
          }),
        })),
      removeMod: (id, name) =>
        set((s) => ({
          games: s.games.map((g) => (g.id === id ? { ...g, mods: g.mods.filter((m) => m !== name) } : g)),
        })),
      resetGame: (id) =>
        set((s) => ({
          games: s.games.map((g) =>
            g.id === id
              ? completeGame({
                  ...g,
                  graphics: "dxmt",
                  memoryGb: 4,
                  vsync: true,
                  frameCap: 0,
                  launchArgs: "",
                  steamTarget: "game",
                  padAsMouse: false,
                  language: "English",
                })
              : g,
          ),
        })),
      addGame: (input) =>
        set((s) => ({
          games: [
            completeGame({
              id: crypto.randomUUID(),
              title: input.title.trim(),
              store: input.store,
              exe: input.exe.trim() || `C:\\Games\\${input.title.trim()}\\game.exe`,
              blurb: input.blurb.trim() || "Added on this iPhone.",
              tone: TONES[s.games.length % TONES.length] ?? "gold",
              graphics: "dxmt" satisfies GraphicsApi,
              memoryGb: 4,
              bits: input.bits ?? 64,
              origin: input.origin ?? "folder",
            }),
            ...s.games,
          ],
        })),
      removeGame: (id) => set((s) => ({ games: s.games.filter((g) => g.id !== id) })),
      addReport: (body, withLog) =>
        set((s) => ({
          reports: [{ id: crypto.randomUUID(), body: body.trim(), at: Date.now(), withLog }, ...s.reports].slice(0, 20),
        })),
      resetDesk: () => set({ ...fresh(), seenIntro: true, signedAt: Date.now() }),
    }),
    {
      name: "madeira-18",
      skipHydration: true,
      partialize: (s) => persistedSlice(s),
      merge: (persisted, current) => {
        const saved = (persisted ?? {}) as Partial<ReturnType<typeof fresh>>;
        const accounts = { ...blankAccounts(), ...(saved.accounts ?? {}) };
        const games = (saved.games ?? current.games).map((game) => completeGame(game));
        return {
          ...current,
          ...saved,
          accounts,
          games,
          reports: saved.reports ?? [],
          jitLog: saved.jitLog ?? [],
          externalName: saved.externalName ?? "",
          volume: saved.volume ?? 70,
          steamOnline: saved.steamOnline ?? true,
        };
      },
    },
  ),
);
