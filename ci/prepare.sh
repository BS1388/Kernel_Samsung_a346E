#!/bin/bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC="$ROOT/src"
KDIR="$SRC/kernel-6.6"
KSU_VAR="${KSU_VAR:-NO-ROOT}"
PERMISSIVE="${PERMISSIVE:-false}"
CUSTOM_PATCH="${CUSTOM_PATCH:-false}"

bash "$ROOT/patch/kernel-6.6/apply.sh" "$KDIR"

gki="$KDIR/arch/arm64/configs/gki_defconfig"
for opt in MODULE_SIG MODULE_SIG_FORCE MODULE_SIG_ALL MODULE_SIG_SHA512 MODULE_SIG_PROTECT; do
  sed -i "s/^CONFIG_${opt}[[:space:]]*=.*/# CONFIG_${opt} is not set/" "$gki"
done
grep -q CONFIG_MODULE_SIG "$gki" || echo "# CONFIG_MODULE_SIG is not set" >> "$gki"

key="$SRC/kernel/kernel_device_modules-6.6/certs/mtk_signing_key.pem"
if [ -f "$key" ]; then
  mkdir -p "$KDIR/certs"
  cp "$key" "$KDIR/certs/"
fi

apply_patch_idempotent() {
  local base="$1" patchfile="$2" log
  log="$(mktemp)"
  if patch -p1 -d "$base" --forward --batch --no-backup-if-mismatch -r /tmp/kpatch.rej < "$patchfile" > "$log" 2>&1; then
    rm -f "$log"
    return 0
  fi
  if grep -qE "Reversed \(or previously applied\)|which already exists" "$log"; then
    echo "already applied: $(basename "$patchfile")"
    rm -f "$log"
    return 0
  fi
  cat "$log" >&2
  rm -f "$log"
  return 1
}

if [ "$PERMISSIVE" = true ]; then
  apply_patch_idempotent "$KDIR" "$ROOT/patch/permissive/selinux-make-permissive.patch"
  echo "SELinux permissive patch applied"
fi

if [ "$CUSTOM_PATCH" = true ]; then
  shopt -s nullglob
  for p in "$ROOT"/patch/*.patch; do
    first="$(grep -E '^\+\+\+ ' "$p" | grep -v '/dev/null' | head -n1 | sed -E 's/^\+\+\+ (b\/)?//; s/[[:space:]].*$//')"
    case "$first" in
      kernel/*|kernel-6.6/*|vendor/*) base="$SRC" ;;
      *) base="$KDIR" ;;
    esac
    echo "applying $(basename "$p")"
    apply_patch_idempotent "$base" "$p"
  done
  shopt -u nullglob
fi

if [ "$KSU_VAR" != NO-ROOT ]; then
  name=KernelSU-Next; branch=dev; shell=sh
  url=https://raw.githubusercontent.com/KernelSU-Next/KernelSU-Next/refs/heads/dev/kernel/setup.sh
  if [ "$KSU_VAR" = KSU ]; then
    name=KernelSU; branch=main; shell=bash
    url=https://raw.githubusercontent.com/tiann/KernelSU/main/kernel/setup.sh
  fi
  cd "$KDIR"
  rm -rf "$name" drivers/kernelsu
  curl -fsSL --retry 3 "$url" -o /tmp/ksu_setup.sh
  $shell /tmp/ksu_setup.sh "$branch"
  [ -d "$name" ] || { echo "error: $name missing after setup.sh" >&2; exit 1; }
  tag="$(git -C "$name" describe --tags --abbrev=0 2>/dev/null || echo "$branch")"
  code=$((30000 + $(git -C "$name" rev-list --count HEAD)))
  kbuild="$name/kernel/Kbuild"
  if grep -q KSU_VERSION_FALLBACK "$kbuild"; then
    sed -i -e "s|^KSU_VERSION_FALLBACK := .*|KSU_VERSION_FALLBACK := ${code}|" \
           -e "s|^KSU_VERSION_TAG_FALLBACK := .*|KSU_VERSION_TAG_FALLBACK := ${tag}|" "$kbuild"
  else
    sed -i "s|-DKSU_VERSION=16\$|-DKSU_VERSION=${code}|" "$kbuild"
  fi
  if [ -L drivers/kernelsu ]; then
    rm drivers/kernelsu
    cp -rL "$name/kernel" drivers/kernelsu
  fi
  echo "$name $tag ($code)"
  cd "$ROOT"
fi

sed -i '/^# >>> a346e-ci$/,/^# <<< a346e-ci$/d' "$gki"
{
  echo "# >>> a346e-ci"
  if [ "$KSU_VAR" != NO-ROOT ]; then
    printf 'CONFIG_%s\n' KSU=y KSU_DEBUG=n KPROBES=y KPROBE_EVENTS=y MODULES=y OVERLAY_FS=y
  fi
  printf 'CONFIG_IP_SET%s\n' =y _MAX=65534 _BITMAP_IP=y _BITMAP_IPMAC=y _BITMAP_PORT=y _HASH_IP=y \
    _HASH_IPMARK=y _HASH_IPPORT=y _HASH_IPPORTIP=y _HASH_IPPORTNET=y _HASH_IPMAC=y _HASH_MAC=y \
    _HASH_NETPORTNET=y _HASH_NET=y _HASH_NETNET=y _HASH_NETPORT=y _HASH_NETIFACE=y _LIST_SET=y
  echo 'CONFIG_NETFILTER_XT_SET=y'
  echo "# <<< a346e-ci"
} >> "$gki"

profile="$SRC/kernel/Google-FDO/kernel.afdo"
[ "$(stat -c%s "$profile" 2>/dev/null || echo 0)" -gt 1000000 ] \
  || { echo "error: AutoFDO profile missing or invalid: $profile" >&2; exit 1; }

echo "source prepared"
