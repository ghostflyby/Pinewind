# 贡献指南

所有源码、测试、文档、依赖和工作流变更都通过独立分支与 Pull Request 提交,不直接推送 main。PR 说明修改目的及相关验证结果。

## 本地依赖(libgit2)

Git 后端经统一的 `Git2` 模块使用 libgit2,公共 API 与 `import Git2` 用法不变。SwiftPM traits 选择两个互斥的接入模式:

| Git2PkgConfig | Git2Manual | 行为 |
| --- | --- | --- |
| 启用 | 未启用 | 通过 pkg-config 获取头文件与链接参数(默认) |
| 未启用 | 启用 | 不使用 pkg-config 参数,由构建者提供头文件与链接参数 |
| 启用 | 启用 | 编译错误:两个模式互斥 |
| 未启用 | 未启用 | 编译错误:必须选择一个模式 |

`Git2` Swift target 按 trait 导出 `CGit2PkgConfig` 或 `CGit2Manual`;两个 system-library target 共用同一份 libgit2 入口头文件和 Windows 兼容定义。trait 不改变 libgit2 的版本、供给方或 Pinewind 的公共 API。

### 默认 pkg-config 模式

不指定 traits 时启用 `Git2PkgConfig`,现有构建命令保持有效:

- `LIBGIT2_PKG_CONFIG`:要链接的 `libgit2.pc` 绝对路径(任意来源:下述 vcpkg 流程、Homebrew cellar、自建树)。
- 未设时回退系统 pkg-config 的裸名 `libgit2`(Homebrew、apt `libgit2-dev`)。

**一次一个目的地**:macOS 与 iOS 模拟器各链接不同平台的库,靠构建会话的变量值区分。manifest 每次构建都会带着新鲜环境重新求值(编译产物按内容缓存、求值执行不缓存),所以切换目的地 = 换一次变量再构建。**不要**把变量指向另一平台的库——SwiftPM 在此无法检测错配,错误会在链接或运行期才出现。

推荐的 vcpkg 准备方式(manifest 模式,`vcpkg.json` 钉 `builtin-baseline` 随仓库走;此版 vcpkg 工具已不生成 lock 文件,版本钉定即 baseline;manifest install 会把安装树修剪成「host + 本次目标 triplet」,故**每个 triplet 一棵专属树**(`--x-install-root`),即官方 CMake 集成同款机制):

```sh
# macOS 桌面
vcpkg install --triplet arm64-osx-15 --overlay-triplets vcpkg-triplets --x-install-root vcpkg-trees/arm64-osx-15
export LIBGIT2_PKG_CONFIG=$PWD/vcpkg-trees/arm64-osx-15/arm64-osx-15/lib/pkgconfig/libgit2.pc

# iOS 模拟器
vcpkg install --triplet arm64-ios-simulator-16 --overlay-triplets vcpkg-triplets --x-install-root vcpkg-trees/arm64-ios-simulator-16
export LIBGIT2_PKG_CONFIG=$PWD/vcpkg-trees/arm64-ios-simulator-16/arm64-ios-simulator-16/lib/pkgconfig/libgit2.pc
```

设变量的同时建议 `export PKG_CONFIG_PATH=$(dirname "$LIBGIT2_PKG_CONFIG")`:vcpkg 产出的 pc 带 `Requires:`(libpcre/openssl 等),把搜索路径指进树内可让传递依赖就地解析,不依赖具体 pkg-config 实现是否把显式 pc 所在目录纳入搜索(CI 已这样做)。

`vcpkg-triplets/` 提供部署目标钉在包平台下限(macOS 15 / iOS 16)的专属 triplet(名字后缀即下限):stock triplet 不设 `CMAKE_OSX_DEPLOYMENT_TARGET`,会按宿主 SDK 基线产出、与包链接时告警;专属名字同时拥有独立 ABI 命名空间,不与同根下既往安装状态冲突。升级依赖 = 更新 `vcpkg.json` 的 baseline(本地 vcpkg 先 `git pull` 拿新 commit)后重新 install。引用 `PinewindCore` 的消费方同理:export 变量即完全接管供给(动/静态由所选 pc 的 `Libs` 指向决定),不设则走系统回退。

