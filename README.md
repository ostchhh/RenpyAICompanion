<div align="center">

# Ren'Py AI 伴读助手

**语言：** **简体中文** | [English](README_EN.md)

一款配合 **Ren'Py** 视觉小说使用的轻量桌面 AI 伴读工具。  
初衷是为了在**啃生肉**玩游戏时更轻松——无需一遍遍手动复制生词或截图发给 AI，软件会自动同步游戏里正在显示的台词和前文对话，方便你随时针对当前剧情向 AI 提问、查词、聊设定、理清上下文。

> 本项目为个人开发的**非官方第三方工具**，与 Ren'Py 引擎及其开发者、以及任何游戏发行商均无隶属、合作或背书关系。
>
> **平台：** Windows 10 / 11（64 位）；便携版免 Python 环境，源码方式需 Python 3.11+。

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![PySide6](https://img.shields.io/badge/UI-PySide6-41CD52?logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Vibe Coded](https://img.shields.io/badge/Built%20with-Google%20Antigravity%20%7C%20DeepSeek%20Harness-4285F4)](https://deepmind.google/)

</div>

---

## 界面预览

<p align="center">
  <img src="docs/images/preview_zh.jpg" alt="Ren'Py AI 伴读助手 界面预览" width="720">
</p>

---

## 为什么做这个工具？

玩外文 Ren'Py 游戏（啃生肉）时，经常会遇到这种场景：
- 某个单词、俚语或双关结合当前语境到底是什么意思？
- 对话里提到的某个专有名词、地点、节日或现实世界背景设定，具体指什么？
- 刚刚跳过几句对话，前因后果有点没理清想让 AI 帮忙串一下？

这个工具把「**游戏台词实时抓取**」和「**可自由配置 API 的 AI 对话框**」放在了一起：你只需要像平常一样玩游戏，遇到任何想问的地方，直接在旁边打字提问或点一下快捷按钮即可。

---

## 核心功能

- **自动抓取台词与前文**：通过左侧 **「🧩 加入补丁」** 选择或拖入游戏图标（支持 `.exe`、快捷方式、Steam 快捷方式或游戏目录），即可安装钩子脚本。游戏运行时自动同步当前对话及游戏内 Log 历史，回滚和读档也会同步，无需手动复制粘贴。
- **自由配置 AI 接口**：支持任意 OpenAI 兼容 API（自由填写 Base URL、API Key、模型并拉取模型列表），支持保存多套 API 预设与自定义系统提示词。
- **随手提问 & 辅助工具**：支持粘贴截图（`Ctrl+V`）或拖入图片/文件、可开启独立 OCR 模型先识图再提问；内置快捷提问（「解释这句」「拆解语法/词组」）。
- **记忆管理与查看**：支持 **提示词查看器**（无须发 API 即可预览完整上下文）、手动/可选自动楼层总结（默认关闭，需要时可在设置中开启）、**世界书**（自定义设定 / 导入 SillyTavern JSON），以及 `Ctrl+K` 全文检索与楼层跳转。
- **顺手的桌面伴读体验**：
  - 默认中文 **白色模式**（默认字号 `13px`、`✨` 默认图标），支持中英文界面切换（未修改的内置默认提示词会随语言自动切换，手动改过的提示词保留不动）；
  - 设置外观中提供 8 套配色主题（点击即实时预览切换，无需点击保存）与图标自定义；
  - 右上角内置 **📌 窗口置顶**，可边玩游戏边贴边悬浮伴读（最小可缩窄至 `260×360`）；
  - 左侧栏点 `☰` 或直接将分割竖杠拖到最左边即可收起；上方「当前游戏页面提取」与底部输入区均支持上下自由拖动调高调低，点 `⚙ ▾/▸` 可收起功能栏并保持输入框高度不变；
  - 支持触控板双指捏合以及 `Ctrl + 滚轮` / `Ctrl + +` / `Ctrl + -` / `Ctrl + 0` 实时缩放字号（可在设置里开关快捷键）。

---

## 已知局限

- **目前暂未实现抓取游戏内的分支选项（Choices）**：当前钩子仅同步对话文本与台词历史，如果遇到界面上的选项文本想要询问 AI，建议直接 `Ctrl+V` 截图粘贴到对话框提问。

---

## 声明与边界说明

1. **开发方式说明**：本项目核心功能与代码主要由作者使用 **Google Antigravity（Gemini 4 Hydrogen）** 通过 **Vibecoding** 协作完成，并结合 **DeepSeek Harness** 进行了代码审查、打包合规强化与细节完善。
2. **仅限于单机 Ren'Py 台词读取（无 DLL 内存注入）**：本工具本质上只是一个「和 AI 讨论 Ren'Py 视觉小说剧情的辅助对话工具」。游戏内放置的 [`.rpy`](renpy_patch/ai_companion_hook_v0.1.0.rpy) 是纯文本 Ren'Py 脚本，仅调用引擎自带台词与历史接口读取当前显示的文字内容，并通过本地回环端口（默认 `127.0.0.1:18765`）转发给本机伴读软件。**程序不包含任何 DLL 注入或进程内存读写机制，仅限单机 Ren'Py 视觉小说个人学习交流使用，严禁用于任何联网游戏或带反作弊机制的游戏。**
3. **不含破解或篡改行为**：软件**不会改动游戏原有的资源文件**、**不会**干扰游戏数值/存档/剧情解锁、**不会**绕过任何加密或付费校验，也**不会**向除你自行填写的 AI API 之外的任何第三方上传数据；删除聊天记录或图片消息时，对应的本地附件图片也会自动清理。  
   需要说明的是：安装补丁时会在游戏 `game/` 目录**新增**一个钩子脚本（`.rpy`），游戏首次运行后还会生成同名的 `.rpyc` 和 `ai_hook_status.txt`，这属于新增文件而非改写原有资源，卸载方式见下方「卸载 / 还原游戏」。
4. **合规与免责**：仅供个人外语学习、剧情理解与交流使用，请遵守所游玩游戏本身的版权协议及各 AI 服务商的使用条款；`data/config.json` 中填写的 API Key 仅保存在本地，请勿将自己的 `data/` 目录分享给他人（配置远程接口时请使用 `https://`，仅本机回环地址使用 `http://`）。

---

## 安装与使用（两种方式任选）

### 方式一：下载便携免安装版（推荐，无需配置 Python）

1. 前往 GitHub 仓库右侧 **Releases** 下载 `RenpyAICompanion-Windows-Portable.zip`。
2. **完整解压**到有读写权限的文件夹（不要直接放在 `C:\Program Files\` 这类只读系统目录下），直接双击 **`RenpyAICompanion.exe`** 即可打开，所有配置、世界书、对话与图片附件都会保存在同目录的 `data/` 文件夹内（绿色便携）。
3. 若遇到杀毒软件 / Windows Defender 误报拦截，或极少数精简版系统缺少运行库导致无法打开，可直接改用下方**方式二**。

### 方式二：源码一键安装与运行

1. 点击 GitHub 右上角 **Code → Download ZIP** 解压（或 `git clone` 本仓库，已自动排除本地个人 `data/` 数据）。
2. 确保系统已安装 **Python 3.11+**（安装时勾选 `Add Python to PATH`）。
3. 直接双击根目录下的 **[`启动AI伴读.bat`](启动AI伴读.bat)**（文件名含中文，若在非中文系统上显示异常，可用内容完全等价的 [`start.bat`](start.bat)）：
   - 首次运行会自动创建 `.venv` 虚拟环境、安装依赖（支持自动切换清华镜像源）并打开主界面；
   - 以后每次双击即可秒开使用。

---

## 上手三步：连接游戏 & 配置 API

1. **填写 AI 接口**：打开左下角 **「⚙ 设置」→「主 API」**，填入你自己的 `Base URL`、`API Key` 与模型名称，保存即可使用。
2. **为游戏安装补丁**：点击左侧 **「🧩 加入补丁」**，拖入或选择游戏的 `.exe`、桌面快捷方式（`.lnk`）、Steam 快捷方式（`.url`）或游戏根目录，软件会自动将 [`ai_companion_hook_v0.1.0.rpy`](renpy_patch/ai_companion_hook_v0.1.0.rpy) 放入游戏的 `game/` 目录。
3. **重启游戏开始伴读**：打开或重启游戏，当界面出现台词后，软件顶部状态会变成绿色并实时同步游戏原文与前文。

---

## 卸载 / 还原游戏

本工具不常驻游戏进程、不改注册表，卸载分三步：

1. **关闭伴读软件**，退出游戏。
2. **删除游戏目录里的钩子文件**：`<游戏根目录>/game/ai_companion_hook_v0.1.0.rpy`，以及游戏运行后生成的同名 `.rpyc` 与 `ai_hook_status.txt`。
   - Steam 游戏也可以直接在 **属性 → 已安装文件 → 校验文件完整性**，由 Steam 移除这些额外文件。
3. 不再需要本工具时，直接删除程序目录即可（注意 `data/` 里有你的 API Key 与聊天记录，删除前可自行备份）。

---

## 目录说明

```text
.
├── app/                              # PySide6 桌面端主程序源码
├── renpy_patch/                      # Ren'Py 台词读取钩子脚本 (ai_companion_hook_v0.1.0.rpy)
├── scripts/                          # 环境检测/打包脚本，以及发布合规检查 release_guard.py
├── docs/                             # README 界面示例截图
├── .github/workflows/                # GitHub Actions 自动构建 Release 工作流
├── data/                             # 运行时本地数据（API 配置、世界书、聊天记录、图片附件；不入库）
├── LICENSE                           # MIT 开源协议
├── THIRD_PARTY_LICENSES.txt          # 第三方组件声明 + LGPL/GPL/MPL/BSD/PSF/Apache 许可证全文
├── CHANGELOG.md                      # 版本更新记录
├── requirements.txt                  # Python 依赖清单
├── .gitignore                        # 自动排除 data/、.venv/ 与打包临时文件
├── .gitattributes                    # 统一换行符与二进制文件规则
├── start.bat                         # 一键安装环境并启动（与中文名脚本等价）
└── 启动AI伴读.bat                    # 一键安装环境并启动脚本
```

便携包（解压后的 `RenpyAICompanion/`）结构不同，只含运行所需文件，没有源码和脚本：

```text
RenpyAICompanion/
├── RenpyAICompanion.exe              # 主程序
├── README.md / README_EN.md / LICENSE / THIRD_PARTY_LICENSES.txt
├── renpy_patch/                      # 钩子脚本，可直接复制进游戏 game/
├── data/                             # 首次运行后生成（配置、聊天、图片附件）
└── _internal/                        # Python 运行时、Qt/PySide6 动态库与插件
```

---

## 开源协议

本项目源码采用 **[MIT License](LICENSE)** 开源（个人 Vibe Coding 小工具，按原样提供，不附带任何明示或暗示担保，可自由使用、修改与分发，保留协议说明即可）。  
程序运行时依赖与便携包内动态链接的第三方库（如 `PySide6` 采用 `LGPL-3.0`，`httpx` / `Markdown` 采用 `BSD-3-Clause`，`certifi` 采用 `MPL-2.0` 等）各自保留其原有开源协议，详见 **[THIRD_PARTY_LICENSES.txt](THIRD_PARTY_LICENSES.txt)**。

便携包另外打包了 CPython 运行时（PSF-2.0）、OpenSSL（Apache-2.0）和 PyInstaller 引导器（GPLv2 + Bootloader 例外）。这些组件的**许可证全文、确切版本号与源码获取方式**都写在同一份 `THIRD_PARTY_LICENSES.txt` 里；**再分发便携包时请连同该文件一起保留**，否则会缺少 LGPL 要求的许可证副本。

本项目**不包含** Qt Virtual Keyboard（其授权为 GPL-3.0 / 商业，与 MIT 不兼容）。构建时由 [`scripts/release_guard.py`](scripts/release_guard.py) 移除，一旦残留就中止构建，不会产出混有 GPL 组件的发布包；`build_portable.py` 已内置该检查，CI 也会再跑一遍，本地打包和自动构建走的是同一条路径。

想在源码仓库内自行核验构建目录是否干净（需把解压出的 `RenpyAICompanion` 路径传给 `--dir`）：

```bash
python scripts/release_guard.py --check --dir dist/RenpyAICompanion
```
