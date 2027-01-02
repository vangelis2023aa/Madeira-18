// SPDX-License-Identifier: GPL-3.0-or-later
// Performance Lab: per-game diagnostics and experimental thermal options.
// Every switch is off by default. A disabled switch does not change launch behaviour.

import SwiftUI
import UIKit

enum PerformanceLab {
    struct Options: Codable, Equatable {
        var counters = false
        var lpmCap40 = false // kept so an old saved switch still decodes; the 40 FPS hold is gone
        var ecoNative = false
        var fexDiskCache = false
        var stateSkip = false
        var asyncPso = false
        var appleFeatures = false
        var relaxedTso = false
        var reducedX87 = false
        var keepPassOrder = false
        var rebuildShaderSlots = false
        var prefetchReadyAlways = false
        var fexL1128k = false
        var drawScale75 = false
        var drawScale50 = false
        var fexMaxInst = false
        var skipOcclusion = false
        var skipScreenFx = false

        var anyOn: Bool {
            counters || ecoNative || fexDiskCache || stateSkip
                || asyncPso || appleFeatures || relaxedTso || reducedX87
                || keepPassOrder || rebuildShaderSlots || prefetchReadyAlways || fexL1128k
                || drawScale75 || drawScale50 || fexMaxInst || skipOcclusion || skipScreenFx
        }

        init() {}

        init(from decoder: Decoder) throws {
            let c = try decoder.container(keyedBy: CodingKeys.self)
            counters = try c.decodeIfPresent(Bool.self, forKey: .counters) ?? false
            lpmCap40 = try c.decodeIfPresent(Bool.self, forKey: .lpmCap40) ?? false
            ecoNative = try c.decodeIfPresent(Bool.self, forKey: .ecoNative) ?? false
            fexDiskCache = try c.decodeIfPresent(Bool.self, forKey: .fexDiskCache) ?? false
            stateSkip = try c.decodeIfPresent(Bool.self, forKey: .stateSkip) ?? false
            asyncPso = try c.decodeIfPresent(Bool.self, forKey: .asyncPso) ?? false
            appleFeatures = try c.decodeIfPresent(Bool.self, forKey: .appleFeatures) ?? false
            relaxedTso = try c.decodeIfPresent(Bool.self, forKey: .relaxedTso) ?? false
            reducedX87 = try c.decodeIfPresent(Bool.self, forKey: .reducedX87) ?? false
            keepPassOrder = try c.decodeIfPresent(Bool.self, forKey: .keepPassOrder) ?? false
            rebuildShaderSlots = try c.decodeIfPresent(Bool.self, forKey: .rebuildShaderSlots) ?? false
            prefetchReadyAlways = try c.decodeIfPresent(Bool.self, forKey: .prefetchReadyAlways) ?? false
            fexL1128k = try c.decodeIfPresent(Bool.self, forKey: .fexL1128k) ?? false
            drawScale75 = try c.decodeIfPresent(Bool.self, forKey: .drawScale75) ?? false
            drawScale50 = try c.decodeIfPresent(Bool.self, forKey: .drawScale50) ?? false
            fexMaxInst = try c.decodeIfPresent(Bool.self, forKey: .fexMaxInst) ?? false
            skipOcclusion = try c.decodeIfPresent(Bool.self, forKey: .skipOcclusion) ?? false
            skipScreenFx = try c.decodeIfPresent(Bool.self, forKey: .skipScreenFx) ?? false
        }
    }

    static let ownedKeys = [
        "MADEIRA_PERF_LAB",
        "MADEIRA_PERF_COUNTERS",
        "MADEIRA_PERF_LPM_CAP", // clear a leftover cap from an older install
        "MADEIRA_POWER_PROBE",
        "MADEIRA_ECO_NATIVE",
        "FEX_DISKCACHE",
        "MADEIRA_DXMT_STATE_SKIP",
        "MADEIRA_DXMT_ASYNC_PSO",
        "MADEIRA_FEX_APPLE_FEATURES",
        "FEX_TSOENABLED",
        "FEX_X87REDUCEDPRECISION",
        "MADEIRA_PASS_REORDER",
        "MADEIRA_DXMT_ARG_REUSE",
        "MADEIRA_DXMT_PSO_PREFETCH_READY",
        "MADEIRA_FEX_L1_128K",
        "MADEIRA_LAB_DRAW_SCALE",
        "FEX_MAXINST",
        "MADEIRA_DXMT_SKIP_OCCLUSION",
        "MADEIRA_SCREEN_FX",
    ]

