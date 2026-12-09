# 第三方来源与许可边界

本仓库公开模块脚本、自写 Java 辅助代码、打包脚本与来源清单。未统一指定项目开源许可证；公开可读不等于所有文件均获得同一种再分发许可。第三方文件保留各自权利。

1. 原特性参考与 OEM 应用扩展：
   https://github.com/CiZhanYue/magisk-ColorOSCommonFeatureSupplements
   组件来自原应用扩展 v1.1，保持原签名；版本、来源和哈希见 `work/public_v2/components/provenance.json`。OEM APK 与库不属于本项目自写源码，也未包含在 Git 仓库。
2. 独立挂载机制参考：
   https://github.com/backslashxx/mountify/tree/standalone-script
   采用 Unlicense；原许可证与改动说明保留于 `work/public_v2/components/MOUNT-LICENSE`、`MOUNT-SOURCE.txt`，最终脚本快照中亦保留。用于限定组件的挂载，非全局挂载器。
3. Zygisk 与 LSPosed 框架：
   自 2.4 起，本仓库与发布包均**不再内置或分发** Zygisk / LSPosed 框架 ZIP，也不再包含 LSPosed 数据库配置辅助器；用户需自行从对应官方上游获取兼容框架。本仓库仅包含传统 Xposed 接口调用代码（`work/public_v2/recents_repair/`）。
4. 原厂主题资源来源：
   https://gitlab.com/rama-firmware-dumps/oneplus/CPH2719
   固定 commit：`38076cbb63f3b0234e27114bf8352d16801612e6`。本仓库仅保存目录元数据、来源与哈希记录，不分发原厂图片或其他主题素材；见 `work/public_v2/themes/payload/source-manifest.json`。

本项目与 OPPO、ColorOS 无官方关系。第三方组件能否再分发，不能由本项目自行授予许可。修改或发布衍生包时应自行核实对应文件的权利与许可。
