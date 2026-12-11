#!/system/bin/sh
[ "${BOOTMODE:-}" = true ] || abort 'Install from the running root manager.'
MODDIR="$MODPATH"
. "$MODDIR/common.sh"
for D in /data/adb/modules/ColorOSCommonFeatureSupplements /data/adb/modules_update/ColorOSCommonFeatureSupplements; do
  [ ! -d "$D" ] || abort 'Remove the broad original feature module and reboot first.'
done
PREV_FEAT="/data/adb/modules/plt120_selective_features/parts/features"
if detect_active_feature_mount; then
  rm -rf "$MODDIR/migrate"
  mkdir -p "$MODDIR/migrate" || abort 'Failed to prepare migration staging directory.'
  if [ -s "$PREV_FEAT/files.tsv" ]; then
    cp "$PREV_FEAT/files.tsv" "$MODDIR/migrate/files.tsv" || abort 'Failed to preserve active files.tsv for migration.'
    : > "$MODDIR/migrate/inodes.tsv"
    while read -r REL ORIGINAL PATCHED; do
      [ -n "$REL" ] || continue
      if [ -f "$PREV_FEAT/generated/$REL" ]; then
        DI=$(file_dev_ino "$PREV_FEAT/generated/$REL" 2>/dev/null || true)
        [ -n "$DI" ] && printf '%s\t%s\n' "$REL" "$DI" >> "$MODDIR/migrate/inodes.tsv"
      fi
    done < "$PREV_FEAT/files.tsv"
    if [ -f "$PREV_FEAT/awk.sha256" ]; then
      cp "$PREV_FEAT/awk.sha256" "$MODDIR/migrate/awk.sha256" || true
    fi
  fi
  : > "$MODDIR/pending_migrate"
  ui_print 'Active feature XML mount detected from a previous installation.'
  ui_print 'Deferred XML regeneration so ORIGINAL baseline hashes stay unpolluted (applied on next boot or Temp Root Action).'
else
  generate_files || abort "${PATCH_ERROR:-Failed to generate local configuration}"
  [ ! -s "$MODDIR/skipped.txt" ] || cat "$MODDIR/skipped.txt"
fi
set_perm_recursive "$MODPATH" 0 0 0755 0644
for F in common.sh post-fs-data.sh service.sh action.sh; do set_perm "$MODPATH/$F" 0 0 0755; done
ui_print 'No model, firmware, ColorOS-version or baseline-hash restriction.'
ui_print 'Configuration is generated from THIS phone; no donor XML is bundled.'
ui_print 'Only the requested feature edits are applied; no global blur/animation changes.'
ui_print 'Reboot required. Per-feature UI/component/cloud verification remains necessary.'
