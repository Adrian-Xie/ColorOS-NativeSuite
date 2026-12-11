<div align="center">

# ColorOS NativeSuite

**为 OPPO 机型 ColorOS 15+ 补全原厂流体云、堆叠后台、桌面卡片与灵感主题的一体化 KernelSU 模块**

[![Release](https://img.shields.io/github/v/release/Adrian-Xie/ColorOS-NativeSuite?label=Release&color=blue)](https://github.com/Adrian-Xie/ColorOS-NativeSuite/releases)
[![Stars](https://img.shields.io/github/stars/Adrian-Xie/ColorOS-NativeSuite?label=Stars&color=yellow)](https://github.com/Adrian-Xie/ColorOS-NativeSuite/stargazers)
[![Downloads](https://img.shields.io/github/downloads/Adrian-Xie/ColorOS-NativeSuite/total?label=Downloads)](https://github.com/Adrian-Xie/ColorOS-NativeSuite/releases)
[![ColorOS](https://img.shields.io/badge/ColorOS-15%2B-2ea44f)](#适用范围与前提条件)
[![Root](https://img.shields.io/badge/Root-KernelSU%20%2F%20KSU%20Next-orange)](#适用范围与前提条件)
[![LSPosed](https://img.shields.io/badge/LSPosed-%E8%87%AA%E5%A4%87%E6%A1%86%E6%9E%B6-informational)](#快速安装)
[![酷安](https://img.shields.io/badge/%E9%85%B7%E5%AE%89-%E4%B8%AA%E4%BA%BA%E4%B8%BB%E9%A1%B5-11ab60)](http://www.coolapk.com/u/4292052)

[实机效果](#实机效果预览) · [核心特性](#核心特性) · [适用范围](#适用范围与前提条件) · [快速安装](#快速安装) · [常见问题](#常见问题与排障) · [源码与构建](#源码结构与构建)

</div>

---

## 实机效果预览

<div align="center">

| 堆叠后台 | 桌面卡片中心 | 流体云设置页 | 流体云多卡片展开 | 实机环境（OPPO A6k 5G） |
| :---: | :---: | :---: | :---: | :---: |
| <img src="docs/images/01-stack-recents.jpg" width="160" alt="堆叠后台"/> | <img src="docs/images/02-card-center.jpg" width="160" alt="桌面卡片中心"/> | <img src="docs/images/03-fluid-cloud-settings.jpg" width="160" alt="流体云设置页"/> | <img src="docs/images/04-fluid-cloud-cards.jpg" width="160" alt="流体云多卡片展开"/> | <img src="docs/images/05-device-about.jpg" width="160" alt="OPPO A6k 5G 实机"/> |

</div>

---

## 核心特性

- **按本机 XML 增量修改**：直接读取你手机原有的系统特性文件并只改指定开关，不拿其他机型的配置整份硬盖，也不乱开高负载的全局模糊或重度动画。
- **流体云与原厂配套组件**：补齐流体云声明及缺失的原签名原厂配套应用；附带仅作用于智慧建议服务（`com.oplus.pantanal.ums`）与智慧决策服务（`com.oplus.metis`）的定向流体云增强修复 Hook，在不影响系统全局负载的前提下解除低配档位限制；手机原本已有的兼容组件不会被强制覆盖或降级。
- **堆叠后台 & 桌面卡片 + 稳定修复**：恢复原厂堆叠后台与桌面卡片，附带仅作用于系统桌面（`com.android.launcher`）的堆叠状态修复 Hook。
- **原厂灵感主题资源**：补充原厂灵感主题入口与部分官方模板资源，直接由系统自带主题编辑器调用。
- **无外部元模块依赖 & 安全可回退**：全部通过开机挂载生效，**不永久写入只读系统分区**；停用模块并重启即可干净还原。

---

## 适用范围与前提条件

| 项目 | 要求与说明 |
| :--- | :--- |
| **系统版本** | 面向 **ColorOS 15 及以上**（ColorOS 15 / 16 均有用户反馈可用），不设固定机型与版本上限 |
| **永久 Root** | **KernelSU / KernelSU Next** 开机自动挂载，刷入重启即生效 |
| **临时 Root + 软重启** | 同包内置实验性热挂载（**直接在管理器点模块「操作 / Action」按钮即可自动执行，免开终端**；切入 PID 1 全局挂载命名空间，不写入只读分区，冷重启后需再点一次） |
| **LSPosed 框架** | **必须提前自行安装并启用**兼容当前系统的 Zygisk + LSPosed（本模块不再内置框架，检测到未启用会直接终止安装） |
| **外部元模块** | 无需安装，模块自带独立挂载逻辑；遇到 16KB 内存页等不支持配套组件挂载的新内核会自动跳过组件并保留其余功能 |

> [!NOTE]
> 不设固定机型与版本上限不等于承诺全机型全功能百分百可用。外卖、打车等流体云卡片及云端业务仍依赖对应应用接入、账号登录、通知权限与原厂云端支持。详细版本变更记录请查阅 [Releases 发布页](https://github.com/Adrian-Xie/ColorOS-NativeSuite/releases)。

---

## 快速安装

### 方式一：永久 Root（KernelSU / KernelSU Next）

1. **提前准备好框架**
   在手机上安装并启用兼容当前系统的 Zygisk 与 LSPosed 框架，并先重启一次确保其处于激活状态。
2. **下载正确的刷机包**
   前往 [Releases 发布页](https://github.com/Adrian-Xie/ColorOS-NativeSuite/releases) 下载最新正式版 `ColorOS_NativeSuite_*.zip`（页面底部的 `Source code` 是源码，不能直接刷入）。
3. **刷入并重启**
   在 KernelSU / KernelSU Next 中刷入整合 ZIP（**切勿与其他同类补全包或扩展包同时启用**），刷完后手动重启手机。
4. **手动勾选 LSPosed 模块作用域**
   开机后打开 LSPosed 管理器，分别启用以下两个模块，再重启一次即可生效：
   - **「ColorOS 堆叠稳定修复」** → 作用域**仅勾选系统桌面 `com.android.launcher`**
   - **「ColorOS 流体云增强修复」** → 作用域勾选 **智慧建议服务（`com.oplus.pantanal.ums`）** 与 **智慧决策服务（`com.oplus.metis`）**

### 方式二：临时 Root + 软重启（免终端，点 Action 按钮自动执行）

1. 确保当前临时 Root 环境已具备已启用的 LSPosed 框架，刷入整合 ZIP（首次刷入若模块列表尚未出现「操作 / Action」按钮，先软重启一次让模块就位）。
2. 在 Root 管理器中**直接点击本模块的「操作 / Action」按钮**，模块会自动检测到未走开机挂载并完成全局命名空间热挂载。
3. 看到提示「Mounts ready」后，使用你临时 Root 工具里的「软重启」。
4. 软重启回到桌面后，**再点一次「操作 / Action」按钮**即可自动完成全项验收（核对 XML、双门控与 `pm path` 组件注册）；同时在 LSPosed 管理器确认上述两个模块及对应作用域均已勾选。*(冷重启后挂载会随系统自动还原，重新拿临时 Root 后再点一次 Action + 软重启即可；进阶玩家也可直接在终端调用内置的 `soft-reboot-apply.sh`。)*

---

## 常见问题与排障

<details>
<summary><b>1. 怎么检查模块各个功能是否已经正常工作？</b></summary>

在 KernelSU 管理器里点击本模块的 **Action** 按钮，即可直接查看：
- `[features]` / `[components]` / `[themes]` 各自的实时运行状态与标记；
- `[Hook]` 门控属性 `sys.coloros_native_suite` / `sys.coloros_fluid_fix` 是否为 `1` 以及两款修复 APK 路径；
- 原厂流体云能力接口返回值与配套组件路径。

临时 Root 用户在未挂载时点 Action 会自动热挂载，软重启后再点 Action 会自动运行完整验收。

</details>

<details>
<summary><b>2. 点开流体云设置页面闪退，或流体云无法正常使用怎么办？</b></summary>

部分低端机型出厂未预装相关原厂服务组件，可前往 AppShare 自行安装“智慧建议服务”与“智慧决策服务”后重启手机。模块已兼容组件在软件商店更新至 `/data/app`，不会触发误禁用。

</details>

<details>
<summary><b>3. 某个子模块被自保护停用了怎么恢复？</b></summary>

模块自带开机自保护机制，异常时会自动停用对应子模块防止卡开机，此时 Action 会显示 `FLAG: disabled` 和具体原因。排查完毕后，可删除对应目录（`/data/adb/modules/plt120_selective_features/parts/<子模块>/`）下的 `disable` 与 `pending_boot` 文件后重启，或直接重刷整合包恢复。

</details>

<details>
<summary><b>4. 如何彻底回退与卸载？</b></summary>

- **临时回退**：在 Root 管理器中停用整合模块并重启，所有挂载即刻撤销。
- **彻底卸载**：在 Root 管理器卸载整合模块并重启。卸载脚本会自动关闭门控并在系统服务就绪时尝试卸载两款修复 APK；若重启后手机应用列表里仍有残留，手动卸载「ColorOS 堆叠稳定修复」「ColorOS 流体云增强修复」，或执行 `pm uninstall --user 0 cn.local.plt120.recentsfix` 与 `pm uninstall --user 0 cn.local.coloros.fluidcloudfix` 即可。用户自备的 Zygisk / LSPosed 框架不会被改动。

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
│   │   ├── recents_repair/       # 桌面堆叠稳定修复 Hook 源码
│   │   └── fluid_cloud_fix/      # UMS / Metis 流体云增强修复 Hook 源码
│   ├── suite_research/
│   │   └── ThemeSetup.java       # 主题模板目录合并与校验辅助程序
│   ├── coloros_native_suite/     # 发布包顶层脚本快照（含 soft-reboot-apply.sh）
│   └── build_*.py                # 编译与防呆打包脚本
├── docs/
│   ├── images/                   # 实机效果预览截图
│   ├── BUILDING.md               # 完整构建与恢复二进制载荷说明
│   └── 发布说明.md                # Release 发布正文
└── THIRD_PARTY_NOTICES.md        # 第三方来源与许可边界
```

仓库仅包含自写脚本、源码、来源与哈希清单，不含 OEM 二进制文件、SDK 或签名私钥。如需自行重建，请参阅 [构建说明](docs/BUILDING.md) 与 [第三方来源](THIRD_PARTY_NOTICES.md)。

---

> [!TIP]
> 如果这个模块帮你的手机恢复了原生体验，欢迎点击页面右上角给本仓库点一颗 **Star ⭐** 支持一下！

---

## 免责声明与贡献者

| 贡献者 | 工作内容 |
| :--- | :--- |
| [Adrian-Xie](https://github.com/Adrian-Xie)（[酷安主页](http://www.coolapk.com/u/4292052)） | 需求整理、设备验证、项目维护与发布 |
| OpenAI Codex | 辅助代码编写、排查与只读审查 |
| Google Antigravity（Gemini） | 源码深度审计、方案设计、Bug 修复、文档整理与打包 |

- 本项目为第三方个人修改项目，与 OPPO、ColorOS、OpenAI 或 Google 均无任何官方关联、审核或背书。
- 刷机与 Root 修改存在一定风险，使用前请做好数据备份并保留模块停用/救砖方式。
- 欢迎自行下载源码研究修改，第三方组件遵守各自许可协议。本项目未统一指定开源许可证。
