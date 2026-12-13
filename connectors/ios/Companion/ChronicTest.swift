import SwiftUI
import Foundation

@main
struct ChronicTest: App {
    var body: some Scene { WindowGroup { Review() } }
}

struct Review: View {
    @Environment(\.scenePhase) private var phase
    @State private var selected = HealthReader.Metric.steps
    @State private var consent = false
    @State private var preview: Data?
    @State private var status = ""
    @State private var busy = false
    @State private var until = Date()
    @State private var job: Task<Void, Never>?
    private let reader = HealthReader()
    private var file: URL {
        FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("samples.json")
    }

    var body: some View {
        Form {
            Text("Synthetic HealthKit test only. Last 24 hours. Sleep means time in bed. No uploads.")
            Toggle("Only synthetic data on this test device", isOn: $consent)
                .disabled(busy)
            Picker("Measurement", selection: $selected) {
                ForEach(HealthReader.Metric.allCases, id: \.self) { m in
                    Text(m.rawValue).tag(m)
                }
            }.disabled(busy)
            Button("Request read access and preview") { fetch(false) }
                .disabled(!consent || busy)
            Text(status)
            if let data = preview {
                Text(String(decoding: data, as: UTF8.self)).font(.caption)
                Button("Save reviewed batch locally") { fetch(true) }
                    .disabled(!consent || busy)
            }
            Button("Clear private export") {
                preview = nil
                do {
                    try FileManager.default.removeItem(at: file)
                    status = "Removed."
                } catch { status = "No export removed." }
            }.disabled(busy)
        }
        .onChange(of: selected) { _ in preview = nil }
        .onChange(of: consent) { _ in preview = nil }
        .onChange(of: phase) { p in
            if p == .background { job?.cancel(); preview = nil }
        }
    }

    @MainActor private func fetch(_ save: Bool) {
        busy = true
        if !save { preview = nil; until = Date() }
        job = Task {
            defer { busy = false }
            do {
                if !save { try await reader.request(selected) }
                let data = try await reader.read(selected, from: until.addingTimeInterval(-86400), until: until)
                try Task.checkCancellation()
                guard let rows = try JSONSerialization.jsonObject(with: data) as? [[String: Any]],
                      Set(rows.compactMap { $0["origin"] as? String }).count == 1 else {
                    status = "Multiple origins. Export disabled."
                    preview = nil
                    return
                }
                if save, let previous = preview, previous == data {
                    var target = file
                    try data.write(to: target, options: [.atomic, .completeFileProtection])
                    var flags = URLResourceValues()
                    flags.isExcludedFromBackup = true
                    try target.setResourceValues(flags)
                    status = "Saved private samples.json. Clear after review."
                    preview = nil
                } else {
                    preview = data
                    status = "Review \(rows.count) synthetic samples."
                }
            } catch { preview = nil; status = "Unavailable, restricted or no visible records." }
        }
    }
}
