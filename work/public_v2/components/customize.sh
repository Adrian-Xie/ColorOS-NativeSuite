#!/system/bin/sh
[ "${BOOTMODE:-}" = true ] || abort 'Install from the running root manager.'
MODDIR="$MODPATH"
. "$MODDIR/common.sh"
validate_payloads || abort 'Original APK/library payload failed integrity verification.'
for D in /data/adb/modules/ColorOSCommonFeatureSupplements-AppExtension /data/adb/modules_update/ColorOSCommonFeatureSupplements-AppExtension; do
  [ ! -d "$D" ] || abort 'Remove the broad original application extension and reboot first.'
done
finalize_perms() {
  set_perm_recursive "$MODPATH" 0 0 0755 0644
  for F in common.sh post-fs-data.sh service.sh action.sh; do set_perm "$MODPATH/$F" 0 0 0755; done
}
skip_components() {
  ui_print "OEM components skipped: $1"
  ui_print 'Other suite features (XML / themes / Hook) remain available.'
  printf 'SKIPPED: %s\n' "$1" > "$MODDIR/status.txt"
  : > "$MODDIR/selected.tsv"
  : > "$MODDIR/disable"
  finalize_perms
  exit 0
}
grep -q overlay /proc/filesystems || skip_components 'OverlayFS kernel support is unavailable.'
case "$(getprop ro.product.cpu.abilist)" in *arm64-v8a*) ;; *) skip_components 'Bundled native code requires arm64-v8a.' ;; esac
[ "$(getconf PAGESIZE 2>/dev/null)" = 4096 ] || skip_components 'Bundled 4KB native libraries are not compatible with a non-4KB page-size kernel.'
pm path android >/dev/null 2>&1 || skip_components 'PackageManager is unavailable.'
: > "$MODDIR/selected.tsv"; : > "$MODDIR/selection.txt"
lookup_prev_hash() {
  TARGET_PKG=$1
  PREV_HASH=
  for PREV_SELECTED in \
    /data/adb/modules/plt120_selective_features/parts/components/selected.tsv \
    /data/adb/modules/plt120_components/selected.tsv; do
    [ -f "$PREV_SELECTED" ] || continue
    while read -r P_PKG P_VER P_HASH P_REL P_EXTRA; do
      if [ "$P_PKG" = "$TARGET_PKG" ] && [ -n "$P_HASH" ]; then
        PREV_HASH=$P_HASH
        return 0
      fi
    done < "$PREV_SELECTED"
  done
  return 1
}
while read -r PKG VER HASH REL EXTRA; do
  [ -n "$PKG" ] || continue
  if [ "$PKG" = com.coloros.accessibilityassistant ] && [ "$(getprop ro.build.version.sdk)" -lt 35 ]; then
    printf 'SKIP minSdk35: %s\n' "$PKG" >> "$MODDIR/selection.txt"; continue
  fi
  IN_PREV=0; PREV_HASH=
  if lookup_prev_hash "$PKG"; then IN_PREV=1; fi
  EXISTING=$(pm path "$PKG" 2>/dev/null || true)
  if [ -n "$EXISTING" ]; then
    SYS_PATH=
    HAS_DATA=0
    while IFS= read -r LINE; do
      P=${LINE#package:}
      case "$P" in
        /product/app/"$PKG"/"$PKG".apk|/system/product/app/"$PKG"/"$PKG".apk) SYS_PATH=$P ;;
        /data/app/*) HAS_DATA=1 ;;
      esac
    done <<EOF
$EXISTING
EOF
    if [ -n "$SYS_PATH" ]; then
      SUM=$(sha256sum "$SYS_PATH" 2>/dev/null || true)
      CUR_HASH=${SUM%% *}
      if [ "$CUR_HASH" = "$HASH" ] || { [ "$IN_PREV" = 1 ] && [ "$CUR_HASH" = "$PREV_HASH" ]; }; then
        printf '%s\t%s\t%s\t%s\n' "$PKG" "$VER" "$HASH" "$REL" >> "$MODDIR/selected.tsv"
        printf 'KEEP suite-owned: %s\n' "$PKG" >> "$MODDIR/selection.txt"
        continue
      fi
      printf 'SKIP existing OEM: %s\n' "$PKG" >> "$MODDIR/selection.txt"; continue
    elif [ "$HAS_DATA" = 1 ] && [ "$IN_PREV" = 1 ]; then
      BASE_OK=1
      for CAND in "/product/app/$PKG/$PKG.apk" "/system/product/app/$PKG/$PKG.apk"; do
        if [ -f "$CAND" ]; then
          B_SUM=$(sha256sum "$CAND" 2>/dev/null || true)
          B_HASH=${B_SUM%% *}
          if [ "$B_HASH" != "$HASH" ] && [ "$B_HASH" != "$PREV_HASH" ]; then
            BASE_OK=0
          fi
        fi
      done
      if [ "$BASE_OK" = 1 ]; then
        printf '%s\t%s\t%s\t%s\n' "$PKG" "$VER" "$HASH" "$REL" >> "$MODDIR/selected.tsv"
        printf 'KEEP suite base for /data/app update: %s\n' "$PKG" >> "$MODDIR/selection.txt"
        continue
      fi
      printf 'SKIP existing OEM base: %s\n' "$PKG" >> "$MODDIR/selection.txt"; continue
    else
      printf 'SKIP existing: %s\n' "$PKG" >> "$MODDIR/selection.txt"; continue
    fi
  fi
  printf '%s\t%s\t%s\t%s\n' "$PKG" "$VER" "$HASH" "$REL" >> "$MODDIR/selected.tsv"
  printf 'ADD missing: %s\n' "$PKG" >> "$MODDIR/selection.txt"
done < "$MODDIR/apks.tsv"
finalize_perms
ui_print 'No model/firmware/ColorOS-version lock. No external metamodule dependency.'
cat "$MODDIR/selection.txt"
ui_print 'Standalone tmpfs/OverlayFS mounting adds RAM use for selected payload files.'
ui_print 'Reboot manually. Component registration and actual fluid-cloud/order workflows are separate checks.'
