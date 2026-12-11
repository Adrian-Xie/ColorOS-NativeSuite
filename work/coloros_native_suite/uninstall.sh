#!/system/bin/sh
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
