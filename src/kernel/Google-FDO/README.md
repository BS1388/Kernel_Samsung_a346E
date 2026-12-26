# Google-FDO

This directory holds the Google AutoFDO profile `kernel.afdo` (~3.4M, synced from `src/kernel-6.6/android/gki/aarch64/afdo/kernel.afdo`) outside of `kernel-6.6` to survive kernel updates.

- Original location: `kernel-6.6/android/gki/aarch64/afdo/kernel.afdo`
- New location: `Google-FDO/kernel.afdo`
- Bazel label: `//Google-FDO:kernel.afdo`
- Referenced in: `kernel/build/kernel/kleaf/impl/kernel_build.bzl` line `clang_autofdo_profile = "//Google-FDO:kernel.afdo"`

When updating `kernel-6.6` from Samsung or AOSP, sync `kernel-6.6/android/gki/aarch64/afdo/kernel.afdo` into `Google-FDO/kernel.afdo` so the profile matches the current kernel release.

SHA256 (current 6.6.165):
```
2aa4fc6ef2ff1b886e646ed29fb53a524b77b9ed74ff862bed880a1832ff7d3f  kernel.afdo
```
