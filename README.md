# Kernel Source Samsung a346E

Custom kernel source for the **Samsung Galaxy A34 5G** (SM-A346E, MediaTek MT6877), based on **Linux 6.6.165**.

- AnyKernel3: [AnyKernel3 a34x](https://github.com/BS1388/AnyKernel3-a34x)
- Announcements (Telegram): [a346E Kernel](https://t.me/Kernel_a34x)

## Features

- Kleaf (Bazel) builds with AOSP Clang `r510928`
- AutoFDO using `src/kernel/Google-FDO/kernel.afdo`
- Optional root: `NO-ROOT`, [KernelSU](https://github.com/tiann/KernelSU) or [KernelSU-Next](https://github.com/KernelSU-Next/KernelSU-Next)
- Optional SELinux permissive mode
- IPSet support
- Module signature verification disabled

## Build with GitHub Actions

Open the **Actions** tab, pick a workflow and press **Run workflow**.

| workflow | result |
|---|---|
| Kernel image | flashable AnyKernel3 package and dist files |
| Build | GitHub release with `dist.tar.gz` and kernel headers |
| Kernel modules | in-tree `.ko` modules |
| Device modules | MediaTek device modules |
| Vendor modules | vendor modules |
| Out-of-tree modules | kernel and UAPI headers for external modules |

**Kernel image** and **Build** accept these inputs:

| input | values | default |
|---|---|---|
| `ksu_variant` | `NO-ROOT`, `KSU` (KernelSU), `KSUN` (KernelSU-Next) | `NO-ROOT` |
| `permissive` | SELinux permissive | off |
| `custom_patches` | apply every `patch/*.patch` | off |

**Build** also asks for a release `tag`. **Kernel modules**, **Device modules** and **Vendor modules** publish a release only if you fill in `release_tag`.

A push to `A346E` or `restructure` runs **Kernel image** with `KSUN`.

> [!WARNING]
> `custom_patches` currently applies `patch/0001-Thermal.patch`. It removes thermal throttling, makes most temperature sensors read 0 and disables the battery over-current and low-battery protections. The phone can overheat, shut down suddenly or damage its battery. Leave it off unless you accept that risk.

## Build locally with host Clang

`build.py` builds with the Clang on your system (version 17 or newer is needed for AutoFDO). See [docs/building.md](docs/building.md) for the required tools. This path has not been fully tested on this tree.

```bash
bash ci/prepare.sh
./build.py config
./build.py kernel --jobs 4
./build.py modules --jobs 4
```

Outputs go to `out/a34x/`, `dist/` and `logs/`.

`ci/prepare.sh` takes the same options as environment variables:

```bash
KSU_VAR=KSUN PERMISSIVE=true bash ci/prepare.sh
```

It edits files under `src/`, so run it on a clean tree. To undo its changes (this also discards your own uncommitted edits in `src/`):

```bash
git checkout -- src && git clean -ffd src
```

## Layout

| path | content |
|---|---|
| `src/kernel-6.6/` | Linux 6.6 kernel tree |
| `src/kernel/` | device modules, Kleaf rules, configs, `Google-FDO/` |
| `src/vendor/` | MediaTek vendor modules |
| `src/build_kernel.sh` | Bazel entry script (needs the prebuilts that CI downloads) |
| `patch/kernel-6.6/` | compatibility fixes, always applied |
| `patch/permissive/` | SELinux permissive patch |
| `patch/*.patch` | optional patches |
| `ci/` | source preparation and AutoFDO checks |
| `build.py`, `buildlib/`, `shims/` | host Clang build |
| `.github/` | workflows and the Kleaf setup action |

## Flashing

The bootloader must be unlocked, which wipes the phone and trips Knox. Back up your data and your stock `boot` image first. Flash at your own risk.

## Credits

The repository layout and build system are adapted from [Y-0x/A346EDYG1](https://github.com/Y-0x/A346EDYG1) (GPL-3.0):

- the `src/` directory layout
- the Kleaf setup action and GitHub Actions workflows
- `build.py`, `buildlib/`, `shims/` and `docs/building.md`

Modified in December 2026 for this tree: KernelSU, SELinux permissive and extra patch options, AutoFDO, and module signing disabled.

The SELinux permissive patch is from Fede2782.

## License

See [LICENSE](LICENSE).
