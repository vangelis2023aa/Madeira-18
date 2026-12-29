#!/usr/bin/env python3
"""Restore the pre-iOS 26 JIT path in a Madeira checkout.

On iOS 18 the kernel keeps CS_DEBUGGED after a one-shot debugger attach, so
the app can create executable memory with MAP_JIT and
pthread_jit_write_protect_np. No persistent madeira-jit.js is required.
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

# 1. Deployment target: the JIT helper is the only target pinned to 26.
pbx = ROOT / "app/Madeira.xcodeproj/project.pbxproj"
replace_all(pbx, "IPHONEOS_DEPLOYMENT_TARGET = 26.0;", "IPHONEOS_DEPLOYMENT_TARGET = 18.0;")

# 2. Xcode 16 (macos-15) does not know @available(iOS 26). Gate those paths on 18.
for f in (ROOT / "app").rglob("*"):
    if f.suffix in {".swift", ".m", ".h", ".c"} and "@available(iOS 26" in f.read_text(errors="ignore"):
        replace_all(f, "@available(iOS 26", "@available(iOS 18")

# 3. Pool allocation: MAP_JIT instead of BRK #0xf00d.
jit = ROOT / "app/Madeira/JITAllocator.c"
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
new_map = '''__attribute__((noinline, optnone))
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
    /* iOS 18 classic path. CS_DEBUGGED is set once and survives detach, so
       MAP_JIT is legal and no madeira-jit.js has to stay attached. */
    if (addr != NULL) {
        pthread_jit_write_protect_np(1);
        return addr;
    }
    if (len == 0) return NULL;
    void *p = mmap(NULL, len, PROT_READ | PROT_WRITE,
                   MAP_PRIVATE | MAP_ANON | MAP_JIT, -1, 0);
    if (p == MAP_FAILED) {
        jit_log("MAP_JIT failed: %s", strerror(errno));
        return NULL;
    }
    pthread_jit_write_protect_np(1);
    return p;
#endif
}'''
must(jit, old_brk, new_map)

# 4. Do not require or send the debugger script. Attach only.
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
        // iOS 18: attach and detach. Do not send madeira-jit.js.
        var components = URLComponents()
        components.scheme = "stikdebug"
        components.host = "enable-jit"
        components.queryItems = [
            URLQueryItem(name: "bundle-id", value: bundleID),
            URLQueryItem(name: "pid", value: String(getpid())),
        ]'''
must(helper, old_open, new_open)

# Treat CS_DEBUGGED alone as ready, which is the post-detach state on iOS 18.
old_ready = '''    static var ready: Bool {
        guard SigningStatus.current.debugged else { return false }
        return !attachCheck || poolTaken || isDebuggerAttached() || (earlyPool != nil && !earlyPoolRefused)
    }'''
new_ready = '''    static var ready: Bool {
        // iOS 18 classic: the flag survives detach, and that is the ready state.
        return SigningStatus.current.debugged
    }'''
must(helper, old_ready, new_ready)

print("iOS 18 classic JIT patch applied")
