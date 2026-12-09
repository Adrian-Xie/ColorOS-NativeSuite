#!/system/bin/sh
SUITE_DIR=${0%/*}
GATE=$(getprop sys.coloros_native_suite 2>/dev/null || echo 0)
if [ "$GATE" != 1 ] \
  && [ ! -e "$SUITE_DIR/disable" ] && [ ! -e "$SUITE_DIR/remove" ] \
  && [ ! -f "$SUITE_DIR/parts/features/disable" ] && [ ! -f "$SUITE_DIR/parts/features/remove" ] \
  && [ ! -f "$SUITE_DIR/parts/features/pending_boot" ]; then
 echo '=== Startup mount not detected (Temp Root mode): auto-applying mounts ==='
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
if [ "$GATE" = 1 ] && [ -f "$SUITE_DIR/temp-root-applied" ]; then
 sh "$SUITE_DIR/soft-reboot-apply.sh" --verify || VERIFY_RC=$?
 echo '---'
fi
for P in features components themes; do
 echo "[$P]"
 sh "$SUITE_DIR/parts/$P/action.sh"
done
echo '[Hook]'
printf 'GATE sys.coloros_native_suite=%s\n' "$(getprop sys.coloros_native_suite 0)"
printf 'APK: '; pm path cn.local.plt120.recentsfix 2>/dev/null || echo 'not installed'
echo 'Note: Enable "ColorOS 堆叠稳定修复" manually in LSPosed for com.android.launcher only.'
[ -s "$SUITE_DIR/status.txt" ] && cat "$SUITE_DIR/status.txt"
echo '[OEM fluid capability]'
content call --uri content://com.oplus.pantanal.ums.IntentProvider --method isFluidCloudSupport 2>&1
echo '[OEM companion components]'
for PKG in com.heytap.speechassist com.oplus.pantanal.ums com.oplus.metis com.coloros.sceneservice com.coloros.colordirectservice com.coloros.directui; do
 printf '%s: ' "$PKG"; pm path "$PKG" 2>/dev/null
done
exit "$VERIFY_RC"
