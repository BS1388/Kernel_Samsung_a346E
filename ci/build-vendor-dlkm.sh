#!/bin/bash
set -euo pipefail

if [ "$#" -ne 3 ]; then
  echo "usage: $0 <kernel_dir> <customer_modules_dir> <out_img>" >&2
  exit 1
fi

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
META="$ROOT/ci/vendor_dlkm"
KERNEL_DIR="$1"
CUST_MOD_DIR="$2"
OUT_IMG="$3"

if [ ! -f "$KERNEL_DIR/System.map" ]; then
  echo "error: System.map not found in $KERNEL_DIR" >&2
  exit 1
fi
if [ ! -d "$CUST_MOD_DIR" ]; then
  echo "error: customer modules dir not found: $CUST_MOD_DIR" >&2
  exit 1
fi

KBT="$ROOT/src/kernel/prebuilts/kernel-build-tools/linux-x86"
export LD_LIBRARY_PATH="$KBT/lib64${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"

if [ -x "$KBT/bin/mkfs.erofs" ]; then
  MKFS_EROFS="$KBT/bin/mkfs.erofs"
else
  MKFS_EROFS="$(command -v mkfs.erofs || true)"
fi

if [ -x "$KBT/bin/depmod" ]; then
  DEPMOD="$KBT/bin/depmod"
else
  DEPMOD="$(command -v depmod || true)"
  if [ -z "$DEPMOD" ] && [ -x /usr/sbin/depmod ]; then
    DEPMOD=/usr/sbin/depmod
  fi
fi

CLANG_STRIP="$ROOT/src/kernel/prebuilts/clang/host/linux-x86/clang-r510928/bin/llvm-strip"
if [ -x "$CLANG_STRIP" ]; then
  LLVM_STRIP="$CLANG_STRIP"
else
  LLVM_STRIP="$(command -v llvm-strip || command -v strip || true)"
fi

for tool_name in MKFS_EROFS DEPMOD LLVM_STRIP; do
  if [ -z "${!tool_name}" ] || [ ! -x "${!tool_name}" ]; then
    echo "error: required tool missing ($tool_name)" >&2
    exit 1
  fi
done

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

krel=""
while IFS= read -r -d '' ko; do
  vm="$(strings "$ko" 2>/dev/null | sed -n 's/^vermagic=\([^ ]*\).*/\1/p' | head -n1 || true)"
  if [ -n "$vm" ]; then
    krel="$vm"
    break
  fi
done < <(find "$CUST_MOD_DIR" -maxdepth 1 \( -type f -o -type l \) -name '*.ko' -print0)

if [ -z "$krel" ] && [ -f "$KERNEL_DIR/Image" ]; then
  krel="$(strings "$KERNEL_DIR/Image" 2>/dev/null | grep -m1 -E '^Linux version [0-9]+\.[0-9]+' | awk '{print $3}' || true)"
fi

if [ -z "$krel" ]; then
  echo "error: could not determine kernel release string" >&2
  exit 1
fi
echo "kernel release: $krel"

depmod_root="$work/depmod_root"
depmod_moddir="$depmod_root/lib/modules/$krel"
mkdir -p "$depmod_moddir"

# Copy matching in-tree GKI modules first so Samsung/vendor modules override them
# (notably zram.ko and zsmalloc.ko built by kernel_device_modules-6.6).
while IFS= read -r -d '' ko; do
  base="$(basename "$ko")"
  if grep -qxF "$base" "$META/gki_modules.txt"; then
    cp -L "$ko" "$depmod_moddir/$base"
  fi
done < <(find "$KERNEL_DIR" \( -type f -o -type l \) -name '*.ko' -print0)

while IFS= read -r -d '' ko; do
  base="$(basename "$ko")"
  cp -L "$ko" "$depmod_moddir/$base"
done < <(find "$CUST_MOD_DIR" -maxdepth 1 \( -type f -o -type l \) -name '*.ko' -print0)

ko_count="$(find "$depmod_moddir" -maxdepth 1 -type f -name '*.ko' | wc -l | tr -d ' ')"
if [ "$ko_count" -lt 150 ]; then
  echo "error: only $ko_count .ko files staged (expected >= 150)" >&2
  exit 1
fi

