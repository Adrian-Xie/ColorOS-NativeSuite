"""One flashable suite: device-local XML, OEM packages and native repair APK (no bundled frameworks)."""
from pathlib import Path
import argparse, hashlib, json, shutil, sys, zipfile

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'work/public_v2'
SNAPSHOT = ROOT / 'work/coloros_native_suite'
OUT = ROOT / 'outputs/integrated'
VERSION = '2.4'
VERSION_CODE = '20400'
ARTIFACT_NAME = f'ColorOS_NativeSuite_{VERSION}.zip'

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
    'selected.tsv',
    'selection.txt',
    'status.txt',
    'mount-errors.txt',
    'prepare-log.txt',
    'wallpapers-apk.txt',
    'hook-install.txt',
    'hook-setup.txt',
    'hook-setup.log',
    'hook-uninstall.txt',
    'framework_first_install',
    'files.tsv',
    'skipped.txt',
}
LF_ONLY_SUFFIXES = {'.sh', '.awk', '.tsv', '.prop', '.sha256'}
LF_ONLY_NAMES = {'module.prop', 'xposed_init', 'payloads.sha256'}

TOP_FILES = {
    'module.prop': f'''id=plt120_selective_features
name=ColorOS 原生功能整合补全（正式版）
version={VERSION}
versionCode={VERSION_CODE}
author=Local customization; OEM APKs from user-supplied extension
description=原厂流体云配套、堆叠后台、桌面卡片、主题资源与堆叠稳定修复。面向 ColorOS 15+，无固定机型/版本上限，无元模块依赖。不再内置 Zygisk/LSPosed，需自备兼容框架并手动在 LSPosed 勾选系统桌面。
''',
    'skip_mount': '',
    'skip_mountify': '',
    'customize.sh': r'''#!/system/bin/sh
[ "${BOOTMODE:-}" = true ] || abort 'Install from the running root manager.'
SUITE_DIR=$MODPATH
ui_print 'ColorOS native suite: OEM APKs + device-local configuration + native-view repair Hook.'
ui_print 'Bundled Zygisk/LSPosed frameworks and DB auto-setup are removed.'
ui_print 'The rejected volume resize and control-panel Hook are removed. Control-center secondary panels remain unimplemented.'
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
for F in customize.sh post-fs-data.sh service.sh action.sh uninstall.sh; do set_perm "$SUITE_DIR/$F" 0 0 0755; done
for P in features components themes; do
 for F in common.sh post-fs-data.sh service.sh action.sh; do set_perm "$SUITE_DIR/parts/$P/$F" 0 0 0755; done
done
# Native PackageManager performs the signature/version checks. No permission/privacy auto-acceptance.
# PackageManager cannot read /data/adb. Give it a separately labeled temporary copy.
APK_STAGE=/data/local/tmp/coloros-native-suite-install-$$.apk
cp "$SUITE_DIR/payload/native-repairs.apk" "$APK_STAGE" || abort 'Cannot stage repair APK.'
chmod 0644 "$APK_STAGE"
chcon u:object_r:shell_data_file:s0 "$APK_STAGE" || { rm -f "$APK_STAGE"; abort 'Cannot label repair APK.'; }
# cmd package forwards stdout to system_server: keep its descriptor a pipe rather
# than a root-private /data/adb log file, which SELinux denies to system_server.
INSTALL_RESULT=$(pm install -r --user 0 "$APK_STAGE" 2>&1)
INSTALL_CODE=$?
printf '%s\n' "$INSTALL_RESULT" > "$SUITE_DIR/hook-install.txt"
rm -f "$APK_STAGE"
[ "$INSTALL_CODE" = 0 ] || { cat "$SUITE_DIR/hook-install.txt"; abort 'Repair APK install failed.'; }
grep -q Success "$SUITE_DIR/hook-install.txt" || abort 'Repair APK installation was not confirmed.'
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
ui_print 'Installation complete. Reboot manually to apply.'
ui_print 'Enable "ColorOS 堆叠稳定修复" in your LSPosed Manager with scope ONLY set to com.android.launcher, then reboot.'
ui_print 'OEM account login, permissions, weather city and real-order cloud eligibility still require the owner.'
''',
    'post-fs-data.sh': r'''#!/system/bin/sh
SUITE_DIR=${0%/*}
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
''',
    'uninstall.sh': r'''#!/system/bin/sh
SUITE_DIR=${0%/*}
setprop sys.coloros_native_suite 0
# Frameworks are user-managed; never touch them.
if pm path cn.local.plt120.recentsfix >/dev/null 2>&1; then
 UNINSTALL_OUT=$(pm uninstall --user 0 cn.local.plt120.recentsfix 2>&1)
 UNINSTALL_RC=$?
 printf 'rc=%s %s\n' "$UNINSTALL_RC" "$UNINSTALL_OUT" > "$SUITE_DIR/hook-uninstall.txt" 2>/dev/null || true
fi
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
        expected = {'payload/native-repairs.apk', 'parts/themes/theme-helper.dex', 'parts/themes/payloads.sha256'}
        missing = sorted(expected - set(rels))
        if missing:
            raise RuntimeError(f'Missing required binary/manifest inputs: {", ".join(missing)}')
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
        (stage_dir / 'payload').mkdir(exist_ok=True)
        shutil.copy2(repair_apk, stage_dir / 'payload/native-repairs.apk')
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
                info = zipfile.ZipInfo(rel, (2026, 12, 9, 0, 0, 0))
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
