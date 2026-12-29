# Madeira for iOS 18

This repository builds the real Madeira engine (Wine, FEX, DXMT) for iOS 18, using the classic attach-detach JIT path. No madeira-jit.js script is sent.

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
5. Wait. The first run compiles LLVM, FEX, Wine and DXMT and can take several hours. Later runs reuse caches and are shorter. The Mac runner uses Xcode 27 so the engine can compile; the IPA still targets iOS 18.
6. When the run is green, open it and download the artifact **Madeira18-engine-ipa**.

If the run fails, open the failed step and copy the last error. That log is what is needed to fix the next run.

## Install

Sideload the IPA with your Apple ID. A free Apple ID lasts 7 days. Refresh it with the same app. Your games and saves stay.

In Madeira, use **Enable JIT**. It asks StikDebug to attach once and detach. It does not send the iOS 26 script. Then open a game.

## What this changes from upstream Madeira

- Deployment target of the JIT helper is 18.0 instead of 26.0.
- The pool is created with MAP_JIT, or anonymous pages when MAP_JIT is refused, then marked executable. A breakpoint the debugger must answer is not used.
- StikDebug is opened without madeira-jit.js.
- CS_DEBUGGED alone is treated as ready, which is the state left after a one-shot detach on iOS 18.
- iOS 26 availability checks stay in place, so iOS 26-only features stay off on iOS 18.

The rest of the engine is upstream Madeira. This has not been run on a device from this workflow yet. The first green build is the thing to sideload and test.
