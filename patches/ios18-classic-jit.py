#!/usr/bin/env python3
"""Make a Madeira checkout run on iOS 18, with the JIT path the device needs.

iOS 18 devices without TXM can use the classic attach-detach path: one
StikDebug attach sets CS_DEBUGGED, then the app maps its own executable
pool. No madeira-jit.js is required there.

TXM devices (M1/M2 iPads, A15 and later iPhones) still refuse to execute
unblessed pages, including on iPadOS 18.7. Those devices keep Madeira's
original debugger protocol: StikDebug stays attached with madeira-jit.js,
BRK #0xf00d prepares the pool, then the debugger detaches.

Compile with Xcode 26 or newer so @available(iOS 26) stays intact. Those
checks keep iOS 26-only APIs off iOS 18 devices.
"""
from pathlib import Path
import sys

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()


def must(path: Path, old: str, new: str) -> None:
    text = path.read_text()
    if old not in text:
        sys.exit(f"patch anchor missing in {path}:\n{old[:160]}")
    path.write_text(text.replace(old, new, 1))
    print(f"patched {path.relative_to(ROOT)}")


def replace_all(path: Path, old: str, new: str) -> None:
    text = path.read_text()
    if old not in text:
        print(f"skip {path.relative_to(ROOT)}: no '{old}'")
        return
    path.write_text(text.replace(old, new))
    print(f"rewrote {old!r} in {path.relative_to(ROOT)}")


# 1. The JIT helper is the only target still pinned to iOS 26.
pbx = ROOT / "app/Madeira.xcodeproj/project.pbxproj"
replace_all(pbx, "IPHONEOS_DEPLOYMENT_TARGET = 26.0;", "IPHONEOS_DEPLOYMENT_TARGET = 18.0;")

# 2. TXM detection, then a hybrid prepare/detach.
jit = ROOT / "app/Madeira/JITAllocator.c"
must(
    jit,
    '#include <os/proc.h>\n',
    '#include <os/proc.h>\n#include <dirent.h>\n',
)

