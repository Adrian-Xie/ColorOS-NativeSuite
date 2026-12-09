#!/system/bin/sh
SUITE_DIR=${0%/*}
setprop sys.coloros_native_suite 0
# Frameworks are user-managed; never touch them.
if pm path cn.local.plt120.recentsfix >/dev/null 2>&1; then
 UNINSTALL_OUT=$(pm uninstall --user 0 cn.local.plt120.recentsfix 2>&1)
 UNINSTALL_RC=$?
 printf 'rc=%s %s\n' "$UNINSTALL_RC" "$UNINSTALL_OUT" > "$SUITE_DIR/hook-uninstall.txt" 2>/dev/null || true
fi
