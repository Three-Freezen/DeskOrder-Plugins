# 数据源示例（`integration` / API v4）

不画界面的数据源插件：向宿主注册「当前正在播放」的媒体源，播放器的属性面板「数据源」下拉里
选中后，播放器改用插件给的快照渲染，不再跟随系统媒体会话。这是数据源插件规范
（`kind=integration`、`apiVersion=4`、宿主 ≥ 1.2.0）的最小可运行示例。

目录：

```
IntegrationDemo.csproj   AssemblyName=IntegrationDemo；SDK 目录由 MSBuild 属性 DeskOrderPluginApiDir 决定
Plugin.cs                IDeskOrderPlugin -> host.Integrations.RegisterMediaSource(...) 注册两个源
manifest/plugin.json     kind=integration, apiVersion=4, minAppVersion=1.2.0
```

## 两个媒体源

| id | 显示名 | 行为 |
|---|---|---|
| `demo` | 演示播放器 | 3 首内置演示曲（Neon Skyline / Paper Planes / Sunrise Loop），按墙钟每 **10 秒**切一首；`IsPlaying=true`，位置走当前 10 秒窗口（0..9 秒），时长固定 3:00，来源应用 `DeskOrder Demo`；封面是每次加载时现生成的 96×96 PNG（纯色底 + 斜带 + 色块） |
| `static` | 固定示例 | 永远同一帧：`Title=Demo Track`、`Artist=DeskOrder`、`IsPlaying=false`、位置 0、时长 1:00、无封面 |

两个源在播放器里的键分别是 `three-freezen.integration-demo/demo` 与
`three-freezen.integration-demo/static`。

## 数据源契约要点

- `host.Integrations` 只在 `Initialize`（UI 线程）里可用；一个插件最多注册 **4** 个源。
- `PluginMediaSourceDescriptor`：`Id`（1..64 个 `[a-z0-9._-]`，插件内唯一）、`DisplayName`、
  可选 `Description`、必填 `Poll`。
- `Poll` 由宿主在**后台线程**约 1 秒轮询一次：必须快速返回（宿主 2 秒超时），**返回 null = 当前没有播放内容**；
  抛异常也不会影响宿主，按没有播放内容处理。
- `PluginMediaSnapshot`：`Title` / `Artist` / `Album` / `SourceApp` / `IsPlaying` / `Position` /
  `Duration` / 可选 `Artwork`（PNG/JPEG 字节，建议 ≤ 1.5 MB；宿主在 UI 线程解码，失败按无封面处理）。
- 因为 `Poll` 在后台线程，本示例在 `Initialize` 里预生成封面字节，Poll 只返回 `byte[]`；
  不要在那里创建/操作 WPF 成像对象。
- `Shutdown()` 里没有要收的东西：插件被禁用/卸载时宿主会自动移除它注册的源，播放器回退系统会话。

## 在播放器里选数据源

1. 新建一个媒体播放器组件；
2. 打开它的属性面板 →「播放与显示」→「数据源」；
3. 下拉里第一项是「系统媒体会话」，后面是两个插件源（显示为 `显示名 · 插件名`）；
4. 选中「演示播放器」后，播放器每秒读到 demo 源的最新快照（标题 / 封面 / 播放状态跟着变）；
5. 禁用或卸载插件后，该源的项消失，播放器自动回退系统媒体会话。

## 构建

需要先构建宿主，生成 `DeskOrder.PluginApi.dll`；然后用构建脚本指定 SDK 目录（worktree / CI 不用手改 csproj）：

```powershell
# 1) 构建宿主（在 DeskOrder 仓库根目录）
dotnet build DeskOrder\DesktopZones.csproj -c Debug -v q

# 2) 构建本示例，把 SDK 目录传给 MSBuild 属性
dotnet build plugin-community\samples\integration-demo\IntegrationDemo.csproj -c Release -v q `
    -p:DeskOrderPluginApiDir=D:\path\to\DeskOrder\bin\Debug\net10.0-windows10.0.19041.0
```

插件作者也可以直接改 `IntegrationDemo.csproj` 里 `DeskOrderPluginApiDir` 的默认值（默认指向仓库内的宿主输出目录）。

## 打包 / 自测

打包（`.dopkg` 根目录放 `plugin.json` / `icon.png`，DLL 放 `lib\`）。仓库脚本会顺带把 size/sha 写回
`registry.example.json` 的 integration 条目：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File plugin-community\tools\build-labs.ps1 `
    -SkipHostBuild -PluginApiDir D:\path\to\DeskOrder\bin\Debug\net10.0-windows10.0.19041.0
# -> plugin-community\dist\integration-demo-1.0.0.dopkg
```

自测：宿主内置 `--plugin-case=integration`，会把 `dist\integration-demo-1.0.0.dopkg` 装进隔离数据目录、
启用、重新加载，断言两个源来自真实 DLL、`demo` 源有标题 / 在播 / 时长 / 可解码封面，播放器选中该源后
属性面板下拉 ≥ 3 项并截图，禁用后源消失、播放器回退系统会话。

```powershell
DeskOrder.exe --plugin-lab=<dir> --plugin-case=integration --data-root=<dir>\data
```
