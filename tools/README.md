# tools

CI 和本地发布用的脚本。除 `jsonschema`（仅 `validate_schema.py` 用）外没有第三方依赖。

| 文件 | 用途 |
|---|---|
| `minisign_lite.py` | 无依赖的 minisign 兼容签名工具：`keygen` / `sign` / `verify` / `vectors` |
| `official.pub` | **官方公钥**（信任锚）。应用里硬编码的是同一把钥匙；私钥不在仓库里 |
| `lab-key/` | 自测台用的**测试密钥**（私钥公开，只用于 Debug 构建的跨实现校验，签不出可用发布物） |
| `validate_registry.py` | 校验 `registry.json`：结构、`blocked`、签名声明；`--check-assets` 校验哈希，`--check-signatures` 真正验签 |
| `validate_schema.py` | 用 JSON Schema 校验 `plugin.json` |
| `validate_language.py` | 校验语言包：key 白名单、占位符、`_plural` 复数段（类别/占位符/非空）、覆盖率；RTL 语言（`ar`/`he`/`fa`/`ur`…）允许 |
| `validate_appearance.py` | 校验外观包：材质范围、预设类型 |
| `export-host-keys.py` | 从 `i18n/source.zh.json` 导出 `host-keys.json`（语言包的 key 白名单） |
| `host-keys.json` | 宿主当前全部词条（996 条，CI 用） |
| `build-labs.ps1` | 构建示例 `.dopkg`（含 `tool-demo` / `integration-demo` / `lang-ar`）并回写 `registry.example.json` 的 size/sha；`-PluginApiDir` 指定 SDK 目录、`-SkipHostBuild` 跳过宿主构建 |
| `run-plugin-lab.ps1` | 跑宿主自测台（`--plugin-lab`） |
| `coverage.ps1` | 语言包覆盖率统计 |

## build-labs.ps1

构建 `hello-widget` / `crash-widget` / `bad-ref` / `tool-demo` / `integration-demo` 等示例到 `dist\`，再把 size/sha
写回 `registry.example.json`（占位符在 `registry.template.json`）。`tool-demo` 是 API v3
工具插件示例（`stamp` / `counter` 两条命令），产物为 `dist\tool-demo-1.0.0.dopkg`；
`integration-demo` 是 API v4 数据源插件示例（`demo` / `static` 两个媒体源），产物为
`dist\integration-demo-1.0.0.dopkg`，size/sha 回写 registry 的 integration 条目。

声明式示例里，`lang-ja` / `lang-ar` 只打包、不入 registry：`lang-ar` 是 **RTL + `_plural`**
语言包示例（阿拉伯语约 30 条词条 + 两个计数词条的六类复数形态），产物为
`dist\lang-ar-1.0.0.dopkg`，用于本地导入和宿主自测。

```powershell
# 常规：先构建仓库内宿主（生成 DeskOrder.PluginApi.dll），再构建示例并打包
powershell -NoProfile -ExecutionPolicy Bypass -File tools\build-labs.ps1

# worktree / CI：宿主已经单独构建过，跳过宿主构建并显式指定 SDK 输出目录
powershell -NoProfile -ExecutionPolicy Bypass -File tools\build-labs.ps1 `
    -SkipHostBuild `
    -PluginApiDir 'D:\...\DeskOrder\bin\Debug\net10.0-windows10.0.19041.0'
```

| 参数 | 说明 |
|---|---|
| `-SkipHostBuild` | 跳过 `dotnet build DeskOrder\DesktopZones.csproj`（worktree / CI 已构建宿主时用） |
| `-PluginApiDir` | 给 `tool-demo` / `integration-demo` 构建传 `-p:DeskOrderPluginApiDir=<dir>`；留空则用示例 csproj 里的默认相对路径 |

构建脚本外的示例 csproj 仍分别指向自己的 SDK 目录；插件作者发布前请把 `DeskOrderPluginApiDir`
改成自己下载的 `DeskOrder.PluginApi.dll` 所在目录。

## 签名发版流程

官方代码插件（`widget` / `zonebar` / `tool` / `integration`）**必须**签名，否则应用拒绝安装。
**官方公钥**已经硬编码在应用里（`Helpers/PluginTrust.cs` 的 `OfficialPublicKey`），与 `official.pub` 一致。

```bash
# 1) 签名（上游 minisign 或本仓库工具都可以；两者格式相同）
python tools/minisign_lite.py sign --key keys/official.key.json --file hello-widget-1.0.0.dopkg
#   → hello-widget-1.0.0.dopkg.minisig
#   上游等价命令：minisign -S -s official.key -m hello-widget-1.0.0.dopkg

# 2) 把 .dopkg 和 .dopkg.minisig 一起上传 Release

# 3) registry 条目里指向签名
#    "signatureUrl": ".../releases/download/v1.0.0/hello-widget-1.0.0.dopkg.minisig"
#    或者把整个 .minisig 内容内联进 "signature"

# 4) 本地/CI 验一遍
python tools/validate_registry.py --check-signatures registry.json
```

密钥生成：

```bash
python tools/minisign_lite.py keygen --out keys --name official
```

私钥 **绝不入库**：`keys/` 已在 `.gitignore` 里，正式私钥应放在密码管理器或 CI secret。
公钥轮换 = 改 `Helpers/PluginTrust.cs` 的常量 + 换 `official.pub` + 发版；旧签名会立刻失效（宁可拒装，不可误信）。
