#!/usr/bin/env python3
"""Add Madeira's Performance Lab page and per-game F1/thermal switches.

Every experimental option stays off by default. Disabled switches leave the
existing launch path unchanged.
"""
from pathlib import Path
import shutil
import sys

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
HERE = Path(__file__).resolve().parent


def must(path: Path, old: str, new: str, marker: str | None = None) -> None:
    text = path.read_text()
    token = marker if marker is not None else new
    if token in text:
        print(f"already patched {path.relative_to(ROOT)}")
        return
    if old not in text:
        sys.exit(f"patch anchor missing in {path}:\n{old[:200]}")
    path.write_text(text.replace(old, new, 1))
    print(f"patched {path.relative_to(ROOT)}")


src = HERE / "performance-lab" / "PerformanceLab.swift"
dst = ROOT / "app/Madeira/PerformanceLab.swift"
shutil.copyfile(src, dst)
print(f"wrote {dst.relative_to(ROOT)}")

settings = ROOT / "app/Madeira/SettingsPages.swift"
must(
    settings,
    "        case steam, gog, itch, gamejolt, epic, ea, amazon, xbox, runtimes, displayGraphics, memory, pointer, controllers, jit, signing, storage, saves, drives,\n"
    "             appearance, advanced, logs, credits, compatibility\n",
    "        case steam, gog, itch, gamejolt, epic, ea, amazon, xbox, runtimes, displayGraphics, performanceLab, memory, pointer, controllers, jit, signing, storage, saves, drives,\n"
    "             appearance, advanced, logs, credits, compatibility\n",
    marker="displayGraphics, performanceLab, memory")
must(settings, '            case .displayGraphics: return "Display and Graphics"\n',
     '            case .displayGraphics: return "Display and Graphics"\n'
     '            case .performanceLab: return "Performance Lab"\n',
     marker='case .performanceLab: return "Performance Lab"')
must(settings, '            case .displayGraphics: return "display"\n',
     '            case .displayGraphics: return "display"\n'
     '            case .performanceLab: return "gauge.with.dots.needle.67percent"\n',
     marker='case .performanceLab: return "gauge.with.dots.needle.67percent"')
must(settings, "            case .displayGraphics: return rgb(0x2e8b57)\n",
     "            case .displayGraphics: return rgb(0x2e8b57)\n"
     "            case .performanceLab: return rgb(0xc47b17)\n",
     marker="case .performanceLab: return rgb(0xc47b17)")
must(settings, '            case .displayGraphics: return L("How games are drawn, and their frame rate on this screen.")\n',
     '            case .displayGraphics: return L("How games are drawn, and their frame rate on this screen.")\n'
     '            case .performanceLab: return L("Optional per-game measurements and experimental thermal switches.")\n',
     marker='case .performanceLab: return L("Optional per-game measurements and experimental thermal switches.")')
must(settings, '        ("Games", [.compatibility, .displayGraphics, .memory, .pointer, .controllers, .runtimes]),\n',
     '        ("Games", [.compatibility, .displayGraphics, .performanceLab, .memory, .pointer, .controllers, .runtimes]),\n',
     marker=".displayGraphics, .performanceLab, .memory")
must(settings, "        case .memory: RuntimeMemorySyncSettings(open: { sheet = $0 }, refresh: refresh)\n",
     "        case .performanceLab: PerformanceLabSettings()\n"
     "        case .memory: RuntimeMemorySyncSettings(open: { sheet = $0 }, refresh: refresh)\n",
     marker="case .performanceLab: PerformanceLabSettings()")

pbx = ROOT / "app/Madeira.xcodeproj/project.pbxproj"
must(pbx,
     "\t\tA10007A1 /* SettingsPages.swift in Sources */ = {isa = PBXBuildFile; fileRef = A20007A1 /* SettingsPages.swift */; };\n",
     "\t\tA10007A1 /* SettingsPages.swift in Sources */ = {isa = PBXBuildFile; fileRef = A20007A1 /* SettingsPages.swift */; };\n"
     "\t\tA1PL0001 /* PerformanceLab.swift in Sources */ = {isa = PBXBuildFile; fileRef = A2PL0001 /* PerformanceLab.swift */; };\n",
     marker="A1PL0001 /* PerformanceLab.swift in Sources */")
must(pbx,
     "\t\tA20007A1 /* SettingsPages.swift */ = {isa = PBXFileReference; lastKnownFileType = sourcecode.swift; path = \"SettingsPages.swift\"; sourceTree = \"<group>\"; };\n",
     "\t\tA20007A1 /* SettingsPages.swift */ = {isa = PBXFileReference; lastKnownFileType = sourcecode.swift; path = \"SettingsPages.swift\"; sourceTree = \"<group>\"; };\n"
     "\t\tA2PL0001 /* PerformanceLab.swift */ = {isa = PBXFileReference; lastKnownFileType = sourcecode.swift; path = PerformanceLab.swift; sourceTree = \"<group>\"; };\n",
     marker="A2PL0001 /* PerformanceLab.swift */ = {isa = PBXFileReference")
