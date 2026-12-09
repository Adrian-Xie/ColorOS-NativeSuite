#!/system/bin/sh
SUITE_DIR=${0%/*}
rm -f "$SUITE_DIR/temp-root-applied"
[ ! -e "$SUITE_DIR/disable" ] && [ ! -e "$SUITE_DIR/remove" ] || exit 0
: > "$SUITE_DIR/status.txt"
for P in features components themes; do
 sh "$SUITE_DIR/parts/$P/post-fs-data.sh" || echo "FAILED: $P; see parts/$P/status.txt" >> "$SUITE_DIR/status.txt"
done