    private static let defaults = UserDefaults.standard
    private static var ownedThisLaunch: Set<String> = []

    static func storageKey(for id: UUID) -> String { "madeira.perfLab.\(id.uuidString)" }

    static func options(for id: UUID) -> Options {
        guard let data = defaults.data(forKey: storageKey(for: id)),
              let decoded = try? JSONDecoder().decode(Options.self, from: data) else {
            return Options()
        }
        return decoded
    }

    static func set(_ options: Options, for id: UUID) {
        if options == Options() {
            defaults.removeObject(forKey: storageKey(for: id))
        } else if let data = try? JSONEncoder().encode(options) {
            defaults.set(data, forKey: storageKey(for: id))
        }
    }

    /// 50% wins when both resolution switches are on. Off leaves the chosen size.
    static func scaledResolution(_ size: String, for id: UUID) -> String {
        let opts = options(for: id)
        let scale = opts.drawScale50 ? 50 : opts.drawScale75 ? 75 : 100
        guard scale < 100 else { return size }
        let parts = size.lowercased().split(separator: "x")
        guard parts.count == 2, let w = Int(parts[0]), let h = Int(parts[1]), w > 0, h > 0 else { return size }
        let nw = max(320, (w * scale / 100) & ~1)
        let nh = max(240, (h * scale / 100) & ~1)
        return "\(nw)x\(nh)"
    }

    /// Drop keys this lab set for the previous game. Game config is applied after this.
    static func clearOwned() {
        for key in ownedThisLaunch { unsetenv(key) }
        ownedThisLaunch.removeAll()
    }

    /// Apply this game's lab switches after its own config lines. Off leaves the existing value.
    static func apply(entry: LibraryEntry) {
        let opts = options(for: entry.id)
        guard opts.anyOn else {
            LogStore.shared.log("[perf-lab] \(entry.title): all experimental options off")
            return
        }
        setOwned("MADEIRA_PERF_LAB", "1")
        if opts.counters {
            setOwned("MADEIRA_PERF_COUNTERS", "1")
            setOwned("MADEIRA_POWER_PROBE", "1")
        }
        if opts.ecoNative { setOwned("MADEIRA_ECO_NATIVE", "1") }
        if opts.fexDiskCache { setOwned("FEX_DISKCACHE", "1") }
        if opts.stateSkip { setOwned("MADEIRA_DXMT_STATE_SKIP", "1") }
        if opts.asyncPso { setOwned("MADEIRA_DXMT_ASYNC_PSO", "1") }
        if opts.appleFeatures { setOwned("MADEIRA_FEX_APPLE_FEATURES", "1") }
        if opts.relaxedTso { setOwned("FEX_TSOENABLED", "0") }
        if opts.reducedX87 { setOwned("FEX_X87REDUCEDPRECISION", "1") }
        if opts.keepPassOrder { setOwned("MADEIRA_PASS_REORDER", "0") }
        if opts.rebuildShaderSlots { setOwned("MADEIRA_DXMT_ARG_REUSE", "0") }
        if opts.prefetchReadyAlways { setOwned("MADEIRA_DXMT_PSO_PREFETCH_READY", "0") }
        if opts.fexL1128k { setOwned("MADEIRA_FEX_L1_128K", "1") }
        if opts.drawScale50 { setOwned("MADEIRA_LAB_DRAW_SCALE", "50") }
        else if opts.drawScale75 { setOwned("MADEIRA_LAB_DRAW_SCALE", "75") }
        if opts.fexMaxInst { setOwned("FEX_MAXINST", "15000") }
        if opts.skipOcclusion { setOwned("MADEIRA_DXMT_SKIP_OCCLUSION", "1") }
        if opts.skipScreenFx {
            setOwned("MADEIRA_SCREEN_FX", "0")
            ScreenEffects.atLaunch(["env.MADEIRA_SCREEN_FX": "0"])
        }
        LogStore.shared.log("[perf-lab] \(entry.title): counters=\(opts.counters ? 1 : 0) ecoNative=\(opts.ecoNative ? 1 : 0) fexCache=\(opts.fexDiskCache ? 1 : 0) stateSkip=\(opts.stateSkip ? 1 : 0) asyncPso=\(opts.asyncPso ? 1 : 0) apple=\(opts.appleFeatures ? 1 : 0) relaxedTso=\(opts.relaxedTso ? 1 : 0) x87=\(opts.reducedX87 ? 1 : 0) keepPassOrder=\(opts.keepPassOrder ? 1 : 0) rebuildSlots=\(opts.rebuildShaderSlots ? 1 : 0) prefetchReady=\(opts.prefetchReadyAlways ? 1 : 0) l1_128k=\(opts.fexL1128k ? 1 : 0) scale75=\(opts.drawScale75 ? 1 : 0) scale50=\(opts.drawScale50 ? 1 : 0) maxInst=\(opts.fexMaxInst ? 1 : 0) skipOcc=\(opts.skipOcclusion ? 1 : 0) skipFx=\(opts.skipScreenFx ? 1 : 0)")
        // Session UI starts before this launch worker exports the switches, so the
        // first sampler begin saw counters off. Start it now that they are set.
        if opts.counters {
            let title = entry.title
            DispatchQueue.main.async {
                PerformanceLabSampler.shared.begin(title: title)
            }
        }
    }

