"""One flashable suite: device-local XML, OEM packages, native repair APKs and temp-root apply script (no bundled frameworks)."""
from pathlib import Path
import argparse, hashlib, json, shutil, struct, sys, zipfile

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'work/public_v2'
SNAPSHOT = ROOT / 'work/coloros_native_suite'
OUT = ROOT / 'outputs/integrated'
VERSION = '4.0-beta'
VERSION_CODE = '40000'
ARTIFACT_NAME = f'ColorOS_NativeSuite_{VERSION}.zip'
EXPECTED_FLUID_CERT_SHA256 = '44d765c0bfbd836a42d1cb77385a0c1247834ddac13570f240b6822517f3d57b'
EXPECTED_FLUID_APK_SHA256 = '4e673be9b3933d38d5b2740dba666098bffb4d3ece175a4dec2748c5014ccf73'

FORBIDDEN_ENTRIES = {
    'setup-hook.sh',
    'payload/scope-helper.dex',
}
FORBIDDEN_PREFIXES = (
    'dependencies/',
    '.git/',
)
FORBIDDEN_BASENAMES = {
    'disable',
    'remove',
    'pending_boot',
    'pending_migrate',
    'migrate',
    'inodes.tsv',
    'awk.sha256',
    'selected.tsv',
    'selection.txt',
    'status.txt',
    'mount-errors.txt',
    'prepare-log.txt',
    'wallpapers-apk.txt',
    'hook-install.txt',
    'hook-fluid-install.txt',
    'hook-setup.txt',
    'hook-setup.log',
    'hook-uninstall.txt',
    'hook-fluid-uninstall.txt',
    'framework_first_install',
    'files.tsv',
    'skipped.txt',
    'temp-root-applied',
}
LF_ONLY_SUFFIXES = {'.sh', '.awk', '.tsv', '.prop', '.sha256'}
LF_ONLY_NAMES = {'module.prop', 'xposed_init', 'payloads.sha256'}

