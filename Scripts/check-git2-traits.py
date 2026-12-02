#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 ghostflyby
# SPDX-License-Identifier: MPL-2.0
"""Exercise the real manifest's Git2 trait combinations and inactive libraries."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--include-dir", required=True)
    parser.add_argument("--library-dir", required=True)
    parser.add_argument("--build-system", choices=["native", "swiftbuild"], default="native")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    output = root / ".build" / "git2-trait-checks" / args.build_system
    output.mkdir(parents=True, exist_ok=True)
    marker = "pinewind-pkg-config-probe-do-not-install"
    # An enabled target must diagnose this missing Requires entry. If the same
    # entry is silent in Manual/none, the disabled pkg-config target was skipped.
    probe = output / "probe.pc"
    probe.write_text(
        "Name: Pinewind probe\nDescription: inactive library probe\n"
        f"Version: 1\nRequires: {marker}\n"
    )
    pkg_map = "CGit2PkgConfig/module.modulemap"
    manual_map = "CGit2Manual/module.modulemap"

    def check(name, traits, maps, diagnostic=None, poison=False):
        env = os.environ.copy()
        if poison:
            env["LIBGIT2_PKG_CONFIG"] = str(probe)
        # Unique scratch trees force compiler commands into every verbose log,
        # even when this script is run repeatedly. Dependency caches are shared.
        with tempfile.TemporaryDirectory(prefix=name + "-", dir=output) as scratch:
            command = [
                env.get("SWIFT", "swift"), "build", "--build-system", args.build_system, "--target", "Git2",
                "--scratch-path", scratch, "-v", *traits,
                # Older Swift Build versions omit direct -Xcc options from
                # Swift import jobs. Forward through the Swift driver as well.
                "-Xcc", "-I" + str(Path(args.include_dir).resolve()),
                "-Xswiftc", "-Xcc", "-Xswiftc", "-I" + str(Path(args.include_dir).resolve()),
                "-Xlinker", "-L" + str(Path(args.library_dir).resolve()),
            ]
            result = subprocess.run(
                command, cwd=root, env=env, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, text=True,
            )
        log = result.stdout
        (output / (name + ".log")).write_text(log)
        # Accept native SwiftPM and Swift Build's escaped Windows paths.
        normalized = log.replace("\\", "/")
        failures = []
        if diagnostic:
            if result.returncode == 0 or diagnostic not in log:
                failures.append("expected trait diagnostic was not emitted")
        elif result.returncode != 0:
            failures.append("valid configuration failed to build")
        for module_map in (pkg_map, manual_map):
            if (module_map in normalized) != (module_map in maps):
                failures.append("unexpected module-map selection: " + module_map)
        # Swift Build constructs PIF settings for even inactive system libraries.
        # Native SwiftPM only consults pkg-config for enabled dependencies.
        if poison:
            # Swift 6.2's provider diagnostic names the requested .pc; newer
            # versions expose the missing Requires entry instead.
            probe_seen = marker in log or any(
                "warning:" in line and str(probe) in line
                for line in log.splitlines()
            )
            if pkg_map in maps and not probe_seen:
                failures.append("enabled pkg-config probe was not resolved")
            elif pkg_map not in maps and probe_seen:
                if args.build_system == "native":
                    failures.append("inactive pkg-config probe was resolved")
                else:
                    print(f"NOTE {name}: Swift Build probed the inactive .pc", flush=True)
        if failures:
            raise RuntimeError(f"{name}: {', '.join(failures)}; see {output / (name + '.log')}")
        print(f"PASS {name}", flush=True)

    check("default", [], [pkg_map])
    check("pkg-config", ["--traits", "Git2PkgConfig"], [pkg_map])
    check("manual", ["--traits", "Git2Manual"], [manual_map], poison=True)
    check("none", ["--disable-default-traits"], [],
          "No Git2 mode selected", poison=True)
    check("both", ["--traits", "Git2PkgConfig,Git2Manual"], [pkg_map, manual_map],
          "Git2PkgConfig and Git2Manual are mutually exclusive")
    check("all", ["--enable-all-traits"], [pkg_map, manual_map],
          "Git2PkgConfig and Git2Manual are mutually exclusive")
    check("pkg-config-probe", [], [pkg_map], poison=True)
    print(f"Git2 trait checks passed. Logs: {output}")


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as error:
        sys.exit(str(error))