must(pbx,
     "\t\t\t\tA20007A1 /* SettingsPages.swift */,\n",
     "\t\t\t\tA20007A1 /* SettingsPages.swift */,\n"
     "\t\t\t\tA2PL0001 /* PerformanceLab.swift */,\n",
     marker="A2PL0001 /* PerformanceLab.swift */,")
must(pbx,
     "\t\t\t\tA10007A1 /* SettingsPages.swift in Sources */,\n",
     "\t\t\t\tA10007A1 /* SettingsPages.swift in Sources */,\n"
     "\t\t\t\tA1PL0001 /* PerformanceLab.swift in Sources */,\n",
     marker="A1PL0001 /* PerformanceLab.swift in Sources */,")

library = ROOT / "app/Madeira/Library.swift"
must(library,
     "    func applyEnvironment() {\n        configureLaunch()\n",
     "    func applyEnvironment() {\n        configureLaunch()\n"
     "        PerformanceLab.clearOwned()   // previous game's lab keys; this game's config follows\n",
     marker="PerformanceLab.clearOwned()   // previous game's lab keys")
must(library,
     "        TestDefaults.logFixesForGame(gameLines)   // [fixes] in this game's own log\n",
     "        TestDefaults.logFixesForGame(gameLines)   // [fixes] in this game's own log\n"
     "        PerformanceLab.apply(entry: self)   // after game config; off leaves that config alone\n",
     marker="PerformanceLab.apply(entry: self)")
must(library,
     "        SessionSummary.shared.begin(title: entry.title)   // (session-summary) one line on how the session ran\n",
     "        SessionSummary.shared.begin(title: entry.title)   // (session-summary) one line on how the session ran\n"
     "        PerformanceLabSampler.shared.begin(title: entry.title)\n",
     marker="PerformanceLabSampler.shared.begin(title: entry.title)")
must(library,
     "        SessionSummary.shared.end()   // (session-summary) the final line\n",
     "        SessionSummary.shared.end()   // (session-summary) the final line\n"
     "        PerformanceLabSampler.shared.end()\n"
     "        PerformanceLab.clearOwned()\n",
     marker="PerformanceLabSampler.shared.end()")

bridge = ROOT / "app/Madeira/WineProcessBridge.m"
must(bridge,
     "                    fprintf(stderr, \"[madeira-env] game %s=%s\\n\", k.UTF8String, v.UTF8String);\n"
     "                }\n"
     "                /* openssl-old-sha (env.MADEIRA_OPENSSL_OLD_SHA = 0 turns it off).",
     "                    fprintf(stderr, \"[madeira-env] game %s=%s\\n\", k.UTF8String, v.UTF8String);\n"
     "                }\n"
     "                /* Performance Lab: keep this game's lab switches after madeira.cfg and game config. */\n"
     "                if (getenv(\"MADEIRA_PERF_LAB\") && !strcmp(getenv(\"MADEIRA_PERF_LAB\"), \"1\")) {\n"
     "                    if (getenv(\"MADEIRA_PERF_COUNTERS\") && !strcmp(getenv(\"MADEIRA_PERF_COUNTERS\"), \"1\"))\n"
     "                        setenv(\"MADEIRA_POWER_PROBE\", \"1\", 1);\n"
     "                    if (getenv(\"MADEIRA_PERF_LPM_CAP\") && !strcmp(getenv(\"MADEIRA_PERF_LPM_CAP\"), \"1\"))\n"
     "                        setenv(\"MADEIRA_PERF_LPM_CAP\", \"1\", 1);\n"
     "                    if (getenv(\"MADEIRA_ECO_NATIVE\") && !strcmp(getenv(\"MADEIRA_ECO_NATIVE\"), \"1\"))\n"
     "                        setenv(\"MADEIRA_ECO_NATIVE\", \"1\", 1);\n"
     "                    if (getenv(\"FEX_DISKCACHE\") && !strcmp(getenv(\"FEX_DISKCACHE\"), \"1\"))\n"
     "                        setenv(\"FEX_DISKCACHE\", \"1\", 1);\n"
     "                    if (getenv(\"MADEIRA_DXMT_STATE_SKIP\") && !strcmp(getenv(\"MADEIRA_DXMT_STATE_SKIP\"), \"1\"))\n"
     "                        setenv(\"MADEIRA_DXMT_STATE_SKIP\", \"1\", 1);\n"
     "                    if (getenv(\"MADEIRA_DXMT_ASYNC_PSO\") && !strcmp(getenv(\"MADEIRA_DXMT_ASYNC_PSO\"), \"1\"))\n"
     "                        setenv(\"MADEIRA_DXMT_ASYNC_PSO\", \"1\", 1);\n"
     "                    if (getenv(\"MADEIRA_FEX_APPLE_FEATURES\") && !strcmp(getenv(\"MADEIRA_FEX_APPLE_FEATURES\"), \"1\"))\n"
     "                        setenv(\"MADEIRA_FEX_APPLE_FEATURES\", \"1\", 1);\n"
     "                    if (getenv(\"FEX_TSOENABLED\") && !strcmp(getenv(\"FEX_TSOENABLED\"), \"0\"))\n"
     "                        setenv(\"FEX_TSOENABLED\", \"0\", 1);\n"
     "                    if (getenv(\"FEX_X87REDUCEDPRECISION\") && !strcmp(getenv(\"FEX_X87REDUCEDPRECISION\"), \"1\"))\n"
     "                        setenv(\"FEX_X87REDUCEDPRECISION\", \"1\", 1);\n"
     "                    fprintf(stderr, \"[perf-lab] kept this game's lab switches after config export\\n\");\n"
     "                }\n"
     "                /* openssl-old-sha (env.MADEIRA_OPENSSL_OLD_SHA = 0 turns it off).",
     marker="setenv(\"MADEIRA_DXMT_ASYNC_PSO\", \"1\", 1)")