TOP_FILES = {
    'module.prop': f'''id=plt120_selective_features
name=ColorOS 原生功能整合补全（V4.0 beta）
version={VERSION}
versionCode={VERSION_CODE}
author=Local customization; OEM APKs from user-supplied extension
description=【V4.0 beta 测试版】原厂流体云配套、堆叠后台、桌面卡片、主题资源、堆叠稳定修复，新增 UMS/Metis 双作用域流体云增强修复模块（定向解除低配流体云限制，不波及系统全局负载）。面向 ColorOS 15+，支持 KSU 永久 Root 与临时 Root Action 自动热挂载；如遇异常请回退至 v3.0 正式版。
''',
    'skip_mount': '',
    'skip_mountify': '',
    'customize.sh': r'''#!/system/bin/sh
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
''',
    'post-fs-data.sh': r'''#!/system/bin/sh
SUITE_DIR=${0%/*}
rm -f "$SUITE_DIR/temp-root-applied"
[ ! -e "$SUITE_DIR/disable" ] && [ ! -e "$SUITE_DIR/remove" ] || exit 0
: > "$SUITE_DIR/status.txt"
for P in features components themes; do
 sh "$SUITE_DIR/parts/$P/post-fs-data.sh" || echo "FAILED: $P; see parts/$P/status.txt" >> "$SUITE_DIR/status.txt"
done
''',
    'service.sh': r'''#!/system/bin/sh
SUITE_DIR=${0%/*}
[ ! -e "$SUITE_DIR/disable" ] && [ ! -e "$SUITE_DIR/remove" ] || exit 0
for P in features components themes; do sh "$SUITE_DIR/parts/$P/service.sh"; done
''',
    'action.sh': r'''#!/system/bin/sh
SUITE_DIR=${0%/*}
GATE=$(getprop sys.coloros_native_suite 2>/dev/null || echo 0)
FLUID_GATE=$(getprop sys.coloros_fluid_fix 2>/dev/null || echo 0)
NEED_APPLY=0
if [ "$GATE" != 1 ] || [ "$FLUID_GATE" != 1 ] || [ -f "$SUITE_DIR/parts/features/pending_migrate" ]; then
  NEED_APPLY=1
elif [ -f "$SUITE_DIR/temp-root-applied" ] && [ -s "$SUITE_DIR/parts/features/files.tsv" ]; then
  CUR_AWK=$(sha256sum "$SUITE_DIR/parts/features/patch_features.awk" 2>/dev/null || true)
  SAVED_AWK=$(cat "$SUITE_DIR/parts/features/awk.sha256" 2>/dev/null || true)
  [ -n "${CUR_AWK%% *}" ] && [ "${CUR_AWK%% *}" = "$SAVED_AWK" ] || NEED_APPLY=1
fi
if [ "$NEED_APPLY" = 1 ] \
  && [ ! -e "$SUITE_DIR/disable" ] && [ ! -e "$SUITE_DIR/remove" ] \
  && [ ! -f "$SUITE_DIR/parts/features/disable" ] && [ ! -f "$SUITE_DIR/parts/features/remove" ] \
  && [ ! -f "$SUITE_DIR/parts/features/pending_boot" ]; then
 echo '=== Startup mount not detected or upgrade migration pending (Temp Root mode): auto-applying mounts ==='
 if sh "$SUITE_DIR/soft-reboot-apply.sh"; then
  echo '>>> Mounts ready! Trigger a soft reboot now, then tap Action again to verify. <<<'
  exit 0
 else
  RC=$?
  echo '>>> Auto-apply failed. Inspect the output above before soft rebooting. <<<'
  exit "$RC"
 fi
fi
VERIFY_RC=0
if [ "$GATE" = 1 ] && [ "$FLUID_GATE" = 1 ] && [ -f "$SUITE_DIR/temp-root-applied" ]; then
 sh "$SUITE_DIR/soft-reboot-apply.sh" --verify || VERIFY_RC=$?
 echo '---'
fi
for P in features components themes; do
 echo "[$P]"
 sh "$SUITE_DIR/parts/$P/action.sh"
done
echo '[Hook]'
printf 'GATE sys.coloros_native_suite=%s\n' "$(getprop sys.coloros_native_suite 0)"
printf 'GATE sys.coloros_fluid_fix=%s\n' "$(getprop sys.coloros_fluid_fix 0)"
printf 'Recents APK: '; pm path cn.local.plt120.recentsfix 2>/dev/null || echo 'not installed'
printf 'FluidFix APK: '; pm path cn.local.coloros.fluidcloudfix 2>/dev/null || echo 'not installed'
echo 'Note 1: Enable "ColorOS 堆叠稳定修复" in LSPosed for com.android.launcher only.'
echo 'Note 2: Enable "ColorOS 流体云增强修复" in LSPosed for com.oplus.pantanal.ums + com.oplus.metis.'
[ -s "$SUITE_DIR/status.txt" ] && cat "$SUITE_DIR/status.txt"
echo '[OEM fluid capability]'
content call --uri content://com.oplus.pantanal.ums.IntentProvider --method isFluidCloudSupport 2>&1
echo '[OEM companion components]'
for PKG in com.heytap.speechassist com.oplus.pantanal.ums com.oplus.metis com.coloros.sceneservice com.coloros.colordirectservice com.coloros.directui; do
 printf '%s: ' "$PKG"
 if ! pm path "$PKG" 2>/dev/null; then
  case "$PKG" in
   com.oplus.pantanal.ums|com.oplus.metis) echo 'NOT INSTALLED (install ROM-compatible APK via AppShare for full Fluid Cloud)' ;;
   *) echo 'not installed' ;;
  esac
 fi
done
exit "$VERIFY_RC"
''',
    'uninstall.sh': r'''#!/system/bin/sh
SUITE_DIR=${0%/*}
RESETPROP_BIN=
for RP in /data/adb/ksu/bin/resetprop /data/adb/magisk/resetprop /data/adb/ap/bin/resetprop; do
  if [ -x "$RP" ]; then
    RESETPROP_BIN=$RP
    break
  fi
done
clear_prop() {
  if [ -n "$RESETPROP_BIN" ]; then
    "$RESETPROP_BIN" -n "$1" 0 >/dev/null 2>&1 || setprop "$1" 0 >/dev/null 2>&1 || true
  else
    setprop "$1" 0 >/dev/null 2>&1 || true
  fi
}
clear_prop sys.coloros_native_suite
clear_prop sys.coloros_fluid_fix
# Frameworks are user-managed; never touch them.
if pm path cn.local.plt120.recentsfix >/dev/null 2>&1; then
 UNINSTALL_OUT=$(pm uninstall --user 0 cn.local.plt120.recentsfix 2>&1)
 UNINSTALL_RC=$?
 printf 'rc=%s %s\n' "$UNINSTALL_RC" "$UNINSTALL_OUT" > "$SUITE_DIR/hook-uninstall.txt" 2>/dev/null || true
fi
if pm path cn.local.coloros.fluidcloudfix >/dev/null 2>&1; then
 UNINSTALL_OUT=$(pm uninstall --user 0 cn.local.coloros.fluidcloudfix 2>&1)
 UNINSTALL_RC=$?
 printf 'rc=%s %s\n' "$UNINSTALL_RC" "$UNINSTALL_OUT" > "$SUITE_DIR/hook-fluid-uninstall.txt" 2>/dev/null || true
fi
''',
    'soft-reboot-apply.sh': r'''#!/system/bin/sh
# Experimental temp-root / soft-reboot mount helper.
# Does not touch read-only partitions or persistent-root pending_boot locks.
MODE=apply
DO_SOFT_REBOOT=0
for ARG in "$@"; do
  case "$ARG" in
    --verify) MODE=verify ;;
    --soft-reboot) DO_SOFT_REBOOT=1 ;;
    -h|--help)
      echo 'Usage: sh soft-reboot-apply.sh [--soft-reboot | --verify]'
      echo '  (default)      Mount features/components/themes in PID 1 mount namespace and enable Hook gates.'
      echo '  --soft-reboot  Same as default, then run "setprop ctl.restart zygote" if features succeeded.'
      echo '  --verify       Verify active mounts, Hook gates and PackageManager component registration.'
      exit 0 ;;
    *)
      echo "ERROR: unknown argument: $ARG"
      exit 2 ;;
  esac
done

[ "$(id -u 2>/dev/null || echo 1)" = 0 ] || { echo 'ERROR: root privileges required.'; exit 1; }

SCRIPT_DIR=$(CDPATH= cd -- "${0%/*}" 2>/dev/null && pwd) || { echo 'ERROR: cannot resolve module directory.'; exit 1; }
SCRIPT_PATH="$SCRIPT_DIR/${0##*/}"
SUITE_DIR="$SCRIPT_DIR"

[ ! -e "$SUITE_DIR/disable" ] && [ ! -e "$SUITE_DIR/remove" ] || { echo 'ABORT: suite module is disabled or pending removal.'; exit 1; }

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

set_prop_checked() {
  KEY=$1
  VAL=$2
  if [ -n "$RESETPROP_BIN" ]; then
    "$RESETPROP_BIN" -n "$KEY" "$VAL" >/dev/null 2>&1 || return 1
  else
    setprop "$KEY" "$VAL" >/dev/null 2>&1 || return 1
  fi
  [ "$(getprop "$KEY" 2>/dev/null)" = "$VAL" ]
}

set_gates() {
  VAL=$1
  if [ "$VAL" = 1 ]; then
    if ! set_prop_checked sys.coloros_fluid_fix 1; then
      set_prop_checked sys.coloros_native_suite 0 || true
      set_prop_checked sys.coloros_fluid_fix 0 || true
      echo "[gates] FAILED activating sys.coloros_fluid_fix (final suite=$(getprop sys.coloros_native_suite 2>/dev/null || echo ?), fluid=$(getprop sys.coloros_fluid_fix 2>/dev/null || echo ?))"
      return 1
    fi
    if ! set_prop_checked sys.coloros_native_suite 1; then
      set_prop_checked sys.coloros_native_suite 0 || true
      set_prop_checked sys.coloros_fluid_fix 0 || true
      echo "[gates] FAILED activating sys.coloros_native_suite (final suite=$(getprop sys.coloros_native_suite 2>/dev/null || echo ?), fluid=$(getprop sys.coloros_fluid_fix 2>/dev/null || echo ?))"
      return 1
    fi
    return 0
  else
    RC=0
    set_prop_checked sys.coloros_native_suite 0 || RC=1
    set_prop_checked sys.coloros_fluid_fix 0 || RC=1
    return "$RC"
  fi
}

find_nsenter() {
  NS_MODE=
  NS_BIN=
  for BB in /data/adb/ksu/bin/busybox /data/adb/magisk/busybox /data/adb/ap/bin/busybox; do
    if [ -x "$BB" ] && "$BB" nsenter --help >/dev/null 2>&1; then
      NS_MODE=busybox
      NS_BIN=$BB
      return 0
    fi
  done
  SYS_NS=$(PATH=/system/bin:/system/xbin:/vendor/bin:/sbin:/bin command -v nsenter 2>/dev/null || true)
  if [ -n "$SYS_NS" ] && [ -x "$SYS_NS" ]; then
    NS_MODE=direct
    NS_BIN=$SYS_NS
    return 0
  fi
  return 1
}

check_target_process_ns() {
  INIT_NS=$1
  NS_MISMATCH=0
  CHECKED_PROCS=0
  for PROC in zygote64 zygote system_server; do
    PIDS=$(pidof "$PROC" 2>/dev/null || true)
    for PID in $PIDS; do
      [ -e "/proc/$PID/ns/mnt" ] || continue
      P_NS=$(readlink "/proc/$PID/ns/mnt" 2>/dev/null || true)
      [ -n "$P_NS" ] || continue
      CHECKED_PROCS=$((CHECKED_PROCS+1))
      if [ "$P_NS" != "$INIT_NS" ]; then
        echo "WARNING: $PROC (pid $PID) uses a separate mount namespace ($P_NS != $INIT_NS); mounts in PID 1 may not propagate across soft reboot."
        NS_MISMATCH=1
      fi
    done
  done
  if [ "$CHECKED_PROCS" = 0 ]; then
    echo 'WARNING: could not inspect zygote/system_server mount namespace; cannot confirm mount visibility.'
    return 1
  fi
  return "$NS_MISMATCH"
}

run_verify() {
  V_FAIL=0
  echo "=== Verify ColorOS NativeSuite ($SUITE_DIR) ==="
  SELF_NS=$(readlink /proc/self/ns/mnt 2>/dev/null || true)
  INIT_NS=$(readlink /proc/1/ns/mnt 2>/dev/null || true)
  if [ -z "$SELF_NS" ] || [ -z "$INIT_NS" ]; then
    echo '[namespace] FAILED: cannot read /proc mount namespaces'
    V_FAIL=1
  elif [ "$SELF_NS" != "$INIT_NS" ]; then
    echo "[namespace] FAILED: verify shell is not in PID 1 mount namespace ($SELF_NS != $INIT_NS)"
    V_FAIL=1
  else
    if ! check_target_process_ns "$INIT_NS"; then
      echo '[namespace] FAILED: zygote/system_server mount namespace differs from PID 1'
      V_FAIL=1
    else
      echo '[namespace] OK (matches PID 1 and checked system processes)'
    fi
  fi

  # 1. features
  if [ -f "$SUITE_DIR/parts/features/disable" ] || [ -f "$SUITE_DIR/parts/features/remove" ]; then
    echo '[features] SKIPPED: disabled/removed'
  elif [ -f "$SUITE_DIR/parts/features/pending_migrate" ]; then
    echo '[features] FAILED: pending_migrate still present (upgrade migration not completed)'
    V_FAIL=1
  elif [ ! -s "$SUITE_DIR/parts/features/files.tsv" ]; then
    echo '[features] FAILED: files.tsv missing or empty'
    V_FAIL=1
  else
    F_OK=1
    CUR_AWK=$(sha256sum "$SUITE_DIR/parts/features/patch_features.awk" 2>/dev/null || true)
    SAVED_AWK=$(cat "$SUITE_DIR/parts/features/awk.sha256" 2>/dev/null || true)
    if [ -z "${CUR_AWK%% *}" ] || [ "${CUR_AWK%% *}" != "$SAVED_AWK" ]; then
      echo '[features] FAILED: awk.sha256 mismatch (stale XML rules)'
      F_OK=0
    fi
    while read -r REL ORIGINAL PATCHED; do
      [ -n "$REL" ] || continue
      SUM=$(sha256sum "/$REL" 2>/dev/null || true)
      if [ "${SUM%% *}" != "$PATCHED" ]; then
        echo "[features] FAILED: /$REL hash mismatch (mount not visible)"
        F_OK=0
      fi
    done < "$SUITE_DIR/parts/features/files.tsv"
    GATE=$(getprop sys.coloros_native_suite 2>/dev/null || echo 0)
    FLUID_GATE=$(getprop sys.coloros_fluid_fix 2>/dev/null || echo 0)
    if [ "$F_OK" = 1 ] && [ "$GATE" = 1 ] && [ "$FLUID_GATE" = 1 ]; then
      echo '[features] OK (XML mounts + awk hash verified, gates=1/1)'
    else
      echo "[features] FAILED (mounts_ok=$F_OK, suite_gate=$GATE, fluid_gate=$FLUID_GATE)"
      V_FAIL=1
    fi
  fi

  # 2. components
  if [ -f "$SUITE_DIR/parts/components/disable" ] || [ -f "$SUITE_DIR/parts/components/remove" ]; then
    echo '[components] SKIPPED: disabled/removed'
  elif [ ! -s "$SUITE_DIR/parts/components/selected.tsv" ]; then
    echo '[components] SKIPPED: no missing components selected'
  else
    (
      MODDIR="$SUITE_DIR/parts/components"
      . "$MODDIR/common.sh"
      if ! verify_mounts; then
        echo '[components] FAILED: overlayfs APK mount hash mismatch'
        exit 1
      fi
      C_FAIL=0
      while read -r PKG VER HASH REL EXTRA; do
        [ -n "$PKG" ] || continue
        PATHS=$(pm path "$PKG" 2>/dev/null || true)
        STATE=missing
        if [ -n "$PATHS" ]; then
          while IFS= read -r LINE; do
            case "$LINE" in
              package:/product/app/"$PKG"/"$PKG".apk|package:/system/product/app/"$PKG"/"$PKG".apk)
                STATE=system; break ;;
              package:/data/app/*)
                STATE=updated ;;
            esac
          done <<EOF
$PATHS
EOF
        fi
        case "$STATE" in
          system) echo "[components] OK registered: $PKG" ;;
          updated) echo "[components] OK updated in /data/app (base mounted): $PKG" ;;
          *) echo "[components] FAILED unregistered in PackageManager: $PKG"; C_FAIL=1 ;;
        esac
      done < "$MODDIR/selected.tsv"
      exit "$C_FAIL"
    ) || V_FAIL=1
  fi

  # 3. themes
  if [ -f "$SUITE_DIR/parts/themes/disable" ] || [ -f "$SUITE_DIR/parts/themes/remove" ]; then
    echo '[themes] SKIPPED: disabled/removed'
  else
    (
      MODDIR="$SUITE_DIR/parts/themes"
      . "$MODDIR/common.sh"
      if [ -f "$MODDIR/generated/inspiration_theme_templates.json" ] && cmp -s "$MODDIR/generated/inspiration_theme_templates.json" "$THEME_TARGET/inspiration_theme_templates.json"; then
        echo '[themes] OK (template catalogue mount visible)'
      else
        echo '[themes] FAILED (template catalogue mount not visible)'
        exit 1
      fi
    ) || V_FAIL=1
  fi

  # 4. Hook APKs
  APK_PATH=$(pm path cn.local.plt120.recentsfix 2>/dev/null || true)
  if [ -n "$APK_PATH" ]; then
    echo "[Hook] Recents APK installed ($APK_PATH); ensure enabled for com.android.launcher in LSPosed"
  else
    echo '[Hook] FAILED: cn.local.plt120.recentsfix is not installed'
    V_FAIL=1
  fi
  FLUID_APK_PATH=$(pm path cn.local.coloros.fluidcloudfix 2>/dev/null || true)
  if [ -n "$FLUID_APK_PATH" ]; then
    echo "[Hook] FluidFix APK installed ($FLUID_APK_PATH); ensure enabled for com.oplus.pantanal.ums + com.oplus.metis in LSPosed"
  else
    echo '[Hook] FAILED: cn.local.coloros.fluidcloudfix is not installed'
    V_FAIL=1
  fi

  [ "$V_FAIL" = 0 ] && echo 'VERIFY_RESULT: PASS' || echo 'VERIFY_RESULT: FAILED'
  return "$V_FAIL"
}

if [ "$MODE" = verify ]; then
  SELF_NS=$(readlink /proc/self/ns/mnt 2>/dev/null || true)
  INIT_NS=$(readlink /proc/1/ns/mnt 2>/dev/null || true)
  if [ -n "$SELF_NS" ] && [ -n "$INIT_NS" ] && [ "$SELF_NS" != "$INIT_NS" ] && [ "${COLOROS_IN_GLOBAL_NS:-0}" != 1 ]; then
    if find_nsenter; then
      export COLOROS_IN_GLOBAL_NS=1
      case "$NS_MODE" in
        busybox) exec "$NS_BIN" nsenter -t 1 -m -- sh "$SCRIPT_PATH" "$@" ;;
        direct) exec "$NS_BIN" -t 1 -m -- sh "$SCRIPT_PATH" "$@" ;;
      esac
    fi
  fi
  run_verify
  exit $?
fi

# Switch into PID 1 global mount namespace before mounting.
SELF_NS=$(readlink /proc/self/ns/mnt 2>/dev/null || true)
INIT_NS=$(readlink /proc/1/ns/mnt 2>/dev/null || true)
if [ -z "$SELF_NS" ] || [ -z "$INIT_NS" ]; then
  echo 'ERROR: cannot read /proc mount namespaces; cannot verify global mount visibility.'
  exit 1
fi
if [ "$SELF_NS" != "$INIT_NS" ]; then
  if [ "${COLOROS_IN_GLOBAL_NS:-0}" = 1 ]; then
    echo "ERROR: failed to enter PID 1 mount namespace ($SELF_NS != $INIT_NS)."
    exit 1
  fi
  if ! find_nsenter; then
    echo 'ERROR: current shell is not in PID 1 mount namespace and no nsenter binary was found.'
    exit 1
  fi
  export COLOROS_IN_GLOBAL_NS=1
  case "$NS_MODE" in
    busybox) exec "$NS_BIN" nsenter -t 1 -m -- sh "$SCRIPT_PATH" "$@" ;;
    direct) exec "$NS_BIN" -t 1 -m -- sh "$SCRIPT_PATH" "$@" ;;
  esac
  echo 'ERROR: nsenter exec failed.'
  exit 1
fi

echo "=== Temp-Root Apply ($SUITE_DIR) ==="
case "$SUITE_DIR" in
  /data/adb/modules_update/*)
    echo 'NOTE: running from modules_update. If your temp-root tool clears modules_update during soft reboot, re-run from /data/adb/modules afterward.' ;;
esac
NS_WARN=0
check_target_process_ns "$INIT_NS" || NS_WARN=1

# 1. features
FEAT_STATUS=FAILED
if [ -f "$SUITE_DIR/parts/features/disable" ] || [ -f "$SUITE_DIR/parts/features/remove" ]; then
  set_gates 0 || true
  FEAT_STATUS=SKIPPED
  echo '[features] SKIPPED: disabled/removed'
else
  if (
    MODDIR="$SUITE_DIR/parts/features"
    . "$MODDIR/common.sh"

    CUR_AWK_HASH=$(current_awk_hash) || { echo '[features] FAILED: cannot hash patch_features.awk'; exit 1; }
    SAVED_AWK_HASH=$(cat "$MODDIR/awk.sha256" 2>/dev/null || true)
    NEED_MIGRATE=0
    if [ -f "$MODDIR/pending_migrate" ]; then
      NEED_MIGRATE=1
    elif [ -s "$MODDIR/files.tsv" ] && [ "$SAVED_AWK_HASH" != "$CUR_AWK_HASH" ]; then
      NEED_MIGRATE=1
    fi

    if [ "$NEED_MIGRATE" = 1 ]; then
      OLD_MANIFEST=
      OLD_INODES=
      OLD_GEN_DIR=
      if [ -f "$MODDIR/pending_migrate" ]; then
        [ -s "$MODDIR/migrate/files.tsv" ] && OLD_MANIFEST="$MODDIR/migrate/files.tsv"
        [ -f "$MODDIR/migrate/inodes.tsv" ] && OLD_INODES="$MODDIR/migrate/inodes.tsv"
      elif [ -s "$MODDIR/files.tsv" ]; then
        OLD_MANIFEST="$MODDIR/files.tsv"
        OLD_GEN_DIR="$MODDIR/generated"
      fi
      if [ -z "$OLD_MANIFEST" ]; then
        echo '[features] FAILED: previous active feature mount detected without verifiable migration manifest; please perform a normal reboot first.'
        exit 1
      fi

      lookup_old_inode() {
        WANT_REL=$1
        if [ -n "$OLD_INODES" ] && [ -r "$OLD_INODES" ]; then
          while read -r I_REL I_DI; do
            [ "$I_REL" = "$WANT_REL" ] && { printf '%s' "$I_DI"; return 0; }
          done < "$OLD_INODES"
        fi
        if [ -n "$OLD_GEN_DIR" ] && [ -f "$OLD_GEN_DIR/$WANT_REL" ]; then
          file_dev_ino "$OLD_GEN_DIR/$WANT_REL" && return 0
        fi
        return 1
      }

      # Pre-check ALL old manifest entries before modifying any mount or gate.
      UMOUNT_LIST=
      OLD_COUNT=0
      while read -r REL ORIGINAL PATCHED; do
        [ -n "$REL" ] || continue
        OLD_COUNT=$((OLD_COUNT+1))
        REAL_MP=$(readlink -f "/$REL" 2>/dev/null || true)
        [ -n "$REAL_MP" ] || { echo "[features] FAILED: cannot resolve canonical path for /$REL; normal reboot required."; exit 1; }
        CUR_SUM=$(sha256sum "$REAL_MP" 2>/dev/null || true)
        CUR_HASH=${CUR_SUM%% *}
        [ -n "$CUR_HASH" ] || { echo "[features] FAILED: cannot hash $REAL_MP during migration pre-check; normal reboot required."; exit 1; }
        MP_MATCH=
        if is_exact_mountpoint "$REAL_MP"; then
          MP_MATCH="$REAL_MP"
        elif [ "$REAL_MP" != "/$REL" ] && is_exact_mountpoint "/$REL"; then
          MP_MATCH="/$REL"
        fi
        if [ -n "$MP_MATCH" ]; then
          if [ "$CUR_HASH" != "$PATCHED" ]; then
            echo "[features] FAILED: $MP_MATCH is mounted but hash does not match previous PATCHED; refusing to unmount unknown mount. Normal reboot required."
            exit 1
          fi
          EXP_DI=$(lookup_old_inode "$REL" 2>/dev/null || true)
          ACT_DI=$(file_dev_ino "$MP_MATCH" 2>/dev/null || true)
          if [ -z "$EXP_DI" ] || [ -z "$ACT_DI" ] || [ "$EXP_DI" != "$ACT_DI" ]; then
            echo "[features] FAILED: $MP_MATCH mount ownership (dev:inode) could not be verified ($ACT_DI != $EXP_DI); refusing to unmount. Normal reboot required."
            exit 1
          fi
          UMOUNT_LIST="$UMOUNT_LIST $MP_MATCH"
        else
          if [ "$CUR_HASH" != "$ORIGINAL" ]; then
            echo "[features] FAILED: $REAL_MP is not a mountpoint and differs from ORIGINAL baseline; normal reboot required."
            exit 1
          fi
        fi
      done < "$OLD_MANIFEST"
      [ "$OLD_COUNT" -gt 0 ] || { echo '[features] FAILED: empty migration manifest; normal reboot required.'; exit 1; }

      set_gates 0 || { echo '[features] FAILED: cannot clear gates before XML migration'; exit 1; }
      for MP_TARGET in $UMOUNT_LIST; do
        umount "$MP_TARGET" || { echo "[features] FAILED: umount $MP_TARGET failed during migration; please perform a normal reboot."; exit 1; }
        if is_exact_mountpoint "$MP_TARGET"; then
          echo "[features] FAILED: $MP_TARGET is still mounted after umount; please perform a normal reboot."
          exit 1
        fi
      done
      while read -r REL ORIGINAL PATCHED; do
        [ -n "$REL" ] || continue
        REAL_MP=$(readlink -f "/$REL" 2>/dev/null || true)
        [ -n "$REAL_MP" ] || { echo "[features] FAILED: cannot resolve /$REL after umount; please perform a normal reboot."; exit 1; }
        CUR_SUM=$(sha256sum "$REAL_MP" 2>/dev/null || true)
        if [ "${CUR_SUM%% *}" != "$ORIGINAL" ]; then
          echo "[features] FAILED: $REAL_MP did not revert to ORIGINAL baseline after umount; please perform a normal reboot."
          exit 1
        fi
      done < "$OLD_MANIFEST"
      rm -rf "$MODDIR/migrate" "$MODDIR/pending_migrate"
      generate_files || { echo "[features] FAILED: ${PATCH_ERROR:-cannot generate upgraded XML}"; exit 1; }
    fi

    ALREADY_ALL=0
    ALREADY=0
    PARTIAL_SAFE=0
    SAVED_AWK_HASH=$(cat "$MODDIR/awk.sha256" 2>/dev/null || true)
    if [ -s "$MODDIR/files.tsv" ] && [ "$SAVED_AWK_HASH" = "$CUR_AWK_HASH" ]; then
      ALREADY_ALL=1
      PARTIAL_SAFE=1
      TOTAL_F=0
      while read -r REL ORIGINAL PATCHED; do
        [ -n "$REL" ] || continue
        TOTAL_F=$((TOTAL_F+1))
        CUR_SUM=$(sha256sum "/$REL" 2>/dev/null || true)
        CUR_HASH=${CUR_SUM%% *}
        if [ "$CUR_HASH" = "$PATCHED" ]; then
          ALREADY=$((ALREADY+1))
        else
          ALREADY_ALL=0
          GEN_SUM=$(sha256sum "$MODDIR/generated/$REL" 2>/dev/null || true)
          if [ "$CUR_HASH" != "$ORIGINAL" ] || [ "${GEN_SUM%% *}" != "$PATCHED" ]; then
            PARTIAL_SAFE=0
          fi
        fi
      done < "$MODDIR/files.tsv"
      [ "$TOTAL_F" -gt 0 ] || { ALREADY_ALL=0; PARTIAL_SAFE=0; }
    fi
    if [ "$ALREADY_ALL" = 1 ]; then
      if ! set_gates 1; then
        echo '[features] FAILED: cannot activate suite/fluid gates'
        exit 1
      fi
      echo "[features] OK (mounted=0, already_active=$ALREADY, gates=1/1)"
      exit 0
    fi
    if [ "$ALREADY" -gt 0 ] && [ "$PARTIAL_SAFE" != 1 ]; then
      echo '[features] FAILED: partial/conflicting XML mount detected; refusing to overwrite ORIGINAL baseline hashes'
      exit 1
    fi
    if [ "$ALREADY" = 0 ]; then
      generate_files || { echo "[features] FAILED: ${PATCH_ERROR:-cannot generate XML}"; exit 1; }
    fi
    NEW_MOUNTED=
    rollback_feat() {
      for T in $NEW_MOUNTED; do
        umount "$T" 2>/dev/null || umount -l "$T" 2>/dev/null || true
      done
    }
    ALREADY=0; MOUNTED_CNT=0
    while read -r REL ORIGINAL PATCHED; do
      [ -n "$REL" ] || continue
      CUR_SUM=$(sha256sum "/$REL" 2>/dev/null || true)
      if [ "${CUR_SUM%% *}" = "$PATCHED" ]; then
        ALREADY=$((ALREADY+1))
        continue
      fi
      FILE="$MODDIR/generated/$REL"
      chown 0:0 "$FILE" && chmod 0644 "$FILE" && chcon u:object_r:system_file:s0 "$FILE" || { rollback_feat; echo "[features] FAILED: label $REL"; exit 1; }
      mount -o bind "$FILE" "/$REL" || { rollback_feat; echo "[features] FAILED: bind mount $REL"; exit 1; }
      NEW_MOUNTED="/$REL $NEW_MOUNTED"
      SUM=$(sha256sum "/$REL" 2>/dev/null || true)
      [ "${SUM%% *}" = "$PATCHED" ] || { rollback_feat; echo "[features] FAILED: hash mismatch $REL"; exit 1; }
      MOUNTED_CNT=$((MOUNTED_CNT+1))
    done < "$MODDIR/files.tsv"
    if ! set_gates 1; then
      rollback_feat
      echo '[features] FAILED: cannot activate suite/fluid gates'
      exit 1
    fi
    echo "[features] OK (mounted=$MOUNTED_CNT, already_active=$ALREADY, gates=1/1)"
  ); then
    FEAT_STATUS=OK
    : > "$SUITE_DIR/temp-root-applied"
  else
    FEAT_STATUS=FAILED
    echo 'ABORT: features failed; skipping components/themes and refusing soft reboot.'
    exit 1
  fi
fi

# 2. components
COMP_STATUS=FAILED
if [ -f "$SUITE_DIR/parts/components/disable" ] || [ -f "$SUITE_DIR/parts/components/remove" ]; then
  COMP_STATUS=SKIPPED
  echo '[components] SKIPPED: disabled/removed'
elif [ ! -s "$SUITE_DIR/parts/components/selected.tsv" ]; then
  COMP_STATUS=SKIPPED
  echo '[components] SKIPPED: no missing components selected'
else
  if (
    MODDIR="$SUITE_DIR/parts/components"
    . "$MODDIR/common.sh"
    validate_payloads || { echo '[components] FAILED: payload integrity check failed'; exit 1; }
    if verify_mounts; then
      echo '[components] OK (already mounted; run --verify after soft reboot to confirm PackageManager registration)'
      exit 0
    fi
    STAGE=/mnt/vendor/coloros_components_local
    CREATED_STAGE=0
    cleanup_stage() {
      umount -l "$STAGE" 2>/dev/null || true
      if [ "$CREATED_STAGE" = 1 ]; then
        rmdir "$STAGE" 2>/dev/null || true
      fi
    }
    if [ -L "$STAGE" ]; then
      echo '[components] FAILED: staging path is a symlink'; exit 1
    elif [ -e "$STAGE" ]; then
      [ -d "$STAGE" ] || { echo '[components] FAILED: staging path is not a directory'; exit 1; }
      ! grep -q " $STAGE " /proc/mounts 2>/dev/null || { echo '[components] FAILED: staging path already mounted'; exit 1; }
      [ -z "$(ls -A "$STAGE" 2>/dev/null)" ] || { echo '[components] FAILED: staging directory not empty'; exit 1; }
    else
      mkdir -p "$STAGE" || { echo '[components] FAILED: cannot create staging directory'; exit 1; }
      CREATED_STAGE=1
    fi
    mount -t tmpfs -o mode=0755 tmpfs "$STAGE" || { cleanup_stage; echo '[components] FAILED: cannot mount staging tmpfs'; exit 1; }
    mkdir -p "$STAGE/app" || { cleanup_stage; echo '[components] FAILED: cannot create staging/app'; exit 1; }
    chcon u:object_r:system_file:s0 "$STAGE" "$STAGE/app" || { cleanup_stage; echo '[components] FAILED: cannot label staging'; exit 1; }
    while read -r PKG VER HASH REL EXTRA; do
      [ -n "$PKG" ] || continue
      SOURCE="$MODDIR/system/product/app/$PKG"
      [ -d "$SOURCE" ] || SOURCE="$MODDIR/product/app/$PKG"
      cp -R "$SOURCE" "$STAGE/app/$PKG" || { cleanup_stage; echo "[components] FAILED: cannot stage $PKG"; exit 1; }
    done < "$MODDIR/selected.tsv"
    chown -R 0:0 "$STAGE/app" && chmod -R u=rwX,go=rX "$STAGE/app" && chcon -R u:object_r:system_file:s0 "$STAGE/app" || {
      cleanup_stage; echo '[components] FAILED: cannot set permissions/context'; exit 1
    }
    TARGET=$(readlink -f /product/app)
    [ -d "$TARGET" ] || { cleanup_stage; echo '[components] FAILED: /product/app unavailable'; exit 1; }
    mount -t overlay -o "lowerdir=$STAGE/app:$TARGET" KSU "$TARGET" || { cleanup_stage; echo '[components] FAILED: overlayfs mount failed'; exit 1; }
    if ! verify_mounts; then
      umount "$TARGET" 2>/dev/null || umount -l "$TARGET" 2>/dev/null || true
      cleanup_stage
      echo '[components] FAILED: mounted APK hash mismatch'
      exit 1
    fi
    cleanup_stage
    echo '[components] OK (overlay mounted; run --verify after soft reboot to confirm PackageManager registration)'
  ); then
    COMP_STATUS=OK
  else
    COMP_STATUS=FAILED
  fi
fi

# 3. themes
THEME_STATUS=FAILED
if [ -f "$SUITE_DIR/parts/themes/disable" ] || [ -f "$SUITE_DIR/parts/themes/remove" ]; then
  THEME_STATUS=SKIPPED
  echo '[themes] SKIPPED: disabled/removed'
else
  if (
    MODDIR="$SUITE_DIR/parts/themes"
    . "$MODDIR/common.sh"
    if [ -f "$MODDIR/generated/inspiration_theme_templates.json" ] && cmp -s "$MODDIR/generated/inspiration_theme_templates.json" "$THEME_TARGET/inspiration_theme_templates.json"; then
      echo '[themes] OK (already mounted)'
      exit 0
    fi
    if ! prepare_themes; then
      echo '[themes] SKIPPED: original native resources kept'
      exit 3
    fi
    if mount -o bind "$MODDIR/generated" "$THEME_TARGET" && cmp -s "$MODDIR/generated/inspiration_theme_templates.json" "$THEME_TARGET/inspiration_theme_templates.json"; then
      echo '[themes] OK (bind mounted)'
      exit 0
    fi
    echo '[themes] FAILED: bind mount failed'
    exit 1
  ); then
    THEME_STATUS=OK
  else
    T_RC=$?
    [ "$T_RC" = 3 ] && THEME_STATUS=SKIPPED || THEME_STATUS=FAILED
  fi
fi

echo "SUMMARY: features=$FEAT_STATUS components=$COMP_STATUS themes=$THEME_STATUS suite_gate=$(getprop sys.coloros_native_suite 2>/dev/null || echo 0) fluid_gate=$(getprop sys.coloros_fluid_fix 2>/dev/null || echo 0) ns_warn=$NS_WARN"
if [ "$FEAT_STATUS" = FAILED ] || [ "$COMP_STATUS" = FAILED ] || [ "$THEME_STATUS" = FAILED ]; then
  echo 'One or more active parts failed. Check the messages above before soft rebooting.'
  exit 1
fi
if [ "$DO_SOFT_REBOOT" = 1 ]; then
  if [ "$FEAT_STATUS" != OK ]; then
    echo 'Refusing --soft-reboot because features is not OK.'
    exit 1
  fi
  if [ "$NS_WARN" != 0 ]; then
    echo 'Refusing --soft-reboot because zygote/system_server mount namespace differs from PID 1.'
    exit 1
  fi
  echo 'Triggering soft reboot (setprop ctl.restart zygote)...'
  echo 'After system UI comes back, run: sh "'"$SCRIPT_PATH"'" --verify'
  setprop ctl.restart zygote
  exit $?
fi
echo 'Mounts are ready in PID 1 namespace.'
echo 'Next: trigger soft reboot in your temp-root tool (or re-run with --soft-reboot), then run --verify to confirm PackageManager registration.'
''',
    'SOURCES.txt': '''OEM packages: user-supplied ColorOS application extension v1.1, original signatures unchanged.
https://github.com/CiZhanYue/magisk-ColorOSCommonFeatureSupplements
Standalone mount mechanism: https://github.com/backslashxx/mountify/tree/standalone-script (Unlicense, included).
Zygisk and LSPosed frameworks are NOT bundled in this suite; install a compatible framework from its official upstream release.
''',
}


