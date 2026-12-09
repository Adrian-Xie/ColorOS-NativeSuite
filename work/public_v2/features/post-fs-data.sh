#!/system/bin/sh
MODDIR=${0%/*}
RESETPROP_BIN=
for RP in /data/adb/ksu/bin/resetprop /data/adb/magisk/resetprop /data/adb/ap/bin/resetprop; do
  if [ -x "$RP" ]; then
    RESETPROP_BIN=$RP
    break
  fi
done
if [ -z "$RESETPROP_BIN" ]; then
  RP_CMD=$(PATH=/system/bin:/system/xbin:/sbin:/bin command -v resetprop 2>/dev/null || true)
  [ -n "$RP_CMD" ] && [ -x "$RP_CMD" ] && RESETPROP_BIN=$RP_CMD
fi
set_gate() {
  VAL=$1
  if [ -n "$RESETPROP_BIN" ]; then
    "$RESETPROP_BIN" -n sys.coloros_native_suite "$VAL" >/dev/null 2>&1 || return 1
  else
    setprop sys.coloros_native_suite "$VAL" >/dev/null 2>&1 || return 1
  fi
  [ "$(getprop sys.coloros_native_suite 2>/dev/null)" = "$VAL" ]
}
if [ -f "$MODDIR/disable" ] || [ -f "$MODDIR/remove" ]; then
  set_gate 0 || true
  exit 0
fi
. "$MODDIR/common.sh"
fail() {
  set_gate 0 || true
  printf 'DISABLED: %s\n' "$1" > "$MODDIR/status.txt"
  : > "$MODDIR/disable"
  exit 1
}
set_gate 0 || fail 'Cannot initialize sys.coloros_native_suite gate property.'
[ ! -f "$MODDIR/pending_boot" ] || fail 'Previous modified boot was not confirmed complete.'
generate_files || fail "${PATCH_ERROR:-Cannot generate current-device XML}"
: > "$MODDIR/pending_boot"
: > "$MODDIR/mount-errors.txt"
MOUNTED=
rollback() {
  for T in $MOUNTED; do
    umount "$T" 2>>"$MODDIR/mount-errors.txt" || umount -l "$T" 2>>"$MODDIR/mount-errors.txt"
  done
}
while read -r REL ORIGINAL PATCHED; do
  [ -n "$REL" ] || continue
  FILE="$MODDIR/generated/$REL"
  chown 0:0 "$FILE" && chmod 0644 "$FILE" && chcon u:object_r:system_file:s0 "$FILE" || { rollback; fail 'Cannot label generated XML'; }
  mount -o bind "$FILE" "/$REL" 2>>"$MODDIR/mount-errors.txt" || { rollback; fail "Mount failed: $REL"; }
  MOUNTED="/$REL $MOUNTED"
  SUM=$(sha256sum "/$REL")
  [ "${SUM%% *}" = "$PATCHED" ] || { rollback; fail "Mounted hash mismatch: $REL"; }
done < "$MODDIR/files.tsv"
if ! set_gate 1; then
  rollback
  fail 'Cannot activate sys.coloros_native_suite gate property.'
fi
printf '%s\n' 'ACTIVE: adaptive feature XML mounted; individual UI results require verification.' > "$MODDIR/status.txt"
[ ! -s "$MODDIR/skipped.txt" ] || cat "$MODDIR/skipped.txt" >> "$MODDIR/status.txt"
