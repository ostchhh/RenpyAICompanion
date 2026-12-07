# Changelog

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 的结构；版本号与 `renpy_patch/ai_companion_hook_vX.Y.Z.rpy` 保持一致。

## [0.1.0] - 2026-12-06

首个公开版本。

### 新增

- 桌面端伴读主程序（PySide6）：多会话聊天、提示词查看器、世界书、楼层总结、`Ctrl+K` 全文检索
- Ren'Py 钩子脚本：同步当前台词、游戏内 Log 历史，支持回滚与读档
- 补丁安装器：支持 `.exe`、`.lnk`、Steam `.url` 快捷方式与游戏根目录
- 任意 OpenAI 兼容 API：多套预设、模型列表拉取、可选独立 OCR 模型
- 8 套配色主题、中英文界面、窗口置顶、字号缩放

### 打包与合规

- 构建流程新增 [`scripts/release_guard.py`](scripts/release_guard.py)：打包后移除 **Qt Virtual Keyboard**（GPL-3.0 / 商业授权，与 MIT 不兼容），并断言其不再出现
- 同时移除未使用的 Qt PDF 及其图片插件，避免 PDFium 等第三方声明负担
- [`THIRD_PARTY_LICENSES.txt`](THIRD_PARTY_LICENSES.txt) 补充 LGPL-3.0、GPL-3.0、Apache-2.0、PyInstaller Bootloader 例外与 PSF-2.0 的**许可证全文**，并写明各组件版本与源码获取方式
- README 增加非官方工具声明、平台要求、卸载/还原步骤，并修正「不会修改游戏资源」的表述
- 新增 `SECURITY.md`、`CHANGELOG.md`、`.gitattributes` 与 ASCII 文件名启动器 `start.bat`
- `requirements.txt` 与 CI 改为锁定确切版本（PySide6 6.12.1 / PyInstaller 6.22.3 等），保证发布包内的二进制与第三方声明里的版本号、源码地址始终对应
- 第三方声明补充 `opengl32sw.dll` 中 Mesa / LLVM 的授权说明与源码地址
- `build_portable.py` 内置 GPL 剪枝与断言，本地打包与 CI 走同一条合规路径

### 修复

- 补丁安装改为「先写临时文件、再原子替换」：写入失败（只读目录、杀软占用、磁盘满）时不再先删掉旧补丁，而是保留原状；界面会显示具体路径与系统错误，不再静默失败
- README 补充便携包解压后的实际目录结构，避免和源码仓库布局混淆