def write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf8', newline='\n')


def ignore_runtime_files(_directory: str, names: list[str]) -> set[str]:
    return {n for n in names if n in FORBIDDEN_BASENAMES or n in {'generated', '__pycache__'}}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_apk_manifest_fields(apk_path: Path) -> dict:
    with zipfile.ZipFile(apk_path) as zf:
        data = zf.read('AndroidManifest.xml')
    pos = 8
    strings: list[str] = []
    info: dict = {}
    while pos + 8 <= len(data):
        ctype, _hdr_sz, csz = struct.unpack_from('<HHI', data, pos)
        if ctype == 0x0001:
            scnt, _style_cnt, flags, str_start, _style_start = struct.unpack_from('<IIIII', data, pos + 8)
            is_utf8 = bool(flags & (1 << 8))
            offsets = struct.unpack_from(f'<{scnt}I', data, pos + 28)
            base = pos + str_start
            for off in offsets:
                p = base + off
                if is_utf8:
                    b = data[p]; p += 1
                    if b & 0x80:
                        p += 1
                    b = data[p]; p += 1
                    if b & 0x80:
                        slen = ((b & 0x7f) << 8) | data[p]; p += 1
                    else:
                        slen = b
                    strings.append(data[p:p + slen].decode('utf-8', 'replace'))
                else:
                    slen = struct.unpack_from('<H', data, p)[0]; p += 2
                    strings.append(data[p:p + slen * 2].decode('utf-16le', 'replace'))
        elif ctype == 0x0102:
            _ns, name_idx = struct.unpack_from('<ii', data, pos + 16)
            attr_start, attr_size, attr_cnt = struct.unpack_from('<HHH', data, pos + 24)
            tag = strings[name_idx] if 0 <= name_idx < len(strings) else ''
            if tag in ('manifest', 'uses-sdk'):
                ap = pos + 16 + attr_start
                for _ in range(attr_cnt):
                    _ans, aname, _araw, _asz, _ares, atype, adata = struct.unpack_from('<iiiHBBI', data, ap)
                    ap += attr_size
                    k = strings[aname] if 0 <= aname < len(strings) else ''
                    if atype == 0x03 and 0 <= adata < len(strings):
                        v = strings[adata]
                    elif atype in (0x10, 0x11):
                        v = adata
                    else:
                        continue
                    if tag == 'manifest' and k in ('package', 'versionCode', 'versionName'):
                        info[k] = v
                    elif tag == 'uses-sdk' and k in ('minSdkVersion', 'targetSdkVersion'):
                        info[k] = v
        pos += csz if csz > 0 else 8
    return info


