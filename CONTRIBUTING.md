# 上架插件

感谢你为 DeskOrder 做插件。这个仓库只是**索引**：插件代码、Release、Issue 都在你自己的仓库里。

> ⚠ 我们不做人工审核。合入 = 上架，不代表官方认可或检查过代码。请对自己发布的包负责。

## 1. 准备插件包

按 [PLUGIN-SPEC.md](PLUGIN-SPEC.md) 打包出 `<id>-<version>.dopkg`，并在应用里用「插件市场 → 从本地导入…」完整走一遍：

- 安装成功、`install.json` 正确；
- 启用后重启，组件还在、设置不丢；
- 禁用/卸载后组件显示占位、重装能恢复；
- 恶意包自测：zip 路径穿越、hash 不符、引用 `DeskOrder` 都应被拒。

## 2. 发 Release

- tag：`v<version>`（与 `plugin.json.version` 完全一致）
- 资产：`<id>-<version>.dopkg`（例如 `weather-1.2.0.dopkg`）
- 建议同时上传 `icon.png` / `preview-1.png` 并在 manifest 里引用仓库内路径

## 3. 改 `registry.json`

在 `plugins[]` 末尾加一条。最少字段：

```json
{
  "id": "yourname.weather",
  "kind": "widget",
  "name": { "zh": "天气挂件", "en": "Weather" },
  "summary": { "zh": "一句话说明。", "en": "One line." },
  "author": { "name": "Your Name", "github": "your-github" },
  "repo": "your-github/DeskOrder-Plugin-Weather",
  "version": "1.2.0",
  "apiVersion": 1,
  "minAppVersion": "1.0.25",
  "license": "MIT",
  "tags": ["weather"],
  "iconUrl": "https://raw.githubusercontent.com/your-github/DeskOrder-Plugin-Weather/v1.2.0/icon.png",
  "previewUrls": [],
  "downloadUrl": "https://github.com/your-github/DeskOrder-Plugin-Weather/releases/download/v1.2.0/weather-1.2.0.dopkg",
  "size": 184320,
  "sha256": "<64 位小写十六进制>",
  "downloads": 0,
  "publishedAt": "2026-11-07T00:00:00Z",
  "permissions": ["network"]
}
```

计算 size / sha256：

```powershell
(Get-Item .\weather-1.2.0.dopkg).Length
(Get-FileHash .\weather-1.2.0.dopkg -Algorithm SHA256).Hash.ToLowerInvariant()
```

## 4. 提 PR

- 标题：`plugin: <id> <version>`
- 只改 `registry.json`（除非你在修 CI/文档）
- CI 会校验：
  - JSON 合法、`schemaVersion == 1`、id 唯一且匹配正则
  - SemVer、`minAppVersion` 合法、`apiVersion` 支持
  - `sha256` 64 位、`downloadUrl` 为 https、资产可达且哈希一致
  - `kind=language` 时 `language.code/nativeName/coverage` 存在
  - `kind` 与 `apiVersion` 必须匹配：`widget` = 1、`zonebar` = 2、`tool` = 3、`integration` = 4，声明式（外观 / 语言）= 0；`apiVersion` 不得高于宿主当前版本
- CI 绿了就可以合；维护者只做合并，不做代码审计。

## 5. 更新版本

- 新版本必须大于已上架版本；
- 新开一行 PR 即可（CI 取 `max(version)`）；
- 权限新增（例如第一次加 `network`）时，用户端会二次确认；
- 已安装用户不会静默更新。

## 6. 下架 / 举报

- 作者：从 `registry.json` 删掉自己的条目并提 PR。
- 任何人：开 Issue 选「举报插件」，写清 id、版本、原因（恶意代码 / 冒充官方 / 侵权 / 无法使用）。
- 维护者可紧急从 registry 移除；已安装的文件不会被远程删除。

## 7. 提交前自查

- [ ] `plugin.json` 的 `id` / `version` / `kind` / `entry` 与包内文件一致
- [ ] 没有引用 `DeskOrder.dll` 或其它插件 DLL
- [ ] 没有 `.exe` / `.bat` / `.ps1` / 原生 DLL
- [ ] `README` 写清联网行为与数据落点（如果有）
- [ ] 图标 256×256、预览 16:10
- [ ] 在干净配置（`--data-root` 或新用户）上装一遍
