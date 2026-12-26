# Kernel Source Samsung a346E
Kernel Source for Samsung Galaxy A34 5G | a346E

AnyKernel3 : [AnyKernel3 a34x](https://github.com/BS1388/AnyKernel3-a34x)

Announcements (Telegram): [a346E Kernel](https://t.me/Kernel_a34x)

## Layout

- `src/kernel-6.6/`: Linux 6.6 kernel tree
- `src/kernel/`: device modules, Kleaf rules, configs and `Google-FDO/`
- `src/vendor/`: MediaTek vendor modules
- `src/build_kernel.sh`: Bazel entry script
- `patch/`: `kernel-6.6/` (always applied), `permissive/`, and optional `*.patch`
- `ci/`: source preparation and AutoFDO checks
- `build.py`, `buildlib/`, `shims/`: host Clang build, see [docs/building.md](docs/building.md)

## Build

GitHub Actions: **Kernel image** produces the AnyKernel3 package, **Build** publishes a release.

Locally with host Clang:

```bash
bash ci/prepare.sh
./build.py config
./build.py kernel --jobs 4
```