pacing = ROOT / "app/Madeira/FPSOverlay.swift"
must(pacing,
     "    private var ecoLogged = false           // and when Eco mode did (eco-notice-slow)\n",
     "    private var ecoLogged = false           // and when Eco mode did (eco-notice-slow)\n"
     "    private var lpmHeld = false             // Performance Lab: 40 FPS while Low Power Mode is on\n",
     marker="private var lpmHeld = false")
must(pacing,
     "        handsOff = false; hold = HeatHold(); power = PowerNoticeRule(); alwaysState = nil; lowPowerLogged = nil; ecoLogged = false\n",
     "        handsOff = false; hold = HeatHold(); power = PowerNoticeRule(); alwaysState = nil; lowPowerLogged = nil; ecoLogged = false; lpmHeld = false\n",
     marker="ecoLogged = false; lpmHeld = false")
must(pacing,
     "        notice = nil; heldFPS = nil\n",
     "        notice = nil; heldFPS = nil; lpmHeld = false\n",
     marker="heldFPS = nil; lpmHeld = false")
must(pacing,
     "        guard !handsOff else { return }\n        switch Self.rule {\n",
     "        guard !handsOff else { return }\n"
     "        if paceLowPowerLab(lowPower: lowPower, mode: mode) { return }\n"
     "        switch Self.rule {\n",
     marker="paceLowPowerLab(lowPower: lowPower, mode: mode)")
must(pacing,
     "    /// Only the 60 cap (the default) is held: MAX, RAW, 40 and 30 were picked for this game.\n",
     "    /// Performance Lab, off unless this game set MADEIRA_PERF_LPM_CAP=1.\n"
     "    /// Holds 40 FPS only while Low Power Mode is on and the session was at the 60 limit.\n"
     "    private func paceLowPowerLab(lowPower: Bool, mode: Int32) -> Bool {\n"
     "        guard PerformanceLab.lpmCapEnabled, ProMotionIntent.has40Cap else {\n"
     "            if lpmHeld { release(why: \"Performance Lab Low Power Mode cap off\"); lpmHeld = false }\n"
     "            return false\n"
     "        }\n"
     "        if lpmHeld {\n"
     "            if !lowPower {\n"
     "                release(why: \"Low Power Mode off\")\n"
     "                lpmHeld = false\n"
     "                return false\n"
     "            }\n"
     "            if madeira_get_vsync_locked() != ourMode { userChose(); lpmHeld = false; return true }\n"
     "            return true\n"
     "        }\n"
     "        guard lowPower, mode == 1 else { return false }\n"
     "        restoreMode = mode; ourMode = 4\n"
     "        apply(4)\n"
     "        heldFPS = 40\n"
     "        lpmHeld = true\n"
     "        LogStore.shared.log(\"[perf-lab] Low Power Mode: holding 40 FPS (MADEIRA_PERF_LPM_CAP)\")\n"
     "        return true\n"
     "    }\n"
     "\n"
     "    /// Only the 60 cap (the default) is held: MAX, RAW, 40 and 30 were picked for this game.\n",
     marker="private func paceLowPowerLab(lowPower: Bool, mode: Int32) -> Bool")

print("Performance Lab patch applied")
