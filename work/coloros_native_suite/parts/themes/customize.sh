#!/system/bin/sh
MODDIR=$MODPATH
APK=$(pm path com.oplus.wallpapers 2>/dev/null || true)
APK=${APK#package:}
case "$APK" in
  '')
    ui_print 'OEM template resources skipped: native wallpaper/theme editor not resolved.'
    echo 'SKIPPED: native wallpaper/theme editor not resolved.' > "$MODDIR/status.txt"
    : > "$MODDIR/disable"; exit 0 ;;
  *'
'*)
    ui_print 'OEM template resources skipped: split APK wallpaper editor is not supported.'
    echo 'SKIPPED: split APK wallpaper editor is not supported.' > "$MODDIR/status.txt"
    : > "$MODDIR/disable"; exit 0 ;;
esac
printf '%s\n' "$APK" > "$MODDIR/wallpapers-apk.txt"
. "$MODDIR/common.sh"
for PKG in com.oplus.keyguard.clock.base com.oplus.keyguard.clock.magazine com.oplus.keyguard.clock.gallery com.oplus.keyguard.clock.graffiti; do
 pm path "$PKG" >/dev/null 2>&1 || {
  ui_print "OEM theme resources skipped: missing native clock $PKG"
  printf 'SKIPPED: missing native clock %s\n' "$PKG" > "$MODDIR/status.txt"
  : > "$MODDIR/disable"; exit 0
 }
done
if prepare_themes > "$MODDIR/prepare-log.txt" 2>&1; then
 ui_print 'Additional OEM inspiration template resources prepared for native editor.'
else
 ui_print 'OEM template resources incompatible; see parts/themes/prepare-log.txt. Other suite features remain available.'
 cp "$MODDIR/prepare-log.txt" "$MODDIR/status.txt" 2>/dev/null || echo 'SKIPPED: OEM template resources incompatible.' > "$MODDIR/status.txt"
 : > "$MODDIR/disable"
fi
