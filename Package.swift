// swift-tools-version: 6.2

import PackageDescription

// The pkg-config mode accepts a libgit2.pc from any supplier. Manual mode
// leaves header and library search paths to the consumer; see CONTRIBUTING.md.
func libgit2PkgConfig() -> String {
  Context.environment["LIBGIT2_PKG_CONFIG"] ?? "libgit2"
}

#if os(Linux)
  let git2Providers: [SystemPackageProvider] = [.apt(["libgit2-dev"])]
#else
  let git2Providers: [SystemPackageProvider] = []
#endif

let package = Package(
  name: "Pinewind",
  platforms: [
    .macOS(.v15),
    .iOS(.v16),
  ],
  products: [
    .library(name: "PinewindCore", targets: ["PinewindCore"]),
    .library(name: "PinewindCommands", targets: ["PinewindCommands"]),
    .executable(name: "pinewind", targets: ["PinewindCLI"]),
  ],
  traits: [
    .trait(name: "Git2PkgConfig", description: "Discover libgit2 through pkg-config."),
    .trait(name: "Git2Manual", description: "Use externally supplied libgit2 build flags."),
    .default(enabledTraits: ["Git2PkgConfig"]),
  ],
  dependencies: [
    .package(url: "https://github.com/apple/swift-argument-parser", from: "1.8.2"),
    .package(url: "https://github.com/apple/swift-system", .upToNextMinor(from: "1.9.0")),
    .package(url: "https://github.com/apple/swift-crypto", from: "3.15.1"),
    .package(url: "https://github.com/jpsim/Yams.git", from: "6.2.2"),
    .package(
      url: "https://github.com/davbeck/swift-glob.git",
      revision: "db32ccb46de66f83afad415ccb1609d08dfa5266"),
  ],
  targets: [
    .systemLibrary(
      name: "CGit2PkgConfig", pkgConfig: libgit2PkgConfig(), providers: git2Providers),
    .systemLibrary(name: "CGit2Manual"),
    .target(
      name: "Git2",
      dependencies: [
        .target(name: "CGit2PkgConfig", condition: .when(traits: ["Git2PkgConfig"])),
        .target(name: "CGit2Manual", condition: .when(traits: ["Git2Manual"])),
      ]),
    .executableTarget(
      name: "PinewindCLI",
      dependencies: ["PinewindCommands"]),
    .target(
      name: "PinewindCommands",
      dependencies: [
        "PinewindCore",
        .product(name: "ArgumentParser", package: "swift-argument-parser"),
        .product(name: "SystemPackage", package: "swift-system"),
      ]),
    .target(name: "CPinewindPlatform"),
    .target(
      name: "PinewindCore",
      dependencies: [
        .target(name: "CPinewindPlatform", condition: .when(platforms: [.macOS, .iOS, .linux])),
        .product(name: "SystemPackage", package: "swift-system"),
        .product(name: "Crypto", package: "swift-crypto"),
        .product(name: "Yams", package: "Yams"),
        .product(name: "Glob", package: "swift-glob"),
        .target(name: "Git2"),
      ]),
    .testTarget(
      name: "PinewindCLITests",
      dependencies: [
        .target(name: "PinewindCLI", condition: .when(platforms: [.macOS, .linux, .windows])),
        "PinewindCommands", "PinewindCore",
        .product(name: "SystemPackage", package: "swift-system"),
      ],
      resources: [.copy("Fixtures")]),
    .testTarget(
      name: "PinewindAPITests",
      dependencies: ["PinewindCore", .product(name: "SystemPackage", package: "swift-system")],
      resources: [.copy("Fixtures")]),
    .testTarget(
      name: "PinewindCoreTests",
      dependencies: [
        "PinewindCore",
        .target(name: "Git2"),
      ],
      resources: [.copy("Fixtures")]),
  ]
)