chmod 0644 "$depmod_moddir"/*.ko
find "$depmod_moddir" -maxdepth 1 -type f -name '*.ko' -print0 \
  | xargs -0 -P"$(nproc)" "$LLVM_STRIP" --strip-debug

# bt_drv_6877.ko imports symbols from /system_dlkm/lib/modules/bluetooth.ko,
# so depmod warnings about unknown symbols are expected here.
"$DEPMOD" -a -b "$depmod_root" -F "$KERNEL_DIR/System.map" "$krel"
if [ ! -s "$depmod_moddir/modules.dep" ]; then
  echo "error: depmod did not produce a non-empty modules.dep" >&2
  exit 1
fi

staging="$work/staging"
mkdir -p "$staging/etc" "$staging/lib/modules"
mv "$depmod_moddir"/*.ko "$staging/lib/modules/"

sed -E 's#([^:[:space:]]+\.ko)#/vendor_dlkm/lib/modules/\1#g' \
  "$depmod_moddir/modules.dep" > "$staging/lib/modules/modules.dep"

for meta_file in modules.alias modules.softdep; do
  if [ -f "$depmod_moddir/$meta_file" ]; then
    cp "$depmod_moddir/$meta_file" "$staging/lib/modules/$meta_file"
  else
    : > "$staging/lib/modules/$meta_file"
  fi
done

loaded=0
missing=0
: > "$staging/lib/modules/modules.load"
while IFS= read -r mod || [ -n "$mod" ]; do
  mod="${mod%$'\r'}"
  [ -z "$mod" ] && continue
  if [ -f "$staging/lib/modules/${mod}.ko" ]; then
    echo "$mod" >> "$staging/lib/modules/modules.load"
    loaded=$((loaded + 1))
  else
    echo "[WARN] modules.load entry not built: ${mod}.ko" >&2
    missing=$((missing + 1))
  fi
done < "$META/modules.load"

if [ "$missing" -gt 10 ] || [ "$loaded" -lt 150 ]; then
  echo "error: modules.load validation failed (loaded=$loaded, missing=$missing)" >&2
  exit 1
fi

cp "$META/build.prop" "$staging/etc/build.prop"
: > "$staging/etc/fs_config_dirs"
: > "$staging/etc/fs_config_files"
printf '' | gzip -n > "$staging/etc/NOTICE.xml.gz"

find "$staging" -type d -exec chmod 0755 {} +
find "$staging" -type f -exec chmod 0644 {} +

fs_config="$work/fs_config"
{
  echo "/ 0 0 0755"
  echo "vendor_dlkm 0 0 0755"
  find "$staging" -mindepth 1 -type d -printf 'vendor_dlkm/%P 0 0 0755\n'
  find "$staging" -mindepth 1 -type f -printf 'vendor_dlkm/%P 0 0 0644\n'
} | LC_ALL=C sort > "$fs_config"

mkdir -p "$(dirname "$OUT_IMG")"
rm -f "$OUT_IMG"
"$MKFS_EROFS" -zlz4hc -T 1230768000 \
  --mount-point=/vendor_dlkm \
  --file-contexts="$META/file_contexts" \
  --fs-config-file="$fs_config" \
  "$OUT_IMG" "$staging"

python3 - "$OUT_IMG" <<'PY'
import os, struct, sys

path = sys.argv[1]
size = os.path.getsize(path)
assert 4 * 1024 * 1024 < size < 128 * 1024 * 1024, f"unexpected image size: {size}"
assert size % 4096 == 0, f"image size not 4K-aligned: {size}"
with open(path, "rb") as f:
    f.seek(1024)
    magic = struct.unpack("<I", f.read(4))[0]
assert magic == 0xe0f5e1e2, f"invalid EROFS magic: 0x{magic:08x}"
print(f"[OK] verified EROFS image: {path} ({size / (1024 * 1024):.2f} MiB, magic=0x{magic:08x})")
PY

size_bytes="$(stat -c%s "$OUT_IMG")"
size_mb="$(python3 -c "print(f'{$size_bytes / (1024 * 1024):.2f}')")"
echo "vendor_dlkm summary: ko_count=$ko_count modules_load=$loaded missing=$missing size=${size_mb}MiB"
