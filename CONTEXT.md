# Context for Madeira iOS 18 port

This file summarizes the ongoing work so a new chat in Grok Build (or any other tool) can continue without the previous conversation.

## Goal

Port the full Madeira engine (Wine + FEX + DXMT) to **iOS 18**.

- Devices without TXM: one-shot StikDebug attach sets `CS_DEBUGGED`, then detaches. The pool is `MAP_JIT` or anonymous pages. No `madeira-jit.js`.
- TXM devices, including the user's M2 iPad on iPadOS 18.7.8: keep the original debugger protocol. `CS_DEBUGGED` alone is not enough; the pool must be blessed with `madeira-jit.js` and BRK `#0xf00d`.

UI is secondary. The engine and features should match the original Madeira as closely as possible.

## User constraints

- Repo: https://github.com/vangelis2023aa/Madeira-18.git
- Hardware: Intel Mac on macOS Ventura with an older Xcode (cannot easily build the full engine locally).
- Also has an M2 iPad.
- Prefers building via GitHub Actions on a Mac runner.

## What is already prepared

In this repo (or the files we prepared to add):

- `patches/ios18-classic-jit.py` — applies the iOS 18 classic JIT changes to a Madeira checkout:
  - Lowers `IPHONEOS_DEPLOYMENT_TARGET = 26.0` to `18.0`.
  - Leaves `@available(iOS 26` unchanged so iOS 26-only APIs stay gated. The workflow compiles with Xcode 27.
  - Detects TXM from the Trusted Execution Monitor firmware file. If that check cannot run, it assumes TXM.
  - Non-TXM: `jit26_prepare_region` uses `mmap(MAP_JIT)` and a CS_DEBUGGED anonymous fallback, then `vm_protect` RX. The iOS SDK marks `pthread_jit_write_protect_np` unavailable, so the pool stays dual-mapped through the existing `vm_remap` RW alias. `enableJIT` does not send the script and `ready` is just `CS_DEBUGGED`.
  - TXM: original BRK prepare/detach, script, and debugger-attached ready check.
- `patches/performance-lab.py` — adds Settings › Performance Lab. Per-game switches stay off by default: session counters, helper threads on efficiency cores, FEX disk cache, Direct3D 11 state-skip, async PSO, FEX Apple CPU features, relaxed TSO, and reduced x87. Extra per-game switches, also off by default, draw at 75% or 50% resolution, raise FEX MaxInst to 15000, skip occlusion queries, or skip screen effects. Extra per-game rollbacks restore the previous pass order, shader-table rebuild, ready-pipeline prefetch, or 128K FEX L1. Session counters start after the launch worker exports the switches. The 40 FPS Low Power Mode hold was removed; Display and Graphics already has a 30 FPS cap.
- `patches/f1-lpm-perf.py` — Direct3D 11 keeps Metal pipelines in Documents, starts a compile only when a draw has the final state, and dirties only the slots that hold a mapped dynamic buffer. A bound UAV is uploaded again only when that binding or its mapped buffer changes. Adjacent compute passes are merged, and the FEX L1 uses four ways. Identical Direct3D 11 binds are skipped, a ready pipeline is not prefetched again, pipeline-cache hits take a shared lock, independent Metal passes are reordered, and the iOS FEX L1 ceiling is 256K entries. Matching render passes that only differed by argument buffer are merged, a shader or constant table is reused when access() still records the same GPU addresses, the iOS FEX L1 starts at 128K entries, and a Metal pipeline or buffer-offset bind is skipped when that encoder already has the same state. Shader-table slots stay fully encoded so each pass still records its resources. The 3182baf F1 Low Power Mode races sat at 40 fps with the FEX cache on and 41 fps with it off; encode prep was still about 9.5 ms and the 128K L1 was full. The 989b57c IPA did not raise that FPS.
- `.github/workflows/engine-ipa.yml` — GitHub Actions workflow that:
  - Checks out this repo (to get the patch).
  - Clones `https://github.com/willfaust/Madeira.git`.
  - Runs the patch.
  - Installs build deps with Homebrew.
  - Runs `tools/build-ipa.sh` on `macos-26` (Apple Silicon, Xcode 26.6). The IPA still targets iOS 18.
  - Uploads `Madeira.ipa` as the artifact `Madeira18-engine-ipa`.
  - Trigger: `workflow_dispatch` only. Timeout 360 minutes.
- `README.md` — instructions for running the workflow and sideloading.

## Next steps (suggested)

1. Make sure the three items above are committed and pushed to the `Madeira-18` repo.
2. On GitHub, open **Actions** → **Build Madeira engine for iOS 18** → **Run workflow**.
3. The first run will take several hours (compiles LLVM, FEX, Wine, DXMT, etc.).
4. Download the artifact when it finishes and sideload with SideStore / AltStore / Sideloadly.
5. Test Enable JIT and launch a game. On the M2 iPad, Enable JIT must leave StikDebug attached with Madeira's script.

## Notes / risks

- Upstream Madeira’s own CI uses `xcode-27`. Hosted Apple Silicon Mac jobs were not acquired earlier on 2026-12-30, so one run used `macos-26-intel`; that Intel job sat in Homebrew for hours, and the workflow is back on `macos-26`. The first run compiled the app, then failed because GitHub Actions skips the 32-bit Windows DLL farm unless CI builds it first.
- Free GitHub macOS minutes are limited and cost 10×. Keep the repo public and only run the workflow when needed.
- The first iOS 18 IPA used the classic path on every device. Enable JIT succeeded on an iPad14,5 / iPadOS 18.7.8, then F1 2020 crashed executing the unblessed trampoline at the start of the JIT pool. That M2 iPad has TXM, so the classic path is kept only when TXM is absent.
- The dual-map / MAP_JIT path existed in earlier Madeira work; the current upstream code prefers the BRK / script path for TXM.

## Original request (short)

“Make this app support iOS 18, with iOS 18 JIT too instead of 26 JIT (doesn’t need scripts)” + keep all the original Madeira features + produce a sideloadable IPA, preferably via GitHub Actions.
