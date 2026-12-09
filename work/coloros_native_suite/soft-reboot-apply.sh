#!/system/bin/sh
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
      echo '  (default)      Mount features/components/themes in PID 1 mount namespace and enable Hook gate.'
      echo '  --soft-reboot  Same as default, then run "setprop ctl.restart zygote" if features succeeded.'
      echo '  --verify       Verify active mounts, Hook gate and PackageManager component registration.'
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

set_gate() {
  VAL=$1
  if [ -n "$RESETPROP_BIN" ]; then
    "$RESETPROP_BIN" -n sys.coloros_native_suite "$VAL" >/dev/null 2>&1 || return 1
  else
    setprop sys.coloros_native_suite "$VAL" >/dev/null 2>&1 || return 1
  fi
  [ "$(getprop sys.coloros_native_suite 2>/dev/null)" = "$VAL" ]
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
  elif [ ! -s "$SUITE_DIR/parts/features/files.tsv" ]; then
    echo '[features] FAILED: files.tsv missing or empty'
    V_FAIL=1
  else
    F_OK=1
    while read -r REL ORIGINAL PATCHED; do
      [ -n "$REL" ] || continue
      SUM=$(sha256sum "/$REL" 2>/dev/null || true)
      if [ "${SUM%% *}" != "$PATCHED" ]; then
        echo "[features] FAILED: /$REL hash mismatch (mount not visible)"
        F_OK=0
      fi
    done < "$SUITE_DIR/parts/features/files.tsv"
    GATE=$(getprop sys.coloros_native_suite 2>/dev/null || echo 0)
    if [ "$F_OK" = 1 ] && [ "$GATE" = 1 ]; then
      echo '[features] OK (XML mounts verified, gate=1)'
    else
      echo "[features] FAILED (mounts_ok=$F_OK, gate=$GATE)"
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

  # 4. Hook APK
  APK_PATH=$(pm path cn.local.plt120.recentsfix 2>/dev/null || true)
  if [ -n "$APK_PATH" ]; then
    echo "[Hook] APK installed ($APK_PATH); ensure enabled for com.android.launcher in LSPosed"
  else
    echo '[Hook] FAILED: cn.local.plt120.recentsfix is not installed'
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
  set_gate 0 || true
  FEAT_STATUS=SKIPPED
  echo '[features] SKIPPED: disabled/removed'
else
  if (
    MODDIR="$SUITE_DIR/parts/features"
    . "$MODDIR/common.sh"
    ALREADY_ALL=0
    ALREADY=0
    PARTIAL_SAFE=0
    if [ -s "$MODDIR/files.tsv" ]; then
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
      if ! set_gate 1; then
        echo '[features] FAILED: cannot activate sys.coloros_native_suite=1'
        exit 1
      fi
      echo "[features] OK (mounted=0, already_active=$ALREADY, gate=1)"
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
    if ! set_gate 1; then
      rollback_feat
      echo '[features] FAILED: cannot activate sys.coloros_native_suite=1'
      exit 1
    fi
    echo "[features] OK (mounted=$MOUNTED_CNT, already_active=$ALREADY, gate=1)"
  ); then
    FEAT_STATUS=OK
    : > "$SUITE_DIR/temp-root-applied"
  else
    FEAT_STATUS=FAILED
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

echo "SUMMARY: features=$FEAT_STATUS components=$COMP_STATUS themes=$THEME_STATUS gate=$(getprop sys.coloros_native_suite 2>/dev/null || echo 0) ns_warn=$NS_WARN"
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
