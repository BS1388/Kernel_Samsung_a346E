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

Open the **Actions** tab, pick **Build A346E Kernel** (`.github/workflows/build.yml`), and press **Run workflow**.

| input | values | default |
|---|---|---|
| `build_all` | build all 12 combinations (root, SELinux, custom patches); the next three inputs are ignored | off |
| `ksu_variant` | `KSUN` (KernelSU-Next), `KSU` (KernelSU), `NO-ROOT` | `KSUN` |
| `permissive` | SELinux permissive | off |
| `custom_patches` | apply every `patch/*.patch` | off |
| `release_tag` | GitHub Release tag and title, used exactly as typed (empty = upload Artifacts only) | `''` |

A push to `A346E` automatically builds `KSUN`, SELinux enforcing, without custom patches. Changes to `README.md` and `docs/` do not start a build.

The only output is a flashable AnyKernel3 package, named like this:

```
AnyKernel3-A346E-KSUN(vx.x.x)-enforcing.zip
AnyKernel3-A346E-KSU(vx.x.x)-permissive-custom.zip
AnyKernel3-A346E-NO-ROOT-enforcing.zip
```

The version is the latest KernelSU or KernelSU-Next tag at build time. The same information is shown while flashing.

### Downloads

- **Artifacts** (on the workflow run page): each download is already a flashable zip, so do not zip it again.
- **Releases** (when `release_tag` is set): every built package is attached, and the description reads `Kernel Samsung Galaxy A34 5G | AnyKernel3`. Running again with the same tag updates the title and description and replaces files that have the same name. GitHub may change the parentheses in asset names.

With `build_all`, each combination runs as its own job, so one failure does not stop the others.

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
| `ci/` | source preparation, AnyKernel3 packaging and AutoFDO checks |
| `build.py`, `buildlib/`, `shims/` | host Clang build |
| `.github/workflows/build.yml` | unified GitHub Actions workflow |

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
