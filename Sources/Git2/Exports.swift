// SPDX-FileCopyrightText: 2026 ghostflyby
// SPDX-License-Identifier: MPL-2.0

#if Git2PkgConfig && Git2Manual
  #error("Git2PkgConfig and Git2Manual are mutually exclusive; enable exactly one Git2 trait.")
#elseif Git2PkgConfig
  @_exported import CGit2PkgConfig
#elseif Git2Manual
  @_exported import CGit2Manual
#else
  #error("No Git2 mode selected; enable exactly one of Git2PkgConfig or Git2Manual.")
#endif
