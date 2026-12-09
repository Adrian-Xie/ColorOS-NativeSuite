#!/system/bin/sh
PATCH_ERROR=
AWK_MODE=
AWK_BIN=
for BB in /data/adb/ksu/bin/busybox /data/adb/magisk/busybox /data/adb/ap/bin/busybox; do
  if [ -x "$BB" ] && "$BB" awk 'BEGIN{exit 0}' >/dev/null 2>&1; then
    AWK_MODE=busybox
    AWK_BIN="$BB"
    break
  fi
done
if [ -z "$AWK_MODE" ]; then
  SYS_AWK=$(PATH=/system/bin:/system/xbin:/vendor/bin:/sbin:/bin command -v awk 2>/dev/null || true)
  if [ -n "$SYS_AWK" ] && [ -x "$SYS_AWK" ] && "$SYS_AWK" 'BEGIN{exit 0}' >/dev/null 2>&1; then
    AWK_MODE=direct
    AWK_BIN="$SYS_AWK"
  fi
fi
run_awk() {
  case "$AWK_MODE" in
    busybox) "$AWK_BIN" awk "$@" ;;
    direct) "$AWK_BIN" "$@" ;;
    *) PATCH_ERROR='No usable awk binary found'; return 1 ;;
  esac
}
generate_files() {
  PATCH_ERROR=
  [ -n "$AWK_MODE" ] || { PATCH_ERROR='No usable awk binary found'; return 1; }
  mkdir -p "$MODDIR/generated" || return 1
  : > "$MODDIR/files.tsv.new"
  : > "$MODDIR/skipped.txt.new"
  COUNT_APP=0; COUNT_OPLUS=0; SEEN='|'
  for BASE in /my_product /product /system/product /my_stock /my_region /system_ext /system; do
    for NAME in com.oplus.app-features.xml com.oplus.oplus-feature.xml; do
      TARGET="$BASE/etc/extension/$NAME"
      [ -f "$TARGET" ] || continue
      REAL=$(readlink -f "$TARGET") || return 1
      case "$SEEN" in *"|$REAL|"*) continue ;; esac
      SEEN="$SEEN$REAL|"
      if [ "$NAME" = com.oplus.app-features.xml ]; then
        KIND=app; PRIMARY=0; [ "$COUNT_APP" -ne 0 ] || PRIMARY=1
      else
        KIND=oplus; PRIMARY=0; [ "$COUNT_OPLUS" -ne 0 ] || PRIMARY=1
      fi
      REL=${TARGET#/}; DEST="$MODDIR/generated/$REL"
      mkdir -p "${DEST%/*}" || return 1
      run_awk -v kind="$KIND" -v primary="$PRIMARY" -f "$MODDIR/patch_features.awk" "$TARGET" > "$DEST.new" 2> "$DEST.err"
      AWK_RC=$?
      ERR_MSG=$(tr '\r\n' '  ' < "$DEST.err" 2>/dev/null)
      rm -f "$DEST.err"
      if [ "$AWK_RC" -ne 0 ] || [ ! -s "$DEST.new" ]; then
        rm -f "$DEST.new"
        [ -n "$ERR_MSG" ] || ERR_MSG='Unsupported XML structure'
        printf 'SKIPPED_XML: %s (%s)\n' "$TARGET" "$ERR_MSG" >> "$MODDIR/skipped.txt.new"
        PATCH_ERROR="Unsupported XML structure: $TARGET ($ERR_MSG)"
        continue
      fi
      mv -f "$DEST.new" "$DEST" || return 1
      A=$(sha256sum "$TARGET"); B=$(sha256sum "$DEST")
      printf '%s\t%s\t%s\n' "$REL" "${A%% *}" "${B%% *}" >> "$MODDIR/files.tsv.new"
      if [ "$KIND" = app ]; then
        COUNT_APP=$((COUNT_APP+1))
      else
        COUNT_OPLUS=$((COUNT_OPLUS+1))
      fi
    done
  done
  if [ "$COUNT_APP" -le 0 ] || [ "$COUNT_OPLUS" -le 0 ]; then
    [ -n "$PATCH_ERROR" ] || PATCH_ERROR='Required ColorOS feature XML files were not found'
    return 1
  fi
  mv -f "$MODDIR/files.tsv.new" "$MODDIR/files.tsv"
  mv -f "$MODDIR/skipped.txt.new" "$MODDIR/skipped.txt"
}