old_brk = '''__attribute__((noinline, optnone))
void *jit26_prepare_region(void *addr, size_t len) {
#if TARGET_OS_SIMULATOR
    vm_address_t va = (vm_address_t)addr;
    if (va == 0) {
        if (vm_allocate(mach_task_self(), &va, len, VM_FLAGS_ANYWHERE) != KERN_SUCCESS)
            return NULL;
    }
    if (vm_protect(mach_task_self(), va, len, FALSE, VM_PROT_READ | VM_PROT_EXECUTE) != KERN_SUCCESS) {
        if (addr == NULL) vm_deallocate(mach_task_self(), va, len);
        return NULL;
    }
    return (void *)va;
#else
    register void *x0 __asm__("x0") = addr;
    register size_t x1 __asm__("x1") = len;
    __asm__ volatile(
        "mov x16, #1\\n"
        "brk #0xf00d\\n"
        : "+r"(x0)
        : "r"(x1)
        : "x16", "memory"
    );
    return x0;
#endif
}'''
new_map = r'''/* TXM firmware is present on M1/M2 iPads and A15+ iPhones even on iOS 18.
   Those kernels refuse to execute a pool the debugger did not bless.
   If preboot cannot be read, assume TXM: the classic path then crashes,
   while the debugger path still works on a non-TXM device. */
bool jit_needs_txm_prepare(void) {
#if TARGET_OS_SIMULATOR
    return false;
#else
    static int cached = -1;
    if (cached >= 0) return cached != 0;

    int found = 0;
    int checked = 0;
    const char *roots[] = { "/System/Volumes/Preboot", "/private/preboot" };
    for (int r = 0; r < 2 && !found; r++) {
        DIR *dir = opendir(roots[r]);
        if (!dir) continue;
        struct dirent *ent;
        while ((ent = readdir(dir)) != NULL) {
            size_t n = strlen(ent->d_name);
            if (n != 36 && n != 96) continue;
            char img[1024];
            int wrote;
            if (n == 36) {
                wrote = snprintf(img, sizeof(img),
                    "%s/%s/boot", roots[r], ent->d_name);
                if (wrote < 0 || wrote >= (int)sizeof(img)) continue;
                DIR *boot = opendir(img);
                if (!boot) continue;
                struct dirent *bent;
                while ((bent = readdir(boot)) != NULL) {
                    if (strlen(bent->d_name) != 96) continue;
                    wrote = snprintf(img, sizeof(img),
                        "%s/%s/boot/%s/usr/standalone/firmware/FUD/Ap,TrustedExecutionMonitor.img4",
                        roots[r], ent->d_name, bent->d_name);
                    if (wrote > 0 && wrote < (int)sizeof(img)) {
                        checked = 1;
                        if (access(img, F_OK) == 0) found = 1;
                    }
                    break;
                }
                closedir(boot);
            } else {
                wrote = snprintf(img, sizeof(img),
                    "%s/%s/usr/standalone/firmware/FUD/Ap,TrustedExecutionMonitor.img4",
                    roots[r], ent->d_name);
                if (wrote > 0 && wrote < (int)sizeof(img)) {
                    checked = 1;
                    if (access(img, F_OK) == 0) found = 1;
                }
            }
            if (found) break;
        }
        closedir(dir);
    }

    if (!found && !checked) {
        jit_log("TXM firmware could not be checked; using the debugger JIT path");
        cached = 1;
    } else {
        jit_log("TXM firmware: %s", found ? "present, debugger must bless the JIT pool" : "absent, classic iOS 18 JIT");
        cached = found ? 1 : 0;
    }
    return cached != 0;
#endif
}

static void *jit18_classic_prepare_region(void *addr, size_t len) {
    /* iOS 18 classic path. CS_DEBUGGED is set once and survives detach, so
       the process can make executable pages without madeira-jit.js.
       pthread_jit_write_protect_np is unavailable in the iOS SDK, so the
       pool is published as RX and StikJITHelper vm_remaps the RW alias. */
    if (len == 0 && addr == NULL) return NULL;
    void *p = addr;
    if (p == NULL) {
        p = mmap(NULL, len, PROT_READ | PROT_WRITE | PROT_EXEC,
                 MAP_PRIVATE | MAP_ANON | MAP_JIT, -1, 0);
        if (p == MAP_FAILED) {
            jit_log("MAP_JIT failed (%s); falling back to anonymous pages", strerror(errno));
            p = mmap(NULL, len, PROT_READ | PROT_WRITE,
                     MAP_PRIVATE | MAP_ANON, -1, 0);
        }
        if (p == MAP_FAILED) {
            jit_log("JIT mmap failed: %s", strerror(errno));
            return NULL;
        }
    }
    if (vm_protect(mach_task_self(), (vm_address_t)p, len, FALSE,
                   VM_PROT_READ | VM_PROT_EXECUTE) != KERN_SUCCESS) {
        jit_log("vm_protect RX failed: %s", strerror(errno));
        if (addr == NULL) munmap(p, len);
        return NULL;
    }
    return p;
}

__attribute__((noinline, optnone))
void *jit26_prepare_region(void *addr, size_t len) {
#if TARGET_OS_SIMULATOR
    vm_address_t va = (vm_address_t)addr;
    if (va == 0) {
        if (vm_allocate(mach_task_self(), &va, len, VM_FLAGS_ANYWHERE) != KERN_SUCCESS)
            return NULL;
    }
    if (vm_protect(mach_task_self(), va, len, FALSE, VM_PROT_READ | VM_PROT_EXECUTE) != KERN_SUCCESS) {
        if (addr == NULL) vm_deallocate(mach_task_self(), va, len);
        return NULL;
    }
    return (void *)va;
#else
    if (!jit_needs_txm_prepare())
        return jit18_classic_prepare_region(addr, len);
    register void *x0 __asm__("x0") = addr;
    register size_t x1 __asm__("x1") = len;
    __asm__ volatile(
        "mov x16, #1\n"
        "brk #0xf00d\n"
        : "+r"(x0)
        : "r"(x1)
        : "x16", "memory"
    );
    return x0;
#endif
}'''
must(jit, old_brk, new_map)

