#!/system/bin/sh
MODDIR=${0%/*}
[ ! -f "$MODDIR/disable" ] || echo 'FLAG: disabled (remove parts/features/disable and pending_boot after fixing the cause)'
[ ! -f "$MODDIR/pending_boot" ] || echo 'FLAG: pending_boot'
[ ! -f "$MODDIR/pending_migrate" ] || echo 'FLAG: pending_migrate (tap Action or reboot to migrate XML mounts)'
printf 'GATE sys.coloros_native_suite=%s\n' "$(getprop sys.coloros_native_suite 0)"
printf 'GATE sys.coloros_fluid_fix=%s\n' "$(getprop sys.coloros_fluid_fix 0)"
[ -f "$MODDIR/status.txt" ] && cat "$MODDIR/status.txt" || echo 'No status recorded yet.'
