#!/bin/bash
set -euo pipefail

if [ "$#" -lt 3 ] || [ "$#" -gt 4 ]; then
  echo "usage: $0 <ak3_repo_url> <image_path> <out_dir> [vendor_dlkm_img]" >&2
  exit 1
fi

AK3_REPO="$1"
IMAGE_PATH="$2"
OUT_DIR="$3"
VENDOR_DLKM_IMG="${4:-}"

if [ ! -s "$IMAGE_PATH" ]; then
  echo "error: kernel Image missing or empty: $IMAGE_PATH" >&2
  exit 1
fi

git clone --depth 1 "$AK3_REPO" "$OUT_DIR"
test -f "$OUT_DIR/anykernel.sh"
cp "$IMAGE_PATH" "$OUT_DIR/Image"

if [ -n "$VENDOR_DLKM_IMG" ]; then
  if [ ! -s "$VENDOR_DLKM_IMG" ]; then
    echo "error: vendor_dlkm.img missing or empty: $VENDOR_DLKM_IMG" >&2
    exit 1
  fi
  cp "$VENDOR_DLKM_IMG" "$OUT_DIR/vendor_dlkm.img"

  if ! grep -q 'flash_generic vendor_dlkm' "$OUT_DIR/anykernel.sh"; then
    python3 - "$OUT_DIR/anykernel.sh" <<'PY'
import re, sys

path = sys.argv[1]
with open(path, "r") as f:
    text = f.read()

pattern = re.compile(r'^([ \t]*)flash_boot[ \t]*$', re.MULTILINE)
new_text, count = pattern.subn(r'\1flash_boot\n\1flash_generic vendor_dlkm', text)
if count < 1:
    raise SystemExit(f"error: could not find standalone flash_boot line in {path}")
with open(path, "w") as f:
    f.write(new_text)
PY
  fi

  grep -q 'flash_generic vendor_dlkm' "$OUT_DIR/anykernel.sh"
  sh -n "$OUT_DIR/anykernel.sh"
  echo "[OK] packaged Image + vendor_dlkm.img into AnyKernel3"
else
  echo "[OK] packaged Image into AnyKernel3"
fi

rm -rf "$OUT_DIR/.git" "$OUT_DIR/.github"
