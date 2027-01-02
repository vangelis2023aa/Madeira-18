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
     "    var launchResolution: String {\n"
     "        let size = ResolutionChoices.effective(resolution)\n"
     "        let wide = ownLine(\"env.MADEIRA_WIDE_MONITOR\") ?? MadeiraConfig.get(\"env.MADEIRA_WIDE_MONITOR\")\n"
     "        guard desktop != true, wide == \"1\" || wide == \"720\" else { return size }\n"
     "        return ResolutionChoices.atLeastWidescreen(size, minLines: wide == \"720\" ? 720 : 0)\n"
     "    }\n",
     "    var launchResolution: String {\n"
     "        let size = PerformanceLab.scaledResolution(ResolutionChoices.effective(resolution), for: id)\n"
     "        let wide = ownLine(\"env.MADEIRA_WIDE_MONITOR\") ?? MadeiraConfig.get(\"env.MADEIRA_WIDE_MONITOR\")\n"
     "        guard desktop != true, wide == \"1\" || wide == \"720\" else { return size }\n"
     "        return ResolutionChoices.atLeastWidescreen(size, minLines: wide == \"720\" ? 720 : 0)\n"
     "    }\n",
     marker="PerformanceLab.scaledResolution(ResolutionChoices.effective(resolution), for: id)")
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
     "                    if (getenv(\"MADEIRA_PASS_REORDER\") && !strcmp(getenv(\"MADEIRA_PASS_REORDER\"), \"0\"))\n"
     "                        setenv(\"MADEIRA_PASS_REORDER\", \"0\", 1);\n"
     "                    if (getenv(\"MADEIRA_DXMT_ARG_REUSE\") && !strcmp(getenv(\"MADEIRA_DXMT_ARG_REUSE\"), \"0\"))\n"
     "                        setenv(\"MADEIRA_DXMT_ARG_REUSE\", \"0\", 1);\n"
     "                    if (getenv(\"MADEIRA_DXMT_PSO_PREFETCH_READY\") && !strcmp(getenv(\"MADEIRA_DXMT_PSO_PREFETCH_READY\"), \"0\"))\n"
     "                        setenv(\"MADEIRA_DXMT_PSO_PREFETCH_READY\", \"0\", 1);\n"
     "                    if (getenv(\"MADEIRA_FEX_L1_128K\") && !strcmp(getenv(\"MADEIRA_FEX_L1_128K\"), \"1\"))\n"
     "                        setenv(\"MADEIRA_FEX_L1_128K\", \"1\", 1);\n"
     "                    if (getenv(\"MADEIRA_LAB_DRAW_SCALE\") && getenv(\"MADEIRA_LAB_DRAW_SCALE\")[0])\n"
     "                        setenv(\"MADEIRA_LAB_DRAW_SCALE\", getenv(\"MADEIRA_LAB_DRAW_SCALE\"), 1);\n"
     "                    if (getenv(\"FEX_MAXINST\") && !strcmp(getenv(\"FEX_MAXINST\"), \"15000\"))\n"
     "                        setenv(\"FEX_MAXINST\", \"15000\", 1);\n"
     "                    if (getenv(\"MADEIRA_DXMT_SKIP_OCCLUSION\") && !strcmp(getenv(\"MADEIRA_DXMT_SKIP_OCCLUSION\"), \"1\"))\n"
     "                        setenv(\"MADEIRA_DXMT_SKIP_OCCLUSION\", \"1\", 1);\n"
     "                    if (getenv(\"MADEIRA_SCREEN_FX\") && !strcmp(getenv(\"MADEIRA_SCREEN_FX\"), \"0\"))\n"
     "                        setenv(\"MADEIRA_SCREEN_FX\", \"0\", 1);\n"
     "                    fprintf(stderr, \"[perf-lab] kept this game's lab switches after config export\\n\");\n"
     "                }\n"
     "                /* openssl-old-sha (env.MADEIRA_OPENSSL_OLD_SHA = 0 turns it off).",
     marker="setenv(\"MADEIRA_DXMT_ASYNC_PSO\", \"1\", 1)")
must(bridge,
     "                    if (getenv(\"MADEIRA_FEX_L1_128K\") && !strcmp(getenv(\"MADEIRA_FEX_L1_128K\"), \"1\"))\n"
     "                        setenv(\"MADEIRA_FEX_L1_128K\", \"1\", 1);\n"
     "                    fprintf(stderr, \"[perf-lab] kept this game's lab switches after config export\\n\");\n",
     "                    if (getenv(\"MADEIRA_FEX_L1_128K\") && !strcmp(getenv(\"MADEIRA_FEX_L1_128K\"), \"1\"))\n"
     "                        setenv(\"MADEIRA_FEX_L1_128K\", \"1\", 1);\n"
     "                    if (getenv(\"MADEIRA_LAB_DRAW_SCALE\") && getenv(\"MADEIRA_LAB_DRAW_SCALE\")[0])\n"
     "                        setenv(\"MADEIRA_LAB_DRAW_SCALE\", getenv(\"MADEIRA_LAB_DRAW_SCALE\"), 1);\n"
     "                    if (getenv(\"FEX_MAXINST\") && !strcmp(getenv(\"FEX_MAXINST\"), \"15000\"))\n"
     "                        setenv(\"FEX_MAXINST\", \"15000\", 1);\n"
     "                    if (getenv(\"MADEIRA_DXMT_SKIP_OCCLUSION\") && !strcmp(getenv(\"MADEIRA_DXMT_SKIP_OCCLUSION\"), \"1\"))\n"
     "                        setenv(\"MADEIRA_DXMT_SKIP_OCCLUSION\", \"1\", 1);\n"
     "                    if (getenv(\"MADEIRA_SCREEN_FX\") && !strcmp(getenv(\"MADEIRA_SCREEN_FX\"), \"0\"))\n"
     "                        setenv(\"MADEIRA_SCREEN_FX\", \"0\", 1);\n"
     "                    fprintf(stderr, \"[perf-lab] kept this game's lab switches after config export\\n\");\n",
     marker="setenv(\"MADEIRA_DXMT_SKIP_OCCLUSION\", \"1\", 1)")

print("Performance Lab patch applied")
