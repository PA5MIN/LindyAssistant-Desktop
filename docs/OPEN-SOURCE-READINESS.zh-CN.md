[English](OPEN-SOURCE-READINESS.md) · [简体中文](OPEN-SOURCE-READINESS.zh-CN.md)

# 开源准备检查清单（Open-Source Readiness）

## 1. 隐私与历史记录

- 提交前执行 `python scripts/privacy_check.py --staged --check-identity`。启用钩子用 `git config --local core.hooksPath .githooks`。
- 排除本地聊天附件、生成文档和构建目录。强制暂存这些文件会触发检查。扫描器不会识别图片里的文字。
- 逐张检查图片内容和元数据。仅将核准的 SHA-256 和相对路径加入 `scripts/reviewed-media.sha256`，两者之间用两个空格。替换图片后重新审核。
- 发布前核实远程仓库、历史记录、账号身份和可见性。仅选择核验过的安装包与校验文件，不上传整份工作区。

## 2. 许可证与合规

- [x] 项目所有者明确选定开源许可证为 **`GPL-3.0-only`**（非 `or-later`）并添加完整官方 [../LICENSE](../LICENSE)。
- [x] 核对核心代码零第三方运行依赖（仅 Python 3.10+ 标准库与 SQLite）。
- [x] 明确可选离线模型、隔离运行依赖及外部可选工具（Tine、Caelune、QuickKV 等）不包含在本仓库内，继续遵循各自原许可证（见 [../THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md)）。

## 3. 配置、示例与文档

- [ ] `config.example.json` 等模板仅含占位符与通用示例，无个人路径。
- [ ] `README.md` 清楚说明项目定位、职责边界、非内置 LLM/视觉模型、隐私与数据归属。
- [ ] `docs/AGENT-ONBOARDING.md`、`docs/CLI-REFERENCE.md`、`docs/INSTALLATION.md` 可独立引导新用户与第三方 Agent。
- [ ] 所有文档中的相对链接与页内锚点有效，无失效本地 `file:///` 链接。
- [ ] 已知限制如实披露（MCP 仅面向明确授权的本机桌面客户端、非自动双向云同步、图片指纹仅证文件一致性不代表理解正确、单块单角色证据约束等）。

## 4. 安装复现与测试

- [ ] 在无历史上下文的新环境验证 `scripts/setup_check.py` 与 `LindyAssistant/run_lindy.py`。
- [ ] 验证包含中文与空格的路径在目标操作系统终端下可用。
- [ ] 在隔离临时目录内运行全部 `tests/test_*.py`，确认每套都通过（[v0.7.1 共 56 套](TESTING.zh-CN.md#suites)）。
- [ ] 若声明支持 Linux/macOS 等额外平台，补充对应实测说明；未实测平台明确标注。

## 5. 社区协作与发布

- [ ] 决定并补充 `CONTRIBUTING.md`、`SECURITY.md`（漏洞报告途径）与 Issue 模板（如需开放外部贡献）。
- [ ] 明确版本发布策略与向后兼容性承诺（尤其 SQLite schema 升级与备份回滚）。
- [ ] 正式公开发布前，完成一次第三方零背景只读盲测与人工最终审阅。