### Manual 模式

显式指定 traits 会替换默认 traits,因此使用 `--traits Git2Manual` 即可切换。此模式的 system-library target 没有 `pkgConfig` 或 providers,自身不配置 `LIBGIT2_PKG_CONFIG`;构建环境必须提供与目的地匹配的 libgit2 头文件、库以及静态链接时需要的传递依赖参数:

```sh
swift build --build-system native --traits Git2Manual \
  -Xcc -I/path/to/libgit2/include \
  -Xlinker -L/path/to/libgit2/lib
```

module map 仍声明 `link "git2"`,不必重复传 `-lgit2`;库搜索路径不会自动提供运行时动态库路径。静态库需额外提供它的完整传递链接参数,不能仅依靠上述两个路径。使用 Xcode 等宿主时,由宿主配置相应头文件、链接及运行时搜索路径。

作为依赖使用时在消费方 manifest 中选择模式:

```swift
.package(
  url: "https://github.com/ghostflyby/Pinewind.git", branch: "main",
  traits: ["Git2Manual"])
```

省略 `traits` 使用默认模式;`traits: []` 关闭全部默认 traits 并触发缺少模式的错误。整个依赖图会合并同一个包的 traits,所有消费方必须统一模式;同时选择两个模式(包括 `--enable-all-traits`)会报错。

SwiftPM 原生后端(`--build-system native`,Swift 6.2 的默认值)会跳过未启用 system-library 的 pkg-config 解析。本机 Apple Swift 6.4.2 的默认 Swift Build 后端则在生成 PIF 时仍解析未启用的 `CGit2PkgConfig`,无效 `.pc` 会产生警告;Manual 编译/链接命令不继承其参数。需要完全避免 `.pc` 读取时显式使用 `--build-system native`。不能仅凭条件依赖承诺所有 SwiftPM/Xcode 后端都不探测未启用的系统库。

### Trait 组合验证

安装 libgit2 后运行(此脚本需要 Python 3):

```sh
python3 Scripts/check-git2-traits.py \
  --include-dir /path/to/libgit2/include --library-dir /path/to/libgit2/lib
```

脚本默认使用原生构建后端,构建默认、显式 PkgConfig、Manual 模式,并检查无模式和双模式(含 `--enable-all-traits`)的预期编译错误。它使用独立构建目录、故意无效的 `.pc` 文件和详细编译日志,确认未启用的 system-library module map 不进入编译命令,Manual/无模式不解析该 `.pc`,同时验证启用 PkgConfig 后探针确实产生诊断。加 `--build-system swiftbuild` 可验证新后端的上述提前解析行为。日志按后端保留在 `.build/git2-trait-checks/`。`SWIFT` 环境变量可选择工具链。CI 在 Swift 6.2 Linux 上运行原生后端检查,并分别在两种有效模式运行完整测试;macOS 在支持 Swift Build 时还运行该后端的组合检查,其余平台继续覆盖默认模式。

## 可执行文件产物

macOS 与 Linux 的 `pinewind` 二进制把全部非系统依赖(含 libgit2 及其传递依赖)静态链接;Windows 产物是除系统 DLL 外自包含的动态打包(见下)。

**macOS**:Swift 运行时随系统提供,Apple 工具链已不支持静态链接 Swift 库,因此运行时是系统动态库。`vcpkg-triplets/arm64-osx-15` 本身就是静态 triplet;把 `LIBGIT2_PKG_CONFIG` 指向它的 pc 再按 release 构建即可:

