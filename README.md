# Madeira for iOS 18

This repository builds the real Madeira engine (Wine, FEX, DXMT) for iOS 18. Devices without TXM use the classic attach-detach JIT path. TXM devices, including M1 and M2 iPads, keep Madeira's debugger script so the JIT pool can be blessed.

## What you need

- A **public** GitHub repository. Private repos usually cannot run the free Mac build.
- An iPhone or iPad on **iOS 18**.
- StikDebug, plus WireGuard or LocalDevVPN, for the one-shot debugger attach.
- SideStore, AltStore, Sideloadly, or Plume to install the IPA.

## Build the IPA

1. On GitHub, open this repository.
2. Open **Actions**.
3. Open **Build Madeira engine for iOS 18**.
4. Click **Run workflow**.
5. Wait. The first run compiles LLVM, FEX, Wine and DXMT and can take several hours. Later runs reuse caches and are shorter. The Mac runner selects Xcode 26 so the engine can compile; the IPA still targets iOS 18.
6. When the run is green, open it and download the artifact **Madeira18-engine-ipa**.

If the run fails, open the failed step and copy the last error. That log is what is needed to fix the next run.

## Install

Sideload the IPA with your Apple ID. A free Apple ID lasts 7 days. Refresh it with the same app. Your games and saves stay.

In Madeira, use **Enable JIT**. On an M1 or M2 iPad, StikDebug stays attached with Madeira's script until the game starts, because that chip has TXM. On an iOS 18 device without TXM, StikDebug attaches once and detaches. Then open a game.

## What this changes from upstream Madeira

- Deployment target of the JIT helper is 18.0 instead of 26.0.
- Devices without TXM create the pool with MAP_JIT, or anonymous pages when MAP_JIT is refused, then mark it executable.
- TXM devices keep the original BRK #0xf00d pool request and send madeira-jit.js, because CS_DEBUGGED alone cannot make those pages executable.
- CS_DEBUGGED alone is treated as ready only when TXM is absent.
- iOS 26 availability checks stay in place, so iOS 26-only features stay off on iOS 18.
- Settings has a Performance Lab page. Its per-game switches stay off until you turn them on. Session counters log FPS, GPU busy, thermal state, Low Power Mode and battery. The other switches are optional: helper threads on efficiency cores, FEX translation cache, Direct3D 11 state-skip, async shader compiles, FEX Apple CPU features, relaxed FEX memory order, and reduced x87 precision. Frame-rate and thermal switches, also off by default, draw at 75% or 50% resolution, raise FEX MaxInst to 15000, skip occlusion queries, or skip screen effects. Extra rollbacks restore the previous pass order, shader-table rebuild, ready-pipeline prefetch, or 128K FEX lookup cache. The frame cap stays in Display and Graphics, including 30 FPS.
- Direct3D 11 keeps compiled Metal pipelines between runs in Documents, and starts a compile when a draw has its final shaders. Binding one shader at a time no longer compiles mismatched pairs. A dynamic buffer Map dirties only the slots that hold that buffer. A UAV that stays bound is uploaded again only when that binding changes. Adjacent compute passes are merged, and the FEX lookup cache uses four ways. Identical Direct3D 11 binds are skipped, a ready pipeline is not prefetched again, pipeline-cache hits take a shared lock, independent Metal passes are reordered, and the FEX lookup cache can grow to 256K entries. Matching render passes that only differed by argument buffer are merged, a shader or constant table is reused when access() still records the same GPU addresses, the iOS FEX L1 starts at 128K entries, and a Metal pipeline or buffer-offset bind is skipped when that encoder already has the same state. Shader-table slots are still encoded in full, because each encode has to record the resource for that pass. `MADEIRA_DXMT_PSO_ARCHIVE=0`, `MADEIRA_DXMT_PSO_PREFETCH=0`, `MADEIRA_DXMT_MAP_DIRTY_BOUND=0`, `MADEIRA_DXMT_UAV_DIRTY=0`, `MADEIRA_PASS_MERGE_COMPUTE=0`, `MADEIRA_DXMT_IDENTICAL_STATE=0`, `MADEIRA_DXMT_PSO_PREFETCH_READY=0`, `MADEIRA_DXMT_PSO_SHARED_LOCK=0`, `MADEIRA_DXMT_ARG_REUSE=0`, `MADEIRA_PASS_REORDER=0`, `MADEIRA_FEX_L1_128K=1`, `MADEIRA_PASS_MERGE_ARGBUF=0`, `MADEIRA_DXMT_TABLE_REUSE=0`, `MADEIRA_FEX_L1_START_MIN=1`, or `MADEIRA_WMT_SKIP_REDUNDANT=0` turns the matching part off.

The rest of the engine is upstream Madeira. The first iOS 18 IPA enabled JIT on an M2 iPad, then crashed because that chip still needs the debugger to bless the JIT pool. Install the next IPA from this workflow and enable JIT from Madeira so StikDebug stays attached with the script.