def extract_v3_signer_cert_sha256(apk_path: Path) -> list[str]:
    blob = apk_path.read_bytes()
    eocd = blob.rfind(b'PK\x05\x06')
    if eocd < 0 or eocd + 22 > len(blob):
        raise RuntimeError(f'Invalid ZIP EOCD in {apk_path}')
    cd_offset = struct.unpack_from('<I', blob, eocd + 16)[0]
    if cd_offset < 32 or blob[cd_offset - 16:cd_offset] != b'APK Sig Block 42':
        raise RuntimeError(f'Missing APK Signing Block v3 in {apk_path}')
    block_size_footer = struct.unpack_from('<Q', blob, cd_offset - 24)[0]
    block_start = cd_offset - block_size_footer - 8
    if block_start < 0:
        raise RuntimeError(f'Corrupt APK Signing Block size in {apk_path}')
    block_size_header = struct.unpack_from('<Q', blob, block_start)[0]
    if block_size_header != block_size_footer:
        raise RuntimeError(f'Mismatched APK Signing Block sizes in {apk_path}')
    p = block_start + 8
    end = cd_offset - 24
    certs: list[str] = []
    while p + 12 <= end:
        pair_len = struct.unpack_from('<Q', blob, p)[0]
        p += 8
        pair_id = struct.unpack_from('<I', blob, p)[0]
        val = blob[p + 4:p + pair_len]
        p += pair_len
        if pair_id == 0xf05368c0:  # Require APK Signature Scheme v3 specifically
            signers_len = struct.unpack_from('<I', val, 0)[0]
            sp = 4
            s_end = 4 + signers_len
            while sp + 4 <= s_end:
                signer_len = struct.unpack_from('<I', val, sp)[0]
                signer = val[sp + 4:sp + 4 + signer_len]
                sp += 4 + signer_len
                sd_len = struct.unpack_from('<I', signer, 0)[0]
                sd = signer[4:4 + sd_len]
                digests_len = struct.unpack_from('<I', sd, 0)[0]
                cp = 4 + digests_len
                certs_len = struct.unpack_from('<I', sd, cp)[0]
                cp += 4
                c_end = cp + certs_len
                if cp + 4 <= c_end:
                    c0_len = struct.unpack_from('<I', sd, cp)[0]
                    c0 = sd[cp + 4:cp + 4 + c0_len]
                    certs.append(hashlib.sha256(c0).hexdigest().lower())
    return certs


