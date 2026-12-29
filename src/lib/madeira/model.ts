export const IOS_BUILDS = ["18.0", "18.1", "18.3", "18.4", "18.5", "18.6", "18.7"] as const;

export type IosBuild = (typeof IOS_BUILDS)[number];

export const STORE_IDS = ["Steam", "Epic", "GOG", "itch", "EA", "Amazon", "Xbox", "GameJolt", "Local"] as const;

export type StoreName = (typeof STORE_IDS)[number];

export type GraphicsApi = "dxmt" | "d3d12";

export type CoverTone = "gold" | "laurel" | "mist";

export type GameOrigin = "shelf" | "folder" | "zip" | "battlenet";

export type SteamTarget = "game" | "client" | "skip";

export type Game = {
  id: string;
  title: string;
  store: StoreName;
  exe: string;
  blurb: string;
  tone: CoverTone;
  graphics: GraphicsApi;
  memoryGb: number;
  bits: 32 | 64;
  language: string;
  cloud: boolean;
  cloudKept: boolean;
  mods: string[];
  onExternal: boolean;
  vsync: boolean;
  frameCap: 0 | 30 | 60 | 120;
  padAsMouse: boolean;
  origin: GameOrigin;
  launchArgs: string;
  steamTarget: SteamTarget;
  vc: boolean;
  dotnet: boolean;
  verified: boolean;
};

export type Signing = "free" | "paid";

export type Report = {
  id: string;
  body: string;
  at: number;
  withLog: boolean;
};

export const LANGUAGES = ["English", "French", "German", "Spanish", "Japanese", "Chinese"] as const;

export const STORE_COPY: Record<StoreName, string> = {
  Steam: "Library, downloads, and Steam Cloud.",
  Epic: "Epic Games Store library.",
  GOG: "Offline installers. Cloud saves when the game has them.",
  itch: "itch.io titles you already own.",
  EA: "EA app library.",
  Amazon: "Amazon Games library.",
  Xbox: "PC Game Pass and Xbox purchases on Windows.",
  GameJolt: "Game Jolt library.",
  Local: "A folder or a zip already on this iPhone.",
};

type Owned = {
  title: string;
  blurb: string;
  graphics?: GraphicsApi;
  memoryGb?: number;
  bits?: 32 | 64;
};

export const OWNED: Record<StoreName, Owned[]> = {
  Steam: [{ title: "Ash Wharf", blurb: "Storm-harbor fighter. Cloud saves on." }],
  Epic: [{ title: "Red Buoy", blurb: "Short roguelike from Epic." }],
  GOG: [{ title: "Night Ledger", blurb: "Offline GOG build. No launcher." }],
  itch: [{ title: "Lampblack", blurb: "One-sitting story. 32-bit.", bits: 32, memoryGb: 2 }],
  EA: [{ title: "Kiln Run", blurb: "Arcade racer. Prefers D3D12.", graphics: "d3d12", memoryGb: 6 }],
  Amazon: [{ title: "Salt Ledger", blurb: "Trade sim from Amazon Games." }],
  Xbox: [{ title: "Moth Court", blurb: "Turn tactics from the Xbox PC library." }],
  GameJolt: [{ title: "Cork Sail", blurb: "Tiny sailing toy.", bits: 32, memoryGb: 2 }],
  Local: [],
};

export function blankAccounts(): Record<StoreName, string> {
  return {
    Steam: "",
    Epic: "",
    GOG: "",
    itch: "",
    EA: "",
    Amazon: "",
    Xbox: "",
    GameJolt: "",
    Local: "This iPhone",
  };
}

export function completeGame(
  input: Partial<Game> & Pick<Game, "id" | "title" | "store" | "exe">,
): Game {
  return {
    blurb: "",
    tone: "gold",
    graphics: "dxmt",
    memoryGb: 4,
    bits: 64,
    language: "English",
    cloud: input.store === "Steam" || input.store === "GOG",
    cloudKept: true,
    onExternal: false,
    vsync: true,
    frameCap: 0,
    padAsMouse: false,
    origin: "shelf",
    launchArgs: "",
    steamTarget: "game",
    vc: false,
    dotnet: false,
    verified: false,
    ...input,
    mods: Array.isArray(input.mods) ? input.mods : [],
  };
}

const RAW_SEED: Array<Pick<Game, "id" | "title" | "store" | "exe" | "blurb" | "tone" | "graphics" | "memoryGb">> = [
  {
    id: "salt",
    title: "Salt & Cinder",
    store: "Steam",
    exe: "C:\\Games\\Salt & Cinder\\salt.exe",
    blurb: "Coastal brawler. Short arenas, heavy particles.",
    tone: "gold",
    graphics: "dxmt",
    memoryGb: 4,
  },
  {
    id: "harbour",
    title: "Harbour Line",
    store: "GOG",
    exe: "C:\\Games\\Harbour Line\\harbour.exe",
    blurb: "Night ferry mystery. Mostly CPU, light on the GPU.",
    tone: "mist",
    graphics: "dxmt",
    memoryGb: 3,
  },
  {
    id: "orchard",
    title: "Night Orchard",
    store: "itch",
    exe: "C:\\Games\\Night Orchard\\orchard.exe",
    blurb: "Lantern farming. Save anywhere, no launcher.",
    tone: "laurel",
    graphics: "dxmt",
    memoryGb: 2,
  },
  {
    id: "keel",
    title: "Glass Keel",
    store: "Epic",
    exe: "C:\\Games\\Glass Keel\\keel.exe",
    blurb: "Open-water race. Wants the D3D12 path.",
    tone: "gold",
    graphics: "d3d12",
    memoryGb: 6,
  },
  {
    id: "saint",
    title: "Paper Saint",
    store: "Steam",
    exe: "C:\\Games\\Paper Saint\\saint.exe",
    blurb: "Side-view platformer. Tiny working set.",
    tone: "mist",
    graphics: "dxmt",
    memoryGb: 2,
  },
  {
    id: "tide",
    title: "Low Tide Protocol",
    store: "Local",
    exe: "C:\\Games\\Low Tide Protocol\\tide.exe",
    blurb: "Turn-based chart game. Fine at 2 GB.",
    tone: "laurel",
    graphics: "dxmt",
    memoryGb: 2,
  },
];

