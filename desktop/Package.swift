// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "CreatorStudioApp",
    platforms: [
        .macOS(.v14)
    ],
    products: [
        .executable(name: "CreatorStudioApp", targets: ["CreatorStudioApp"])
    ],
    targets: [
        .executableTarget(
            name: "CreatorStudioApp",
            path: "Sources/CreatorStudioApp"
        ),
        .testTarget(
            name: "CreatorStudioAppTests",
            dependencies: ["CreatorStudioApp"],
            path: "Tests/CreatorStudioAppTests"
        )
    ]
)
