#!/system/bin/sh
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
