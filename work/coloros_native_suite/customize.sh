#!/system/bin/sh
[ "${BOOTMODE:-}" = true ] || abort 'Install from the running root manager.'
SUITE_DIR=$MODPATH
ui_print 'ColorOS native suite V4.0 beta: OEM APKs + device-local XML + Recents & UMS/Metis Fluid Cloud Hooks.'
ui_print 'Bundled Zygisk/LSPosed frameworks and DB auto-setup are removed.'
ui_print 'Note: If you hit issues with V4.0 beta, roll back to v3.0.'
while read -r HASH REL; do
  [ -n "$HASH" ] || continue
  SUM=$(sha256sum "$SUITE_DIR/$REL")
  [ "${SUM%% *}" = "$HASH" ] || abort "Suite payload integrity failed: $REL"
done < "$SUITE_DIR/payloads.sha256"
read_prop_id() {
  MOD_ID=
  while IFS= read -r LINE || [ -n "$LINE" ]; do
    LINE=${LINE%"$(printf '\r')"}
    case "$LINE" in
      id=*) MOD_ID=${LINE#id=}; return 0 ;;
    esac
  done < "$1"
  return 1
}
LSP_ACTIVE=0
LSP_DISABLED=0
LSP_REMOVING=0
LSP_STAGED=0
for ID in zygisk_lsposed riru_lsposed lsposed lsposed_irena lsposed_jingmatrix; do
  CUR="/data/adb/modules/$ID"
  UPD="/data/adb/modules_update/$ID"
  if [ -f "$CUR/module.prop" ]; then
    read_prop_id "$CUR/module.prop" || continue
    [ "$MOD_ID" = "$ID" ] || continue
    if [ -e "$CUR/remove" ] || [ -e "$UPD/remove" ]; then
      LSP_REMOVING=1
    elif [ -e "$CUR/disable" ] || [ -e "$UPD/disable" ]; then
      LSP_DISABLED=1
    else
      LSP_ACTIVE=1
      break
    fi
  elif [ -f "$UPD/module.prop" ]; then
    read_prop_id "$UPD/module.prop" || continue
    [ "$MOD_ID" = "$ID" ] || continue
    if [ -e "$UPD/remove" ]; then
      LSP_REMOVING=1
    elif [ -e "$UPD/disable" ]; then
      LSP_DISABLED=1
    else
      LSP_STAGED=1
    fi
  fi
done
if [ "$LSP_ACTIVE" != 1 ]; then
  [ "$LSP_STAGED" != 1 ] || abort 'LSPosed is staged in modules_update and not active yet. Reboot first to activate LSPosed, then install this suite.'
  [ "$LSP_DISABLED" != 1 ] || abort 'Existing LSPosed module is disabled. Enable it and reboot before installing this suite.'
  [ "$LSP_REMOVING" != 1 ] || abort 'Existing LSPosed module is pending removal. Finish or cancel removal before installing this suite.'
  abort 'Active LSPosed framework not found. This suite no longer bundles Zygisk/LSPosed. Install and activate a compatible Zygisk + LSPosed framework first, then reinstall.'
fi
(
 MODPATH="$SUITE_DIR/parts/features"
 . "$MODPATH/customize.sh"
) || abort 'Device-local feature preparation failed.'
(
 MODPATH="$SUITE_DIR/parts/components"
 . "$MODPATH/customize.sh"
) || abort 'OEM component selection failed.'
(
 MODPATH="$SUITE_DIR/parts/themes"
 . "$MODPATH/customize.sh"
) || abort 'OEM template preparation failed.'
# Keep root-manager-owned files/scripts and mount implementation clean.
set_perm_recursive "$SUITE_DIR" 0 0 0755 0644
for F in customize.sh post-fs-data.sh service.sh action.sh uninstall.sh soft-reboot-apply.sh; do set_perm "$SUITE_DIR/$F" 0 0 0755; done
for P in features components themes; do
 for F in common.sh post-fs-data.sh service.sh action.sh; do set_perm "$SUITE_DIR/parts/$P/$F" 0 0 0755; done