def verify_hook_apk(
    apk_path: Path,
    expected_pkg: str,
    expected_vcode: int,
    expected_min_sdk: int,
    expected_cert_sha256: str | None = None,
    expected_apk_sha256: str | None = None,
) -> None:
    if not apk_path.is_file():
        raise RuntimeError(f'Missing Hook APK payload: {apk_path}')
    if expected_apk_sha256 is not None:
        actual_apk = sha256_file(apk_path)
        if actual_apk != expected_apk_sha256:
            raise RuntimeError(f'{apk_path.name}: APK SHA-256 mismatch {actual_apk} != {expected_apk_sha256}')
    info = parse_apk_manifest_fields(apk_path)
    if info.get('package') != expected_pkg:
        raise RuntimeError(f'{apk_path.name}: unexpected package {info.get("package")!r} != {expected_pkg!r}')
    if info.get('versionCode') != expected_vcode:
        raise RuntimeError(f'{apk_path.name}: unexpected versionCode {info.get("versionCode")!r} != {expected_vcode!r}')
    if info.get('minSdkVersion') != expected_min_sdk:
        raise RuntimeError(f'{apk_path.name}: unexpected minSdkVersion {info.get("minSdkVersion")!r} != {expected_min_sdk!r}')
    if expected_cert_sha256 is not None:
        certs = extract_v3_signer_cert_sha256(apk_path)
        if not certs or any(c != expected_cert_sha256 for c in certs):
            raise RuntimeError(f'{apk_path.name}: v3 signer cert mismatch {certs} != {expected_cert_sha256}')


