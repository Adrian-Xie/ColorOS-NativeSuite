<div align="center">

# ColorOS NativeSuite

**为 OPPO 机型 ColorOS 15+ 补全原厂流体云、堆叠后台、桌面卡片与灵感主题的一体化 KernelSU 模块**

[![Release](https://img.shields.io/github/v/release/Adrian-Xie/ColorOS-NativeSuite-2.3?label=Release&color=blue)](https://github.com/Adrian-Xie/ColorOS-NativeSuite-2.3/releases)
[![ColorOS](https://img.shields.io/badge/ColorOS-15%2B-2ea44f)](#适用范围与前提条件)
[![Root](https://img.shields.io/badge/Root-KernelSU%20%2F%20KSU%20Next-orange)](#适用范围与前提条件)
[![LSPosed](https://img.shields.io/badge/LSPosed-自备框架-informational)](#快速安装)
[![Downloads](https://img.shields.io/github/downloads/Adrian-Xie/ColorOS-NativeSuite-2.3/total?label=Downloads)](https://github.com/Adrian-Xie/ColorOS-NativeSuite-2.3/releases)

[核心特性](#核心特性) · [更新内容](#更新内容) · [适用范围](#适用范围与前提条件) · [快速安装](#快速安装) · [常见问题](#常见问题与排障) · [源码与构建](#源码结构与构建)

</div>

---

## 核心特性

- **按本机 XML 增量修改**：直接读取你手机原有的系统特性文件并只改指定开关，不拿其他机型的配置整份硬盖，也不乱开高负载的全局模糊或重度动画。
- **流体云与原厂配套组件**：补齐流体云声明及缺失的原签名原厂配套应用；手机原本已有的兼容组件不会被强制覆盖或降级。
- **堆叠后台 & 桌面卡片 + 稳定修复**：恢复原厂堆叠后台与桌面卡片，附带仅作用于系统桌面（`com.android.launcher`）的堆叠状态修复 Hook。
- **原厂灵感主题资源**：补充原厂灵感主题入口与部分官方模板资源，直接由系统自带主题编辑器调用。
- **无外部元模块依赖 & 安全可回退**：全部通过开机挂载生效，**不永久写入只读系统分区**；停用模块并重启即可干净还原。

---

## 更新内容

v2.4 主要围绕 **“更稳、更少冲突、更好兼容新系统”** 做了全面梳理与修复：

1. **不再捆绑旧版 Zygisk / LSPosed，彻底告别框架冲突**
   包里不再自带框架，也不再自动改写 LSPosed 数据库，避免与 ColorOS 16、新版内核或其他框架分支打架。刷入前请先自行装好并启用 LSPosed（未检测到已启用的 LSPosed 会直接停止安装），装完后再手动在 LSPosed 里勾选系统桌面即可。
2. **软件商店更新组件不再误伤模块**
   修复了旧版中“配套原厂组件在软件商店自动更新后，下次重启被误判异常并自动禁用组件模块”的问题，日常更新更省心。
3. **各功能互不牵连，不再一损俱损**
   以前配套组件或主题资源出小状况，会连带着把桌面堆叠修复一起关掉；现在彻底分开管理，互不影响。
4. **更好兼容 ColorOS 15 / 16 与新内核**
   修复了部分机型空 XML 或特殊属性导致的解析失败问题；如果遇到 **16KB 内存页** 等不支持配套组件挂载的新内核，会自动跳过组件部分并保留其余功能，不再整个包都装不上。
5. **明确 Root 支持边界**
   清晰界定仅支持 KernelSU / KernelSU Next 开机挂载；开机后提权型的“临时 Root + 软重启”无法走完开机挂载流程，请勿盲刷。
6. **2.3 老用户无缝覆盖升级**
   桌面堆叠修复 APK 保持原有签名不变，2.3 用户直接覆盖刷入重启即可，无需先卸载。

---

## 适用范围与前提条件

| 项目 | 要求与说明 |
| :--- | :--- |
| **系统版本** | 面向 **ColorOS 15 及以上**（ColorOS 15 / 16 均有用户反馈可用），不设固定机型与版本上限 |
| **Root 方式** | **KernelSU / KernelSU Next** 持久开机挂载（也适用于可完整执行 KSU 开机流程的 `fastboot boot` 临时引导镜像，重启不引导即失效） |
| **临时 Root 提醒** | **不支持**开机后提权型临时 Root + 软重启（绕过了开机早期挂载与扫描，通常无反应或仅局部生效） |
| **LSPosed 框架** | **必须提前自行安装并启用**兼容当前系统的 Zygisk + LSPosed（检测到未启用会直接终止安装） |
| **外部元模块** | 无需安装，模块自带独立挂载逻辑 |

> [!NOTE]
> 不设固定机型与版本上限不等于承诺全机型全功能百分百可用。外卖、打车等流体云卡片及云端业务仍依赖对应应用接入、账号登录、通知权限与原厂云端支持。

---

## 快速安装

1. **提前准备好框架**
   在手机上安装并启用兼容当前系统的 Zygisk 与 LSPosed 框架，并先重启一次确保其处于激活状态。
2. **下载正确的刷机包**
   前往 [Releases 发布页](https://github.com/Adrian-Xie/ColorOS-NativeSuite-2.3/releases) 下载 `ColorOS_NativeSuite_2.4.zip`（页面底部的 `Source code` 是源码，不能直接刷入）。
3. **刷入并重启**
   在 KernelSU / KernelSU Next 中刷入整合 ZIP（**切勿与其他同类补全包或扩展包同时启用**），刷完后手动重启手机。
4. **手动勾选桌面修复作用域**
   开机后打开 LSPosed 管理器，启用 **「ColorOS 堆叠稳定修复」**，作用域**仅勾选系统桌面 `com.android.launcher`**，再重启一次即可生效。

---

## 常见问题与排障

<details>
<summary><b>1. 怎么检查模块各个功能是否已经正常工作？</b></summary>

在 KernelSU 管理器里点击本模块的 **Action** 按钮，即可直接查看：
- `[features]` / `[components]` / `[themes]` 各自的实时运行状态与标记；
- `[Hook]` 门控属性 `sys.coloros_native_suite` 是否为 `1` 以及修复 APK 路径；
- 原厂流体云能力接口返回值与配套组件路径。

</details>

<details>
<summary><b>2. PLT120 / ColorOS 15.0.2.1002 点开流体云设置页面闪退怎么办？</b></summary>

这是该固件版本的已知反馈：可在 APP Share 中安装对应版本的“智慧建议服务”与“智慧决策服务”后重启手机。v2.4 已修复应用更新到 `/data/app` 后误禁用模块的问题，可放心安装。

</details>

<details>
<summary><b>3. 某个子模块被自保护停用了怎么恢复？</b></summary>

模块自带开机自保护机制，异常时会自动停用对应子模块防止卡开机，此时 Action 会显示 `FLAG: disabled` 和具体原因。排查完毕后，可删除对应目录（`/data/adb/modules/plt120_selective_features/parts/<子模块>/`）下的 `disable` 与 `pending_boot` 文件后重启，或直接重刷整合包恢复。

</details>

<details>
<summary><b>4. 如何彻底回退与卸载？</b></summary>

- **临时回退**：在 Root 管理器中停用整合模块并重启，所有挂载即刻撤销。
- **彻底卸载**：在 Root 管理器卸载整合模块并重启。卸载脚本会自动关闭门控并在系统服务就绪时尝试卸载修复 APK；若重启后手机应用列表里仍有残留，手动卸载「ColorOS 堆叠稳定修复」或执行 `pm uninstall --user 0 cn.local.plt120.recentsfix` 即可。用户自备的 Zygisk / LSPosed 框架不会被改动。

</details>

---

## 源码结构与构建

```text
.
├── work/
│   ├── public_v2/
│   │   ├── features/             # 本机自适应 XML 特性补丁脚本
│   │   ├── components/           # 原厂配套组件筛选与独立 OverlayFS 挂载脚本
│   │   ├── themes/               # 原厂灵感主题资源准备与挂载脚本
│   │   └── recents_repair/       # 桌面堆叠稳定修复 Hook 源码
│   ├── suite_research/
│   │   └── ThemeSetup.java       # 主题模板目录合并与校验辅助程序
│   ├── coloros_native_suite/     # 发布包顶层及子模块脚本快照
│   └── build_*.py                # 编译与防呆打包脚本
├── docs/
│   ├── BUILDING.md               # 完整构建与恢复二进制载荷说明
│   └── 发布说明.md                # Release 发布正文
└── THIRD_PARTY_NOTICES.md        # 第三方来源与许可边界
```

仓库仅包含自写脚本、源码、来源与哈希清单，不含 OEM 二进制文件、SDK 或签名私钥。如需自行重建，请参阅 [构建说明](docs/BUILDING.md) 与 [第三方来源](THIRD_PARTY_NOTICES.md)。

---

## 免责声明与贡献者

| 贡献者 | 工作内容 |
| :--- | :--- |
| [Adrian-Xie](https://github.com/Adrian-Xie) | 需求整理、设备验证、项目维护与发布 |
| OpenAI Codex | 辅助代码编写、排查与只读审查 |
| Google Antigravity（Gemini） | 源码深度审计、方案设计、Bug 修复、文档整理与打包 |

- 本项目为第三方个人修改项目，与 OPPO、ColorOS、OpenAI 或 Google 均无任何官方关联、审核或背书。
- 刷机与 Root 修改存在一定风险，使用前请做好数据备份并保留模块停用/救砖方式。
- 项目不承诺后续持续维护，不接受 Bug 反馈；欢迎自行下载源码研究修改，第三方组件遵守各自许可协议。本项目未统一指定开源许可证。