done
# Native PackageManager performs the signature/version checks. No permission/privacy auto-acceptance.
# PackageManager cannot read /data/adb. Give it a separately labeled temporary copy.
install_hook_apk() {
  SRC_APK=$1
  LOG_FILE=$2
  LABEL=$3
  APK_STAGE="/data/local/tmp/coloros-native-suite-$$-${LOG_FILE%.txt}.apk"
  cp "$SRC_APK" "$APK_STAGE" || abort "Cannot stage $LABEL."
  chmod 0644 "$APK_STAGE"
  chcon u:object_r:shell_data_file:s0 "$APK_STAGE" || { rm -f "$APK_STAGE"; abort "Cannot label $LABEL."; }
  # cmd package forwards stdout to system_server: keep its descriptor a pipe rather
  # than a root-private /data/adb log file, which SELinux denies to system_server.
  INSTALL_RESULT=$(pm install -r --user 0 "$APK_STAGE" 2>&1)
  INSTALL_CODE=$?
  printf '%s\n' "$INSTALL_RESULT" > "$SUITE_DIR/$LOG_FILE"
  rm -f "$APK_STAGE"
  [ "$INSTALL_CODE" = 0 ] || { cat "$SUITE_DIR/$LOG_FILE"; abort "$LABEL install failed."; }
  grep -q Success "$SUITE_DIR/$LOG_FILE" || abort "$LABEL installation was not confirmed."
}
install_hook_apk "$SUITE_DIR/payload/native-repairs.apk" "hook-install.txt" "Recents Repair APK"
install_hook_apk "$SUITE_DIR/payload/fluid-cloud-fix.apk" "hook-fluid-install.txt" "Fluid Cloud Fix APK"
# Migrate only the previous companion when components are active and all its selected packages are covered.
selected_has_pkg() {
  WANT_PKG=$1
  while read -r S_PKG S_REST; do
    [ "$S_PKG" = "$WANT_PKG" ] && return 0
  done < "$SUITE_DIR/parts/components/selected.tsv"
  return 1
}
if [ ! -f "$SUITE_DIR/parts/components/disable" ] && [ -s "$SUITE_DIR/parts/components/selected.tsv" ]; then
 for OLD in /data/adb/modules/plt120_components /data/adb/modules_update/plt120_components; do
  if [ -f "$OLD/module.prop" ] && grep -q '^id=plt120_components$' "$OLD/module.prop"; then
   MIGRATE_OK=0
   if [ -s "$OLD/selected.tsv" ]; then
    MIGRATE_OK=1
    O_COUNT=0
    while read -r O_PKG O_REST; do
     [ -n "$O_PKG" ] || continue
     O_COUNT=$((O_COUNT+1))
     if ! selected_has_pkg "$O_PKG"; then
      MIGRATE_OK=0
      break
     fi
    done < "$OLD/selected.tsv"
    [ "$O_COUNT" -gt 0 ] || MIGRATE_OK=0
   fi
   if [ "$MIGRATE_OK" = 1 ]; then
    : > "$OLD/disable"; ui_print 'Previous companion disabled automatically; its payload is included here.'
   else
    ui_print 'Previous plt120_components kept enabled because its selected package list could not be fully verified as migrated.'
   fi
  fi
 done
fi
MISSING_FLUID_APPS=0
if ! pm path com.oplus.pantanal.ums >/dev/null 2>&1; then
  ui_print 'TIP: com.oplus.pantanal.ums (智慧建议服务) is not installed on this device; install a ROM-compatible version (e.g. via AppShare) for full Fluid Cloud.'
  MISSING_FLUID_APPS=1
fi
if ! pm path com.oplus.metis >/dev/null 2>&1; then
  ui_print 'TIP: com.oplus.metis (智慧决策服务) is not installed on this device; install a ROM-compatible version (e.g. via AppShare) for full Fluid Cloud.'
  MISSING_FLUID_APPS=1
fi
ui_print 'Installation complete (V4.0 beta).'
ui_print '- Permanent Root (KSU / KSU Next): reboot normally to apply.'
if [ -f "$SUITE_DIR/parts/features/pending_migrate" ]; then
  case "$SUITE_DIR" in
    /data/adb/modules_update/*)
      ui_print '- Temp Root upgrading over active v3 (staged in modules_update): perform a normal reboot first, then re-acquire Temp Root and tap Action (manager Action still runs old v3 until modules_update is promoted).' ;;
    *)
      ui_print '- Temp Root upgrading over active v3: tap Action to migrate XML mounts to V4, then soft reboot and tap Action again to verify.' ;;
  esac
else
  ui_print '- Temp Root + soft reboot: tap the module Action button to auto-mount (no terminal needed), then soft reboot and tap Action again to verify.'
fi
ui_print 'Enable BOTH modules in LSPosed Manager, then reboot:'
ui_print '  1) "ColorOS 堆叠稳定修复" -> scope ONLY: com.android.launcher'
ui_print '  2) "ColorOS 流体云增强修复" -> scope: com.oplus.pantanal.ums + com.oplus.metis'
ui_print 'OEM account login, permissions, weather city and real-order cloud eligibility still require the owner.'
