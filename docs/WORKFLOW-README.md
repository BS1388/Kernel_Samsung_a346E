# Build A346E Kernel workflow

`.github/workflows/build.yml` builds the Samsung Galaxy A34 5G (SM-A346E) kernel and packages it as a flashable AnyKernel3 zip.

## Run it

Open **Actions**, pick **Build A346E Kernel**, press **Run workflow**.

| input | values | default |
|---|---|---|
| `build_all` | build all 12 combinations; the next three inputs are ignored | off |
| `ksu_variant` | `KSUN`, `KSU`, `NO-ROOT` | `KSUN` |
| `permissive` | on = permissive, off = enforcing | off |
| `custom_patches` | apply every `patch/*.patch` | off |
| `release_tag` | Release tag and title, used exactly as typed (empty = Artifacts only) | `''` |

A push to `A346E` builds `KSUN`, enforcing, without custom patches and without a Release. Changes limited to the root `README.md` or `docs/` do not start a build.

## Jobs

| job | what it does |
|---|---|
| `setup` | makes the build matrix and, if `release_tag` is set, creates or updates the Release |
| `build` | one job per combination; a failure does not stop the others |

Each `build` job:

1. Runs `ci/prepare.sh` (compatibility fixes, optional patches, KernelSU, kernel options including IPSet).
2. Frees disk space and restores the caches.
3. Downloads Clang `r510928`, the toolchains and the Bazel repositories.
4. Builds with Kleaf.
5. Checks AutoFDO and ThinLTO with `ci/verify-fdo.sh`.
6. Packages the `Image` with [AnyKernel3 a34x](https://github.com/BS1388/AnyKernel3-a34x).
7. Uploads the package to Artifacts and, if set, to the Release.

## Output names

```
AnyKernel3-A346E-<root>(<version>)-<selinux>[-custom].zip
```

- `<root>`: `KSUN`, `KSU` or `NO-ROOT` (`NO-ROOT` has no version).
- `<version>`: latest KernelSU or KernelSU-Next tag at build time.
- `<selinux>`: `enforcing` or `permissive`.
- `-custom`: present only when custom patches are applied.

## Release

The description is `Kernel Samsung Galaxy A34 5G | AnyKernel3`. Running again with the same tag replaces files that have the same name. An existing tag stays on its original commit. GitHub may change the parentheses in asset names. If every build fails, the Release stays without files.

## Concurrency

A new push cancels the previous push build on the same branch. Manual runs are not cancelled by pushes.

## When a build fails

Open the failed job and read the first error in the red step.

| step | usual cause |
|---|---|
| Prepare source | a patch no longer applies, or KernelSU setup failed |
| Install Clang / toolchains / repositories | download error; re-run the failed jobs |
| Build | compile or configuration error |
| Package | AnyKernel3 repository unavailable or `Image` missing |

## Warning

`custom_patches` currently applies `patch/0001-Thermal.patch`. It removes thermal throttling, makes most temperature sensors read 0 and disables battery over-current and low-battery protections. The phone can overheat, shut down or damage its battery.
