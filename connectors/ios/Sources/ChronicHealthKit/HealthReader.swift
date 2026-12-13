import Foundation
import HealthKit

/// Foreground read access for an isolated synthetic test device only.
public final class HealthReader {
    public enum Metric: String, CaseIterable, Hashable {
        case steps, weight, pulse, nutrition, sleep

        var identifier: HKQuantityTypeIdentifier? {
            switch self {
            case .steps: return .stepCount
            case .weight: return .bodyMass
            case .pulse: return .heartRate
            case .nutrition: return .dietaryEnergyConsumed
            case .sleep: return nil
            }
        }

        var unit: (HKUnit, String) {
            switch self {
            case .steps: return (.count(), "1")
            case .weight: return (.gramUnit(with: .kilo), "kg")
            case .pulse: return (HKUnit.count().unitDivided(by: .minute()), "/min")
            case .nutrition: return (.kilocalorie(), "kcal")
            case .sleep: return (.minute(), "min")
            }
        }

        var type: HKSampleType? {
            if let id = identifier { return HKObjectType.quantityType(forIdentifier: id) }
            return HKObjectType.categoryType(forIdentifier: .sleepAnalysis)
        }
    }

    public enum Issue: Error { case unavailable, invalidRange, narrowRange, unknownOrRestricted }
    private let store = HKHealthStore()
    public init() {}

    public func request(_ metric: Metric) async throws {
        guard HKHealthStore.isHealthDataAvailable(), let type = metric.type else {
            throw Issue.unavailable
        }
        // Successful completion only means the authorization interaction finished.
        try await store.requestAuthorization(toShare: [], read: [type])
    }

    public func read(_ metric: Metric, from: Date, until: Date) async throws -> Data {
        guard HKHealthStore.isHealthDataAvailable(), let type = metric.type else {
            throw Issue.unavailable
        }
        guard from < until, until <= Date(), until.timeIntervalSince(from) <= 86400 else {
            throw Issue.invalidRange
        }
        let predicate = HKQuery.predicateForSamples(withStart: from, end: until,
                                                     options: [.strictStartDate, .strictEndDate])
        let samples: [HKSample] = try await withCheckedThrowingContinuation { continuation in
            let query = HKSampleQuery(sampleType: type, predicate: predicate, limit: 501,
                                      sortDescriptors: nil) { _, items, error in
                if let error = error { continuation.resume(throwing: error) }
                else { continuation.resume(returning: items ?? []) }
            }
            store.execute(query)
        }
        try Task.checkCancellation()
        guard samples.count <= 500 else { throw Issue.narrowRange }
        let formatter = ISO8601DateFormatter()
        formatter.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        let captured = formatter.string(from: until)
        var rows = [[String: Any]]()
        for sample in samples {
            let value: Double
            if let quantity = sample as? HKQuantitySample {
                value = quantity.quantity.doubleValue(for: metric.unit.0)
            } else if let sleep = sample as? HKCategorySample, metric == .sleep {
                // Only in-bed intervals. Do not sum overlapping sleep stages.
                guard sleep.value == HKCategoryValueSleepAnalysis.inBed.rawValue else { continue }
                value = floor(sample.endDate.timeIntervalSince(sample.startDate) / 60)
            } else { continue }
            var row: [String: Any] = [
                "platform": "ios", "origin": sample.sourceRevision.source.bundleIdentifier,
                "id": sample.uuid.uuidString, "metric": metric.rawValue,
                "start": formatter.string(from: sample.startDate), "end": NSNull(),
                "recorded": captured, "value": NSDecimalNumber(value: value).stringValue,
                "unit": metric.unit.1
            ]
            if sample.endDate > sample.startDate { row["end"] = formatter.string(from: sample.endDate) }
            rows.append(row)
        }
        guard !rows.isEmpty else { throw Issue.unknownOrRestricted }
        return try JSONSerialization.data(withJSONObject: rows, options: [.sortedKeys])
    }
}
