#!/usr/bin/env python3
"""Let the Madeira app compile with the Xcode 26 iOS SDK.

UISceneAccessory and registerSceneAccessory exist only in the iOS 27 SDK.
A runtime #available check is not enough: Xcode 26 still type-checks the
call and fails. Look the API up by name so the same source builds on
Xcode 26 and still registers the accessory on iOS 27.
"""
from pathlib import Path
import sys

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
path = ROOT / "app/Madeira/MadeiraApp.swift"
old = '''        let cfg = UISceneConfiguration(name: "External Display", sessionRole: .windowExternalDisplayNonInteractive)
        cfg.delegateClass = ExternalDisplaySceneDelegate.self
        registration = vc.registerSceneAccessory(UISceneAccessory.externalNonInteractive(sceneConfiguration: cfg))
        LogStore.shared.log("[display] TV accessory registered (iOS 27)")
'''
new = '''        let cfg = UISceneConfiguration(name: "External Display", sessionRole: .windowExternalDisplayNonInteractive)
        cfg.delegateClass = ExternalDisplaySceneDelegate.self
        // UISceneAccessory is missing from the iOS 26 SDK. Resolve it at runtime
        // so this file compiles with Xcode 26 and still works on iOS 27.
        let accessorySel = NSSelectorFromString("externalNonInteractiveSceneAccessoryWithConfiguration:")
        let registerSel = NSSelectorFromString("registerSceneAccessory:")
        guard let accessoryClass = NSClassFromString("UISceneAccessory"),
              (accessoryClass as AnyObject).responds(to: accessorySel),
              vc.responds(to: registerSel),
              let accessory = (accessoryClass as AnyObject).perform(accessorySel, with: cfg)?.takeUnretainedValue() else {
            LogStore.shared.log("[display] TV accessory not registered: API missing from this SDK")
            return
        }
        registration = vc.perform(registerSel, with: accessory)?.takeUnretainedValue() as AnyObject?
        LogStore.shared.log("[display] TV accessory registered (iOS 27)")
'''
text = path.read_text()
if old not in text:
    sys.exit(f"patch anchor missing in {path}")
path.write_text(text.replace(old, new, 1))
print(f"patched {path.relative_to(ROOT)}")