    static var countersOn: Bool {
        if flag("MADEIRA_PERF_COUNTERS") { return true }
        if let id = LibraryModel.shared.current { return options(for: id).counters }
        return false
    }
    private static func setOwned(_ key: String, _ value: String) {
        setenv(key, value, 1)
        ownedThisLaunch.insert(key)
    }

    private static func flag(_ name: String) -> Bool {
        guard let raw = getenv(name) else { return false }
        return String(cString: raw) == "1"
    }
}

/// Logs FPS, GPU busy, thermal state, Low Power Mode and battery while a session runs.
/// Starts only when that game's Performance Lab counters switch is on.
final class PerformanceLabSampler {
    static let shared = PerformanceLabSampler()

    private var timer: Timer?
    private var lastFrames: UInt64 = 0
    private var lastTickNS: UInt64 = 0
    private var lastGPUBusy: Double = 0
    private var lastGPUBuffers: UInt64 = 0
    private var title = ""

    func begin(title: String) {
        if !Thread.isMainThread {
            DispatchQueue.main.async { self.begin(title: title) }
            return
        }
        guard PerformanceLab.countersOn else { return }
        let clean = title.replacingOccurrences(of: "\n", with: " ")
        if timer != nil, self.title == clean { return }
        end()
        self.title = clean
        UIDevice.current.isBatteryMonitoringEnabled = true
        madeira_gpu_total_enable(1)
        lastFrames = madeira_shown_frame_count()
        lastTickNS = SessionSummary.nowNS()
        lastGPUBusy = madeira_gpu_total_busy_seconds()
        lastGPUBuffers = madeira_gpu_total_cmdbufs()
        let t = Timer(timeInterval: 5, repeats: true) { [weak self] _ in self?.sample() }
        t.tolerance = 0.4
        RunLoop.main.add(t, forMode: .common)
        timer = t
        LogStore.shared.log("[perf-lab] counters on for \(self.title): [gpu-perf], [xp], [power] and this 5 s line")
        sample()
    }

    func end() {
        timer?.invalidate()
        timer = nil
        if PerformanceLab.countersOn {
            madeira_gpu_total_enable(SessionSummary.gpuMeterWanted ? 1 : 0)
        }
    }