def verify_component_manifests(comp_dir: Path) -> None:
    apks_tsv = comp_dir / 'apks.tsv'
    libs_tsv = comp_dir / 'native-libs.tsv'
    for manifest in (apks_tsv, libs_tsv):
        if not manifest.is_file():
            raise RuntimeError(f'Missing component manifest: {manifest}')
    for line in apks_tsv.read_text(encoding='utf8').splitlines():
        if not line.strip():
            continue
        parts = line.split('\t')
        if len(parts) != 4:
            raise RuntimeError(f'Malformed apks.tsv line: {line}')
        pkg, _ver, expected_hash, rel = parts
        if rel != f'system/product/app/{pkg}/{pkg}.apk':
            raise RuntimeError(f'Unexpected APK relative path in apks.tsv: {rel}')
        target = comp_dir / rel
        if not target.is_file():
            raise RuntimeError(f'Missing component APK payload: parts/components/{rel}')
        actual = sha256_file(target)
        if actual != expected_hash:
            raise RuntimeError(f'Hash mismatch for component APK: parts/components/{rel}')
    comp_root = comp_dir.resolve()
    for line in libs_tsv.read_text(encoding='utf8').splitlines():
        if not line.strip():
            continue
        parts = line.split('\t')
        if len(parts) != 3:
            raise RuntimeError(f'Malformed native-libs.tsv line: {line}')
        pkg, expected_hash, rel = parts
        expected_prefix = f'system/product/app/{pkg}/lib/'
        if not rel.startswith(expected_prefix) or '..' in Path(rel).parts or '\\' in rel:
            raise RuntimeError(f'Unexpected native lib relative path in native-libs.tsv: {rel}')
        target = (comp_dir / rel).resolve()
        if not target.is_relative_to(comp_root) or not target.is_file():
            raise RuntimeError(f'Missing component native lib payload: parts/components/{rel}')
        actual = sha256_file(target)
        if actual != expected_hash:
            raise RuntimeError(f'Hash mismatch for component native lib: parts/components/{rel}')