export const SEED_GAMES: Game[] = RAW_SEED.map((game) => completeGame(game));

export type Signature =
  | { kind: "paid" }
  | { kind: "free"; days: number }
  | { kind: "expired" };

const WEEK = 7 * 86_400_000;

export function signatureStatus(signing: Signing, signedAt: number, now: number): Signature {
  if (signing === "paid") return { kind: "paid" };
  const days = Math.ceil((signedAt + WEEK - now) / 86_400_000);
  if (days <= 0) return { kind: "expired" };
  return { kind: "free", days };
}

export type JitChecklist = {
  developerMode: boolean;
  vpn: boolean;
  pairing: boolean;
};

export function jitBlockers(check: JitChecklist): string[] {
  const out: string[] = [];
  if (!check.developerMode) out.push("Developer Mode is off.");
  if (!check.vpn) out.push("The loopback VPN is not connected.");
  if (!check.pairing) out.push("This iPhone has no pairing file.");
  return out;
}

/** iOS 18 classic JIT: attach, CS_DEBUGGED, detach. No debugger script. */
export function classicJitLog(ios: string): string[] {
  return [
    `target    iOS ${ios}`,
    "method    classic attach-detach",
    "script    none",
    "vpn       loopback reachable",
    "attach    this process",
    "flag      CS_DEBUGGED set",
    "detach    debugger released",
    "pool      one MAP_JIT region",
    "switch    pthread_jit_write_protect_np",
    "ready     FEX can compile",
  ];
}

export function graphicsLabel(api: GraphicsApi): string {
  return api === "dxmt" ? "DXMT · D3D11 to Metal" : "Native D3D12";
}

export const FIXES: {
  id: string;
  title: string;
  detail: string;
  patch: Partial<Game>;
}[] = [
  {
    id: "windowed",
    title: "Start windowed",
    detail: "Adds -windowed so a game that opens off-screen can be seen.",
    patch: { launchArgs: "-windowed" },
  },
  {
    id: "skip",
    title: "Skip the launcher",
    detail: "Steam starts the game itself, not the studio launcher.",
    patch: { steamTarget: "game" },
  },
  {
    id: "client",
    title: "Start Steam first",
    detail: "For a title that closes unless the client is already up.",
    patch: { steamTarget: "client" },
  },
  {
    id: "vc",
    title: "Visual C++",
    detail: "The game asked for the Visual C++ runtime.",
    patch: { vc: true },
  },
  {
    id: "dotnet",
    title: ".NET",
    detail: "The game asked for .NET.",
    patch: { dotnet: true },
  },
  {
    id: "dxmt",
    title: "Use DXMT",
    detail: "D3D11 titles usually want DXMT.",
    patch: { graphics: "dxmt" },
  },
  {
    id: "d3d12",
    title: "Use D3D12",
    detail: "Some newer titles want the native D3D12 path.",
    patch: { graphics: "d3d12" },
  },
];

export function bootLog(
  game: Game,
  ctx: { ios: string; memoryPlus: boolean; steamOnline: boolean },
): string[] {
  const lines = [
    `ios       ${ctx.ios}`,
    "jit       classic attach-detach",
    "script    none",
    `memory    ${game.memoryGb} GB${ctx.memoryPlus ? "  Memory+" : ""}`,
    `graphics  ${graphicsLabel(game.graphics)}`,
    `cpu       ${game.bits === 32 ? "WoW64 · 32-bit" : "x86-64"}`,
    `lang      ${game.language}`,
  ];
  if (game.store === "Steam") {
    lines.push(ctx.steamOnline ? "steam     online" : "steam     offline — local start");
    if (game.steamTarget === "skip") lines.push("steam     launcher skipped");
    else if (game.steamTarget === "client") lines.push("steam     client first");
    else lines.push("steam     game executable");
  }
  if (game.vc) lines.push("runtime   Visual C++ present");
  if (game.dotnet) lines.push("runtime   .NET present");
  if (game.launchArgs) lines.push(`args      ${game.launchArgs}`);
  if (game.cloud) lines.push(game.cloudKept ? "cloud     backup kept, then sync" : "cloud     sync");
  if (game.mods.length) lines.push(`mods      ${game.mods.length}`);
  lines.push(`launch    ${game.exe}`);
  lines.push("window    ready");
  return lines;
}

export function setupNote(input: {
  ios: string;
  jitOn: boolean;
  vpn: boolean;
  pairing: boolean;
  developerMode: boolean;
  signing: Signing;
}): string {
  return [
    "Madeira · iOS 18",
    `Version: ${input.ios}`,
    "JIT method: classic attach-detach",
    "Debugger script: not used",
    `Developer Mode: ${input.developerMode ? "on" : "off"}`,
    `Loopback VPN: ${input.vpn ? "connected" : "off"}`,
    `Pairing file: ${input.pairing ? "imported" : "missing"}`,
    `JIT: ${input.jitOn ? "on" : "off"}`,
    `Signing: ${input.signing === "paid" ? "paid certificate" : "free Apple ID, 7 days"}`,
  ].join("\n");
}
