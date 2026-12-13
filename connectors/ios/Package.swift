// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "ChronicHealthKit",
    platforms: [.iOS(.v16)],
    products: [.library(name: "ChronicHealthKit", targets: ["ChronicHealthKit"])],
    targets: [.target(name: "ChronicHealthKit")]
)