    private func sample() {
        let now = SessionSummary.nowNS()
        let elapsed = now > lastTickNS ? now - lastTickNS : 0
        guard elapsed >= 1_000_000_000 else { return }
        let frames = madeira_shown_frame_count()
        let new = frames >= lastFrames ? min(frames - lastFrames, 1_000_000) : 0
        lastFrames = frames
        lastTickNS = now
        let fps = Int((Double(new) * 1_000_000_000 / Double(elapsed)).rounded())
        let busy = madeira_gpu_total_busy_seconds()
        let buffers = madeira_gpu_total_cmdbufs()
        let elapsedSeconds = max(Double(elapsed) / 1_000_000_000, 0.001)
        var gpuText = "n/a"
        if buffers > lastGPUBuffers {
            let percent = min(100, max(0, Int((max(0, busy - lastGPUBusy) / elapsedSeconds * 100).rounded())))
            gpuText = "\(percent)%"
        }
        lastGPUBusy = busy
        lastGPUBuffers = buffers
        let thermal = ProcessInfo.processInfo.thermalState
        let thermalName: String
        switch thermal {
        case .nominal: thermalName = "nominal"
        case .fair: thermalName = "fair"
        case .serious: thermalName = "serious"
        case .critical: thermalName = "critical"
        @unknown default: thermalName = "unknown"
        }
        let battery = UIDevice.current.batteryLevel
        let batteryText = battery < 0 ? "n/a" : "\(Int((battery * 100).rounded()))%"
        LogStore.shared.log("[perf-lab] \(title): \(fps) fps, GPU busy \(gpuText), thermal \(thermalName), "
                            + "low power \(ProcessInfo.processInfo.isLowPowerModeEnabled ? 1 : 0), "
                            + "eco \(madeira_get_eco() != 0 ? 1 : 0), "
                            + "fast cores held \(madeira_cpu_clamped_seconds()) s, battery \(batteryText), "
                            + "cap \(madeira_get_vsync_locked())")
    }
}

struct PerformanceLabSettings: View {
    @ObservedObject private var library = LibraryModel.shared
    @State private var selectedID: UUID?
    @State private var options = PerformanceLab.Options()

