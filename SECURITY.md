# Security Policy

## 支持的版本

| 版本 | 是否接受安全报告 |
| --- | --- |
| 0.1.x（当前） | ✅ |
| 更早的构建 | ❌ 请先更新到最新 Release |

## 如何报告

请**不要**直接开公开 issue。用 GitHub 仓库的 **Security → Report a vulnerability**（私有安全公告）提交，说明：

- 受影响的版本 / 构建（Release 文件名或 commit）
- 复现步骤与预期行为
- 你判断的影响范围

我会在确认后同步修复，并在 Release Notes 里致谢（如果你希望署名）。

## 安全边界（设计如此，不算漏洞）

这个程序是**本机单机工具**，没有服务端、没有账号体系。以下行为是刻意设计：

1. **本地桥接端口**：钩子脚本向 `127.0.0.1:18765` 发送台词。服务端只监听回环地址，并拒绝带 `Origin` / `Sec-Fetch-Site` 的请求，防止网页通过浏览器跨站写入。它**没有**做进程级鉴权——同一台机器上以你的权限运行的其他程序本来就能读你的屏幕和文件，因此不视为提权面。
2. **API Key 明文存储**：写在程序目录 `data/config.json` 里，与 VS Code、各类 CLI 工具的做法一致。请勿把 `data/` 提交到仓库或分享给他人。
3. **数据外发**：只有你自行配置的 AI API 会收到数据（台词、截图、聊天记录）。程序不包含遥测、崩溃上报或自动更新。
4. **补丁写入游戏目录**：安装补丁会在游戏 `game/` 下新增 `.rpy`，这是功能本身；不影响存档，可用「校验文件完整性」清除。
5. **明文 HTTP 的风险自负**：Base URL 支持任意 OpenAI 兼容地址。本地回环（`127.0.0.1` / `localhost` / `::1`）本身不过网，无需顾虑；但如果你把远程地址填成 `http://`，API Key 与台词会明文经过网络。跨机器使用请一律用 `https://`，或在局域网内自建 TLS 反向代理。

## 我们关心的真实风险

- 补丁安装器的路径解析被构造输入误导，导致向非预期目录写入文件
- Markdown / HTML 渲染路径出现脚本执行或意外的外部资源加载
- 发布包被篡改，或构建产物中混入不该分发的组件（由 `scripts/release_guard.py` 在 CI 中拦截）
- 依赖供应链问题（请附 CVE 编号或上游公告）

## 发布包校验

每个 Release 的构建都由 CI 执行 `scripts/release_guard.py`，它会移除 GPL-only 的 Qt Virtual Keyboard 并校验许可证文本是否随包。你也可以在源码仓库中自行验证（将 `--dir` 指向构建或解压出来的 `RenpyAICompanion` 目录）：

```bash
python scripts/release_guard.py --check --dir dist/RenpyAICompanion
```
