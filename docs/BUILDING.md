# 源码构建说明

本仓库保留原开发工程的 `work/` 相对布局。只提供可审阅的自写代码和脚本、来源与哈希清单；不包含设备导出内容或二进制依赖。源码快照不能直接作为模块 ZIP 使用。

## 工具链

原构建脚本使用 Windows、Python 3.10+、JDK、Android SDK Build Tools 35.0.0、Android API 35 的 android.jar，以及传统 Xposed API 82。自行按官方渠道准备，放入：

```text
work/v2_research/toolchain/
  jdk/.../bin/java.exe
  build-tools-35.0.0/.../aapt2.exe
  platforms-android-35/.../android.jar
  xposed-api82.jar
```

脚本采用该 Windows 工具链布局，未承诺跨平台构建。

## 编译自写部分

若仅基于 2.3 发布包升级脚本（复用已核验的原签名 `ColorOS_RecentsRepair_0.4.apk` 与 `theme-helper.dex`），可直接从既有发布包恢复这两项文件，无需重新签名（也可避免 2.3 老用户覆盖安装时签名冲突）。

如需自行重新编译，使用自己的签名证书并设置 `COLOROS_KEYSTORE`、`COLOROS_KEYSTORE_PASSWORD`、`COLOROS_KEY_ALIAS`（默认 `coloros-native-suite`）。私钥和口令不得提交仓库。

```text
python work/build_public_hooks.py recents_repair
python work/build_theme_helper.py
```

输出分别为 `outputs/hooks/ColorOS_RecentsRepair_0.4.apk` 与 `work/suite_research/theme-helper/classes.dex`。自签名 APK 不能直接覆盖发布者不同证书的同包名 APK；先卸载旧版或按 Android 签名规则处理。

## 准备原厂输入

构建者自行提供匹配来源清单的文件；仓库不自动下载或授权再分发这些第三方组件。**2.4 起不再内置 Zygisk Next / LSPosed ZIP，也不再包含 `scope-helper.dex`。**

- `work/public_v2/components/system/product/app/`：按 `apks.tsv`、`native-libs.tsv` 中的相对路径准备原签名 APK 和库（路径相对于 `components/`）。来源及哈希见 `components/provenance.json`。来源应用扩展为上游 v1.1，主功能仓库版本与扩展版本分别计数。
- `work/oem_theme_payload/`：主题构建器的输入目录。在其中放入 `assets/`、`groups.json` 与 `source-manifest.json`。两个 JSON 的参考副本位于 `work/public_v2/themes/payload/`，原厂资源需按清单另行准备。
- 可核对指定固件树与 commit；`fetch_oem_themes.py` 依赖事先准备的 `work/suite_research/donor-sparse` 固件 Git 检出及 `donor-inspiration_theme_templates.json`，它不是通用一键下载器。
- 准备主题输入后运行 `python work/build_oem_theme_part.py`。它从 `work/oem_theme_payload/` 复制到 `work/public_v2/themes/payload/`，并更新主题部分的完整性清单。

也可以从自己持有、核验过的 2.3 发布 ZIP 恢复对应的缺失二进制输入（`parts/components/system/...`、`parts/themes/payload/assets/...`、`parts/themes/theme-helper.dex`、`parts/themes/payloads.sha256`、`payload/native-repairs.apk` -> `outputs/hooks/ColorOS_RecentsRepair_0.4.apk`）；不要把原来生成的整机 XML、安装日志、框架 ZIP 或运行时状态复制进源码。

最后运行：

```text
python work/build_suite.py
```

输出位于 `outputs/integrated/ColorOS_NativeSuite_3.0.zip`。脚本会从全新空暂存目录按白名单组装，强制检查运行时文本文件不含 CRLF（`\r`）、绝不包含旧框架或自动配置残留，并生成完整 payload 哈希与 ZIP CRC 校验。仅同步源码仓文本快照可运行 `python work/build_suite.py --sync-snapshot`。

## 快照与验证边界

`work/coloros_native_suite/` 保存发布包对应的文本脚本快照，供对照最终运行行为；原二进制的哈希记录在 `docs/*payloads-2.3.sha256`，其中列出的二进制没有随源码分发。

没有发布手机序列号、账号数据、截图、设备连接配置、日志或应用数据库。