old_detach = '''void jit26_detach(void) {
#if TARGET_OS_SIMULATOR
    return;
#else
    __asm__ volatile(
        "mov x16, #0\\n"
        "brk #0xf00d\\n"
        ::: "x16", "memory"
    );
#endif
}'''
new_detach = '''void jit26_detach(void) {
#if TARGET_OS_SIMULATOR
    return;
#else
    if (!jit_needs_txm_prepare()) {
        /* Classic iOS 18: StikDebug already detached after the one-shot
           attach. CS_DEBUGGED stays set, so there is no debugger to notify. */
        return;
    }
    __asm__ volatile(
        "mov x16, #0\\n"
        "brk #0xf00d\\n"
        ::: "x16", "memory"
    );
#endif
}'''
must(jit, old_detach, new_detach)

header = ROOT / "app/Madeira/JITAllocator.h"
must(
    header,
    "void *jit26_prepare_region(void *addr, size_t len);\n",
    "void *jit26_prepare_region(void *addr, size_t len);\n"
    "bool jit_needs_txm_prepare(void);\n",
)

# 3. TXM devices send madeira-jit.js and wait for a live debugger.
#    Non-TXM iOS 18 keeps the one-shot attach.
helper = ROOT / "app/Madeira/StikJITHelper.swift"
old_open = '''    static func enableJIT(completion: @escaping (Result<Void, Error>) -> Void) {
        guard let bundleID = Bundle.main.bundleIdentifier,
              let scriptData else {
            completion(.failure(RequestError.scriptMissing))
            return
        }
        var components = URLComponents()
        components.scheme = "stikdebug"
        components.host = "enable-jit"
        components.queryItems = [
            URLQueryItem(name: "bundle-id", value: bundleID),
            URLQueryItem(name: "pid", value: String(getpid())),
            URLQueryItem(name: "script-data", value: scriptData.base64EncodedString()),
        ]'''
new_open = '''    static func enableJIT(completion: @escaping (Result<Void, Error>) -> Void) {
        guard let bundleID = Bundle.main.bundleIdentifier else {
            completion(.failure(RequestError.invalidRequest))
            return
        }
        // TXM on iOS 18 still needs madeira-jit.js. Devices without TXM
        // only need a one-shot attach, so the script is omitted there.
        let needsScript = jit_needs_txm_prepare()
        if needsScript && scriptData == nil {
            completion(.failure(RequestError.scriptMissing))
            return
        }
        var components = URLComponents()
        components.scheme = "stikdebug"
        components.host = "enable-jit"
        var items = [
            URLQueryItem(name: "bundle-id", value: bundleID),
            URLQueryItem(name: "pid", value: String(getpid())),
        ]
        if needsScript, let scriptData {
            items.append(URLQueryItem(name: "script-data", value: scriptData.base64EncodedString()))
        }
        components.queryItems = items'''
must(helper, old_open, new_open)

old_ready = '''    static var ready: Bool {
        guard SigningStatus.current.debugged else { return false }
        return !attachCheck || poolTaken || isDebuggerAttached() || (earlyPool != nil && !earlyPoolRefused)
    }'''
new_ready = '''    static var ready: Bool {
        guard SigningStatus.current.debugged else { return false }
        // Classic iOS 18: CS_DEBUGGED survives detach, and that is ready.
        // TXM: the debugger must still be attached to bless the pool.
        if !jit_needs_txm_prepare() { return true }
        return !attachCheck || poolTaken || isDebuggerAttached() || (earlyPool != nil && !earlyPoolRefused)
    }'''
must(helper, old_ready, new_ready)

print("iOS 18 JIT patch applied")