def verify_theme_manifest(theme_dir: Path) -> None:
    manifest = theme_dir / 'payloads.sha256'
    if not manifest.is_file():
        raise RuntimeError(f'Missing theme manifest: {manifest}')
    theme_root = theme_dir.resolve()
    entries = 0
    for line in manifest.read_text(encoding='utf8').splitlines():
        if not line.strip():
            continue
        parts = line.split(None, 1)
        if len(parts) != 2:
            raise RuntimeError(f'Malformed theme payloads.sha256 line: {line}')
        expected_hash, rel = parts[0], parts[1].strip()
        if '..' in Path(rel).parts or '\\' in rel or rel.startswith('/'):
            raise RuntimeError(f'Unsafe theme payload path: {rel}')
        target = (theme_dir / rel).resolve()
        if not target.is_relative_to(theme_root) or not target.is_file():
            raise RuntimeError(f'Missing theme payload: parts/themes/{rel}')
        actual = sha256_file(target)
        if actual != expected_hash:
            raise RuntimeError(f'Hash mismatch for theme payload: parts/themes/{rel}')
        entries += 1
    if entries == 0:
        raise RuntimeError('Theme payloads.sha256 is empty')


def check_stage_tree(root: Path, require_binaries: bool) -> list[Path]:
    files = sorted(f for f in root.rglob('*') if f.is_file() and f != root / 'payloads.sha256')
    rels = [f.relative_to(root).as_posix() for f in files]
    for rel, f in zip(rels, files):
        if rel in FORBIDDEN_ENTRIES or any(rel.startswith(p) for p in FORBIDDEN_PREFIXES):
            raise RuntimeError(f'Forbidden entry in suite staging: {rel}')
        if f.suffix.lower() == '.zip':
            raise RuntimeError(f'Nested archive is forbidden in suite staging: {rel}')
        if f.name in FORBIDDEN_BASENAMES:
            raise RuntimeError(f'Runtime artifact leaked into suite staging: {rel}')
        if f.suffix in LF_ONLY_SUFFIXES or f.name in LF_ONLY_NAMES:
            if b'\r' in f.read_bytes():
                raise RuntimeError(f'CRLF detected in runtime text file: {rel}')
    if require_binaries:
        expected = {
            'payload/native-repairs.apk',
            'payload/fluid-cloud-fix.apk',
            'parts/themes/theme-helper.dex',
            'parts/themes/payloads.sha256',
            'soft-reboot-apply.sh',
        }
        missing = sorted(expected - set(rels))
        if missing:
            raise RuntimeError(f'Missing required binary/manifest inputs: {", ".join(missing)}')
        verify_hook_apk(root / 'payload/native-repairs.apk', 'cn.local.plt120.recentsfix', 4, 35)
        verify_hook_apk(
            root / 'payload/fluid-cloud-fix.apk',
            'cn.local.coloros.fluidcloudfix',
            1,
            35,
            EXPECTED_FLUID_CERT_SHA256,
            EXPECTED_FLUID_APK_SHA256,
        )
        verify_component_manifests(root / 'parts/components')
        verify_theme_manifest(root / 'parts/themes')
    return files


