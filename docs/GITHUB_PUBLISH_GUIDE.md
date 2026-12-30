# GitHub 发布评估与操作指南

## 结论

**可以发布，可行性高。** 当前项目是一个目录结构清楚的 Windows 桌面应用，不包含账号系统、服务器、数据库、API Key、遥测或用户数据。主要风险是发布二进制文件的方式和 PySide6 的第三方许可，而不是代码本身。

## 发布前评估

| 项目 | 评估 |
| --- | --- |
| 敏感信息 | 未发现 `.env`、密钥、令牌、账号、Cookie 或个人内容。发布前仍应运行一次敏感信息检查。 |
| 仓库体积 | 源码、测试和文档很小。当前每个单文件 EXE 约 49 MB，小于 GitHub 单文件 100 MiB 的硬限制；不要把多个历史 EXE 提交进 Git。 |
| 二进制分发 | `.gitignore` 已忽略 `dist/`。建议把 `轻墨桌面画布-1.2.0.exe` 作为 GitHub Release 附件，不放源码仓库。 |
| 平台范围 | 仅支持 Windows 10/11 x64，依赖 Win32 透明窗口、全局快捷键和滚轮转发；README 与 CI 已明确 Windows。 |
| 自动化 | 23 项测试覆盖绘制、框选擦除、滚轮随动、滚出恢复、快捷键、设置持久化与英文界面；已提供 Windows CI 和手动构建工作流。 |
| 源码许可 | 已准备 MIT License。请确认版权人名称；当前使用 `QingMo Desktop Canvas contributors`。 |
| 第三方许可 | PySide6/Qt 提供 LGPLv3、GPLv3 或商业许可；发布预编译 EXE 时需遵守所选许可并随发行包提供声明与许可文本。见 `THIRD_PARTY_NOTICES.md`。 |
| 隐私 | 应用完全本地运行，无网络请求、无遥测；见 `PRIVACY.md`。 |

GitHub 官方限制：仓库单文件上限为 100 MiB，并建议仓库保持较小；官方说明见 [About large files on GitHub](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github)。Qt for Python 许可见 [Qt for Python licensing](https://doc.qt.io/qtforpython-6/commercial/index.html)。

## 已准备的材料

- 中文与英文说明：`README.md`、`README_EN.md`
- 开源许可：`LICENSE`
- 贡献、行为和隐私文档：`CONTRIBUTING.md`、`CODE_OF_CONDUCT.md`、`PRIVACY.md`、`SECURITY.md`
- 第三方组件与许可提示：`THIRD_PARTY_NOTICES.md`
- 版本记录：`CHANGELOG.md`
- 依赖清单：`requirements.txt`、`requirements-dev.txt`
- Windows 测试与构建工作流：`.github/workflows/ci.yml`、`.github/workflows/build-windows.yml`
- Issue 与 Pull Request 模板：`.github/ISSUE_TEMPLATE/`、`.github/pull_request_template.md`
- 忽略规则：`.gitignore`
- 1.2.0 发布说明草稿：`docs/RELEASE_NOTES_v1.2.0.md`

## 上传前检查

在项目目录运行：

```powershell
python -m pytest -q
git status --short
```

确认以下文件不应进入 Git：

- `dist/` 下的所有 EXE
- `build/`、`__pycache__/`、`.pytest_cache/`
- 日志、`.env`、个人截图或测试录屏

## 创建 GitHub 仓库并上传源码

仓库名称建议：`qingmo-desktop-canvas`。创建公开仓库时不要勾选自动生成 README、License 或 `.gitignore`，因为本项目已经提供。

本机还没有初始化 Git。准备好后执行：

```powershell
git init -b main
git add .
git commit -m "Initial release: QingMo Desktop Canvas 1.2.0"
git remote add origin https://github.com/<你的用户名>/qingmo-desktop-canvas.git
git push -u origin main
```

如果要使用 GitHub CLI：

```powershell
gh repo create qingmo-desktop-canvas --public --source . --remote origin --push
```

## 创建 Release 并上传 EXE

源码推送到 GitHub 后，Actions 中的 `Build Windows executable` 可手动运行并下载构建产物。正式发布时建议：

1. 在本地构建最终 EXE：`powershell -NoProfile -ExecutionPolicy Bypass -File .\build_exe.ps1`
2. 创建标签：`git tag v1.2.0`、`git push origin v1.2.0`
3. 在 GitHub 的 **Releases → Draft a new release** 选择 `v1.2.0`
4. 标题填写 `QingMo Desktop Canvas 1.2.0`
5. 正文使用 `docs/RELEASE_NOTES_v1.2.0.md`
6. 上传 `dist/轻墨桌面画布-1.2.0.exe`，不要上传旧的 `1.1.x` 文件
7. 同时附上 `LICENSE`、`THIRD_PARTY_NOTICES.md` 以及适用的第三方许可文本
8. 勾选发布后检查下载链接与 Windows SmartScreen 提示说明

命令行方式：

```powershell
gh release create v1.2.0 "dist\轻墨桌面画布-1.2.0.exe" --title "QingMo Desktop Canvas 1.2.0" --notes-file docs\RELEASE_NOTES_v1.2.0.md
```

## 仓库设置建议

- 描述：`Transparent Windows canvas for annotating browsers, PDFs, slides, and videos`
- Topics：`windows`, `pyside6`, `qt`, `screen-annotation`, `transparent-overlay`, `whiteboard`, `python`
- 开启 Issues、Discussions（可选）、Private vulnerability reporting
- 开启 Actions，保留 Windows CI
- 开启 Dependabot alerts 与 secret scanning（公开仓库可用时）

以上是工程与发布建议，不构成法律意见。如果计划商业分发或修改 Qt/PySide6 的链接方式，应进一步确认 LGPLv3 义务或考虑 Qt 商业许可。