    var body: some View {
        Group {
        Section {
            Text("These switches stay off until you turn them on for one game. They do not change other games, and they do not replace that game's own FPS limit or graphics settings.")
                .font(.subheadline)
                .foregroundStyle(.secondary)
        }
        Section {
            Picker("Game", selection: $selectedID) {
                Text("Choose a game").tag(Optional<UUID>.none)
                ForEach(games) { entry in
                    Text(entry.title).tag(Optional(entry.id))
                }
            }
        } footer: {
            Text("Each option is saved for the chosen game only.")
        }
        if selectedID != nil {
            Section {
                toggle("Session counters",
                       note: "Writes FPS, GPU busy, thermal state, Low Power Mode and battery every 5 seconds, and turns on Madeira's existing GPU and power logs. Small extra cost. Use this for one measured race, then turn it off.",
                       keyPath: \.counters)
                toggle("Helper threads on efficiency cores",
                       note: "Moves Madeira's JIT warmer and stale-pointer healer to the efficiency cores. Game threads stay where they are. Can hitch if those helpers fall behind.",
                       keyPath: \.ecoNative)
                toggle("Keep translated code between runs",
                       note: "Saves FEX translations for this game after the first run. Later launches can start with less translation work. A stale cache can hitch or misbehave until it is cleared.",
                       keyPath: \.fexDiskCache)
                toggle("Skip unchanged Direct3D 11 state",
                       note: "Does not resend Direct3D 11 state the game already set. Can save CPU time in some games and do nothing or draw wrongly in others. Leave this off unless a measured session shows a CPU bottleneck.",
                       keyPath: \.stateSkip)
                toggle("Don't freeze the picture for new shaders",
                       note: "A scene draw whose Metal pipeline is still compiling is left out until it is ready, so a 200–500 ms shader hitch does not stop the frame. An object can appear a moment late. Compute and depth-only passes still wait.",
                       keyPath: \.asyncPso)
                toggle("FEX: Apple CPU features",
                       note: "Lets the translator use CSSC, FRINTTS and RPRES when this device has them. Speed only. The log line FEX: apple-features shows what was found.",
                       keyPath: \.appleFeatures)
                toggle("FEX: relaxed x86 memory order",
                       note: "Turns off FEX TSO emulation for this game. Can raise FPS in Low Power Mode. A game that depends on x86 store order can glitch or crash. Leave off unless a measured race stays correct.",
                       keyPath: \.relaxedTso)
                toggle("FEX: reduced x87 precision",
                       note: "Uses FEX's faster 64-bit x87 path. Fine for many Direct3D games; a title that needs full 80-bit x87 can compute wrongly.",
                       keyPath: \.reducedX87)
            } header: {
                Text("Experimental")
            } footer: {
                Text("Off by default. Restart the game after changing a switch. These options do not bypass iOS power or thermal management. Direct3D 11 already keeps compiled Metal pipelines between runs, starts those compiles when a draw is ready, skips identical binds, merges matching render passes, and the FEX lookup cache can grow to 256K entries.")
            }
            Section {
                toggle("Draw at 75% resolution",
                       note: "Starts this game at 75% of its chosen width and height. The GPU shades fewer pixels, which can lower heat and raise FPS when fill rate matters. The picture is softer. 50% wins if both resolution switches are on.",
                       keyPath: \.drawScale75)
                toggle("Draw at 50% resolution",
                       note: "Starts this game at half its chosen width and height. A larger GPU and thermal cut than 75%, and a softer picture. Use this when a Low Power Mode race is hot or GPU-heavy.",
                       keyPath: \.drawScale50)
                toggle("FEX: larger translation blocks",
                       note: "Raises FEX MaxInst from 5000 to 15000 so one translated block can hold more x86 instructions. Fewer dispatcher exits can raise FPS. A first visit to new code can hitch while the larger block compiles.",
                       keyPath: \.fexMaxInst)
                toggle("Skip occlusion queries",
                       note: "Does not count Metal visibility samples. Queries report that the object was visible. Can save encode and GPU work. Lens flare, occlusion culling, or a query-based effect can look wrong.",
                       keyPath: \.skipOcclusion)
                toggle("Skip screen effects",
                       note: "Turns off this game's screen effects for the session: sharpen, bloom, FXAA, LUTs and the other present filters. Saves a present pass when those effects are on.",
                       keyPath: \.skipScreenFx)
            } header: {
                Text("Frame rate and thermals")
            } footer: {
                Text("Off by default. Restart the game after changing a switch. These options do not bypass Low Power Mode or thermal management.")
            }
            Section {
                toggle("Keep Metal passes in draw order",
                       note: "Turns off the default pass reorder. Use this if a race flickers or a later pass draws too early. Frame rate can fall.",
                       keyPath: \.keepPassOrder)
                toggle("Rebuild every shader-table slot",
                       note: "Shader-table slots are already rebuilt on every encode, so this switch does not change the draw path. It stays so an older saved setting still opens.",
                       keyPath: \.rebuildShaderSlots)
                toggle("Prefetch a pipeline that is already ready",
                       note: "Turns off the skip that avoids rebuilding a ready Metal pipeline on every draw. Use this if a draw uses the wrong pipeline.",
                       keyPath: \.prefetchReadyAlways)
                toggle("FEX: keep the 128K lookup cache",
                       note: "Caps the FEX L1 at the previous 128K entries. Use this if a session runs out of memory. Lookup misses can rise.",
                       keyPath: \.fexL1128k)
            } header: {
                Text("If a race draws wrongly")
            } footer: {
                Text("Off by default. These restore the previous path for one game. They do not turn on the experimental switches above.")
            }
        }
        }
        .onAppear { loadSelection() }
        .onChange(of: selectedID) { _, _ in loadSelection() }
    }

    private var games: [LibraryEntry] {
        library.entries.filter { $0.desktop != true }.sorted { $0.title.localizedCaseInsensitiveCompare($1.title) == .orderedAscending }
    }

    private func toggle(_ title: String, note: String, keyPath: WritableKeyPath<PerformanceLab.Options, Bool>) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            Toggle(title, isOn: binding(keyPath))
            Text(note).font(.footnote).foregroundStyle(.secondary)
        }
        .padding(.vertical, 4)
    }

    private func binding(_ keyPath: WritableKeyPath<PerformanceLab.Options, Bool>) -> Binding<Bool> {
        Binding(
            get: { options[keyPath: keyPath] },
            set: { newValue in
                options[keyPath: keyPath] = newValue
                if let selectedID { PerformanceLab.set(options, for: selectedID) }
            }
        )
    }

    private func loadSelection() {
        if let selectedID {
            options = PerformanceLab.options(for: selectedID)
        } else {
            options = PerformanceLab.Options()
        }
    }
}