```sh
vcpkg install --triplet arm64-osx-15 --overlay-triplets vcpkg-triplets --x-install-root vcpkg-trees/arm64-osx-15
export LIBGIT2_PKG_CONFIG=$PWD/vcpkg-trees/arm64-osx-15/arm64-osx-15/lib/pkgconfig/libgit2.pc
export PKG_CONFIG_PATH=$(dirname "$LIBGIT2_PKG_CONFIG")
swift build -c release --product pinewind
otool -L .build/release/pinewind   # 动态依赖只应出现 /usr/lib 与 /System/Library
```

**Linux**:用 Swift Static Linux SDK 产出全静态 musl 可执行文件。stock `x64-linux` triplet 本来就是静态库,把 `CC`/`CXX` 换成 `musl-gcc` 重编 libgit2 及其依赖,再以 `--swift-sdk` 构建。Linux 上 `vcpkg.json` 为 libgit2 选 mbedTLS 而不是 OpenSSL:Static SDK 的 FoundationNetworking 自带 BoringSSL,两套 OpenSSL 系静态库符号重名会互相顶替:

```sh
CC=musl-gcc CXX=musl-gcc vcpkg install --triplet x64-linux --x-install-root vcpkg-trees/musl
export LIBGIT2_PKG_CONFIG=$PWD/vcpkg-trees/musl/x64-linux/lib/pkgconfig/libgit2.pc
export PKG_CONFIG_PATH=$(dirname "$LIBGIT2_PKG_CONFIG")
swift sdk install https://download.swift.org/swift-6.2-release/static-sdk/swift-6.2-RELEASE/swift-6.2-RELEASE_static-linux-0.0.1.artifactbundle.tar.gz --checksum d2225840e592389ca517bbf71652f7003dbf45ac35d1e57d98b9250368769378
swift build -c release --product pinewind --swift-sdk x86_64-swift-linux-musl
readelf -d .build/x86_64-swift-linux-musl/release/pinewind   # 不应有 NEEDED
```

**Windows**:Swift 工具链不支持全静态可执行文件(`-static-executable` 未实现,静态链接模型仍需要支持 DLL),因此产物用 stock `x64-windows` triplet 动态链接 libgit2 及其依赖,并把可执行文件传递导入的所有非系统 DLL 一起打包。

CI 的 `macos-static-binary`、`linux-static-binary`、`windows-binary` 任务分别构建上述产物并上传压缩包。发布 tag 时,Release workflow 要求该 tag 指向的 commit 在 `main` 上有成功的 CI run,下载这三个已验证产物,先创建或复用 draft(复用时按 tag 当前目标重新生成发布说明)、上传全部资产并校验,最后才发布;已发布的 release 不再修改,以兼容 immutable release。`v*.*.*` tag 应在对应 commit 的 `main` CI 通过后再推送。

## 本地检查

```sh
xcrun swift-format lint --strict --recursive Sources Tests
swift test --no-parallel
git diff --check
```

公开 API 消费测试位于 PinewindAPITests,不使用 @testable。CLI 仅通过普通 import 消费 PinewindCore,不使用 package、SPI 或 @testable 访问库。PinewindCLITests 通过子进程验证命令与持久化行为,可用 @testable PinewindCLI 检查平台路径。各测试 target 通过 Bundle.module 读取 Fixtures;完整 YAML、recipe、conf 和多文件场景放入资源,短非法输入、动态 Git 提交与大文件在测试中生成。测试助手只负责夹具装配和 I/O 桥接,解析与校验直接调用库实现。

默认测试不联网。需要验证真实 GitHub HTTPS 取包时,显式启用联网用例:

```sh
PINEWIND_NETWORK_TESTS=1 swift test --filter GitKitRepositoryProviderTests
```

Corelibs Foundation 不支持为自定义 URLProtocol 创建下载文件,因此无上限下载任务的目标文件错误测试仅在 Apple Foundation 上运行;有上限的流式下载、HTTP 状态、传输错误、取消和注入下载后端的资源测试在各平台运行。

纯文档修改检查内容、链接和差异;修改示例时核对其可用性。行为变更运行相关测试,必要时补充回归用例。修改配置或组合语义前,核对 [设计契约](Docs/Package-Management-Design.md)。