def sync_snapshot() -> None:
    """Sync tracked text scripts/metadata snapshot under work/coloros_native_suite without binary payloads."""
    shutil.copy2(SRC / 'patch_features.awk', SRC / 'features/patch_features.awk')
    if SNAPSHOT.exists():
        shutil.rmtree(SNAPSHOT)
    SNAPSHOT.mkdir(parents=True, exist_ok=True)
    for rel_src, name in [('features', 'features'), ('components', 'components'), ('themes', 'themes')]:
        src_dir = SRC / rel_src
        dst_dir = SNAPSHOT / 'parts' / name
        dst_dir.mkdir(parents=True, exist_ok=True)
        for item in sorted(src_dir.iterdir()):
            if item.is_file() and item.name not in {'provenance.json', 'payloads.sha256', 'theme-helper.dex'} and item.name not in FORBIDDEN_BASENAMES:
                shutil.copy2(item, dst_dir / item.name)
    for rel, text in TOP_FILES.items():
        write_lf(SNAPSHOT / rel, text)
    check_stage_tree(SNAPSHOT, require_binaries=False)
    print(f'Synced clean script snapshot to {SNAPSHOT}')


def build_suite(
    src_dir: Path = SRC,
    out_dir: Path = OUT,
    repair_apk: Path = ROOT / 'outputs/hooks/ColorOS_RecentsRepair_0.4.apk',
    fluid_apk: Path = ROOT / 'outputs/hooks/ColorOS_FluidCloudFix_1.0.apk',
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    stage_dir = out_dir / '_staging_suite'
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    stage_dir.mkdir(parents=True, exist_ok=True)
    try:
        for source, name in [('features', 'features'), ('components', 'components'), ('themes', 'themes')]:
            shutil.copytree(src_dir / source, stage_dir / 'parts' / name, ignore=ignore_runtime_files)
        shutil.copy2(src_dir / 'patch_features.awk', stage_dir / 'parts/features/patch_features.awk')
        if not repair_apk.is_file():
            raise FileNotFoundError(f'Repair APK not found: {repair_apk}')
        if not fluid_apk.is_file():
            raise FileNotFoundError(f'Fluid Cloud Fix APK not found: {fluid_apk}')
        (stage_dir / 'payload').mkdir(exist_ok=True)
        shutil.copy2(repair_apk, stage_dir / 'payload/native-repairs.apk')
        shutil.copy2(fluid_apk, stage_dir / 'payload/fluid-cloud-fix.apk')
        for rel, text in TOP_FILES.items():
            write_lf(stage_dir / rel, text)
        shutil.copy2(ROOT / 'docs/模块说明.txt', stage_dir / 'README.txt')
        shutil.copy2(ROOT / 'docs/发布说明.md', stage_dir / '发布说明.md')

        files = check_stage_tree(stage_dir, require_binaries=True)
        manifest = [
            sha256_file(f) + '  ' + f.relative_to(stage_dir).as_posix()
            for f in files
        ]
        write_lf(stage_dir / 'payloads.sha256', '\n'.join(manifest) + '\n')

        artifact = out_dir / ARTIFACT_NAME
        all_files = sorted(f for f in stage_dir.rglob('*') if f.is_file())
        with zipfile.ZipFile(artifact, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for f in all_files:
                rel = f.relative_to(stage_dir).as_posix()
                info = zipfile.ZipInfo(rel, (2026, 12, 11, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = (0o100755 if f.suffix == '.sh' else 0o100644) << 16
                z.writestr(info, f.read_bytes())

        with zipfile.ZipFile(artifact) as z:
            assert z.testzip() is None
            names = set(z.namelist())
            for bad in FORBIDDEN_ENTRIES:
                assert bad not in names, f'Forbidden entry found in zip: {bad}'
            for n in names:
                assert not any(n.startswith(p) for p in FORBIDDEN_PREFIXES), f'Forbidden prefix in zip: {n}'
                assert not n.lower().endswith('.zip'), f'Nested archive in zip: {n}'

        digest = sha256_file(artifact)
        write_lf(artifact.with_suffix('.zip.sha256'), digest + '  ' + artifact.name + '\n')
        report = {
            'file': str(artifact),
            'version': VERSION,
            'bytes': artifact.stat().st_size,
            'sha256': digest,
            'files': len(all_files),
            'bundled_frameworks': [],
            'hook_apks': [
                {'file': 'payload/native-repairs.apk', 'sha256': sha256_file(repair_apk)},
                {'file': 'payload/fluid-cloud-fix.apk', 'sha256': sha256_file(fluid_apk), 'cert_sha256': EXPECTED_FLUID_CERT_SHA256},
            ],
        }
        write_lf(out_dir / 'build-report.json', json.dumps(report, ensure_ascii=False, indent=2) + '\n')
        return report
    finally:
        if stage_dir.exists():
            shutil.rmtree(stage_dir)


def main() -> int:
    parser = argparse.ArgumentParser(description='Build ColorOS NativeSuite zip or sync script snapshot.')
    parser.add_argument('--sync-snapshot', action='store_true', help='Only sync work/coloros_native_suite script snapshot.')
    args = parser.parse_args()
    if args.sync_snapshot:
        sync_snapshot()
        return 0
    report = build_suite()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
