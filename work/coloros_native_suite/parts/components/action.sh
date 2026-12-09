#!/system/bin/sh
MODDIR=${0%/*}
[ ! -f "$MODDIR/disable" ] || echo 'FLAG: disabled (remove parts/components/disable and pending_boot after fixing the cause)'
[ ! -f "$MODDIR/pending_boot" ] || echo 'FLAG: pending_boot'
[ -f "$MODDIR/status.txt" ] && cat "$MODDIR/status.txt" || echo 'No status recorded yet.'
