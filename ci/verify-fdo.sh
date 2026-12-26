#!/bin/bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
image="${1:-}"

if [ -n "$image" ]; then
  cfg="$(sh "$ROOT/src/kernel-6.6/scripts/extract-ikconfig" "$image")"
  grep -qx 'CONFIG_AUTOFDO_CLANG=y' <<<"$cfg" \
    || { echo "::error::CONFIG_AUTOFDO_CLANG is not enabled in $image"; exit 1; }
  grep -qx 'CONFIG_LTO_CLANG_THIN=y' <<<"$cfg" \
    || { echo "::error::CONFIG_LTO_CLANG_THIN is not enabled in $image (ThinLTO is required for full AutoFDO/FS-AFDO)"; exit 1; }
  echo "[OK] CONFIG_AUTOFDO_CLANG=y and CONFIG_LTO_CLANG_THIN=y in Image"
fi

envs="$(find "$ROOT/src/out/target/product/a34x/obj/KLEAF_OBJ" -type f \
  -name 'mgk_64_k66_kernel_aarch64.user_env.sh' 2>/dev/null || true)"
if [ -z "$envs" ]; then
  echo "::error::Kleaf env script not found - could not confirm the AutoFDO profile was passed"
  exit 1
fi
while IFS= read -r envfile; do
  grep -qE 'CLANG_AUTOFDO_PROFILE=.*Google-FDO/kernel\.afdo' "$envfile" \
    || { echo "::error::AutoFDO profile was not passed to the build: $envfile"; exit 1; }
done <<<"$envs"
echo "[OK] Profile was passed to the Kleaf build environment"
