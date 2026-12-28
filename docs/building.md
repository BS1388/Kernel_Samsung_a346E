# Building

Run from the repository root. build.py needs Python 3.10 or later.

KernelSU, SELinux permissive, custom patches and the extra kernel options
(including IPSet) come from ci/prepare.sh. Run it before build.py:

    KSU_VAR=KSUN bash ci/prepare.sh

## Stages

    config      apply patch/kernel-6.6 fixes, then write .config from gki_defconfig,
                the MediaTek overlays and disable_module_sig.config
    kernel      build Image.gz
    modules     build the in-tree modules
    devmodules  build kernel_device_modules-6.6 as an M= tree
    extmodules  build the vendor module list from the generated build.config.mtk
    dist        copy boot images, System.map, symvers and modules into dist/
    all         run every stage in that order

Each command writes one log under logs/. Free space below 1.5 GB stops the
run and writes logs/<step>.df.log.

## Options

    --source-root DIR   source tree, default src/
    --device NAME       device name used in --out, default a34x
    --out DIR           build tree, must end in /<device>, default out/<device>
    --dist, --dist-dir DIR
                        dist directory, default dist/
    --jobs N            parallel make jobs, default $JOBS or 4
    --clang PATH        clang binary or bin directory put first in PATH
    --log-dir DIR       log directory, default logs/
    --devmodules-path P subpath of kernel_device_modules-6.6 to build, repeatable
    --allow-unresolved  pass KBUILD_MODPOST_WARN=1 to vendor module builds
    --dry-run           print each command and its env overrides without running it

--out must end in /<device>. Paths outside the build root and paths inside
src/ are rejected. kbuild stores absolute paths in .cmd and .d files, so use
a new --out after moving the source tree.

--dry-run runs src/kernel/kernel_device_modules-6.6/scripts/gen_build_config.py
into a temporary directory to read the vendor module list and writes nothing
into the tree.

## Exit codes

    0  all requested modules built
    3  documented partial modules remain
    1  failure or failed precondition

## Known entries

Known exceptions are data in buildlib/known.py with a reason and a date:
KNOWN_MISSING, KNOWN_INERT_CONFLICTS, KNOWN_CONFLICTS, EXPANDED_MODULES,
SUPPLEMENTARY_SYMBOLS, DEVICE_MODULES, ISP_VARIANT_SYMBOLS.

To add an entry, reproduce the failure, establish the cause with nm,
__versions or a run-time check, add the entry with reason and date in
buildlib/known.py, and rerun the stage.

KNOWN_MISSING applies only when the failing path is a dangling symlink whose
target lies outside the module's own source directory. Other failures stay
fatal. Unresolved vendor symbols are fatal unless --allow-unresolved is
passed; the per-module list is printed either way.

## Clang

The default is clang from PATH. WNO_ERROR_FLAGS in buildlib/toolchain.py
lists the -Wno-error flags, one reason per entry, for clang 23.1.5. Another
clang can raise new warnings; add flags to that list after reviewing each
warning.

To build with a clang binary or bin directory elsewhere:

    ./build.py config  --clang /path/to/clang
    ./build.py kernel  --jobs 4 --clang /path/to/clang
    ./build.py modules --jobs 4 --clang /path/to/clang

## CI

.github/workflows/build.yml is the only workflow. It runs a Kleaf build on
ubuntu-24.04 with the AOSP main-kernel-build-2024 prebuilts and Clang r510928,
and outputs a flashable AnyKernel3 zip only. See
[WORKFLOW-README.md](WORKFLOW-README.md) for inputs, output names and releases.
