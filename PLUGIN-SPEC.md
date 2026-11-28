# DeskOrder 插件规范（v1）

本文是**作者向**说明。宿主侧设计见主仓库的《插件市场-初步方案.md》，这里只写“怎么做一个能装上的包”。

- 插件全部由社区制作，官方**不做代码审核**。
- 类型六种：`widget`（桌面组件）、`zonebar`（分区插件，API v2）、`appearance`（外观包）、`language`（语言包）、`tool`（工具插件，API v3）、`integration`（数据源，API v4）。
- 当前版本加载 **`widget` / `zonebar` / `tool` / `integration`** 四类代码插件；`appearance` / `language` 是声明式包（即时生效，不加载代码）。
- **一个包多类型**：代码类之间可以通过 `kinds` 组合（最多 4 种），一个包同时提供多种能力（见 §3.5）；声明式包保持单类型。
- **API v5**（宿主 ≥ 1.2.2）：`tool` 命令名与 `integration` 数据源名可以填 `PluginLocalizedText`（中/英，宿主按语言解析）；插件还可以通过 `host.Settings.Register(...)` 注册**由宿主渲染的设置页**（见 §3.6）。v5 只增不改，v1–v4 的插件零改动继续可用。

---

## 1. 包结构

`.dopkg` 就是一个 zip（扩展名不同），根目录必须有 `plugin.json`。

代码类（`widget` / `zonebar` / `tool` / `integration`）：

```
weather-1.2.0.dopkg
├─ plugin.json
├─ icon.png                256×256，透明底，≤256 KB
├─ preview-1.png           16:10，≤1.5 MB，最多 4 张（可选）
├─ README.md               （可选）
├─ LICENSE                 （可选）
├─ i18n/zh.json, en.json   （可选，插件自己的词条）
└─ lib/Weather.dll         入口 + 自带托管依赖
```

声明式（`appearance` / `language`）见第 7 节。

**允许的扩展名**：`.dll` `.png` `.jpg` `.jpeg` `.json` `.md` `.txt` `.ico`，以及无扩展名的 `LICENSE`。
**不允许**：`.exe` `.msi` `.bat` `.ps1` `.lnk`、原生 DLL。
**限制**：压缩包 ≤ 50 MB；解压后 ≤ 200 MB；条目 ≤ 512；单文件 ≤ 100 MB；压缩比 ≤ 200；路径不允许 `..`、绝对路径、盘符。

---

## 2. `plugin.json`

```json
{
  "schemaVersion": 1,
  "id": "three-freezen.weather",
  "name": { "zh": "天气挂件", "en": "Weather" },
  "summary": { "zh": "桌面实时天气。", "en": "Live desktop weather." },
  "description": { "zh": "更长的介绍，最多 4000 字。", "en": "Longer description." },
  "version": "1.2.0",
  "author": { "name": "Three-Freezen", "github": "Three-Freezen" },
  "repo": "Three-Freezen/DeskOrder-Plugin-Weather",
  "license": "Apache-2.0",
  "homepage": "https://github.com/Three-Freezen/DeskOrder-Plugin-Weather",
  "kind": "widget",
  "apiVersion": 1,
  "minAppVersion": "1.0.25",
  "entry": { "assembly": "lib/Weather.dll", "type": "Weather.WeatherPlugin" },
  "widgets": [
    {
      "id": "weather",
      "name": { "zh": "天气挂件", "en": "Weather" },
      "defaultWidth": 320,
      "defaultHeight": 180
    }
  ],
  "permissions": ["network"],
  "icon": "icon.png",
  "previews": ["preview-1.png"]
}
```

| 字段 | 必填 | 说明 |
|---|---|---|
| `schemaVersion` | ✅ | 固定 `1` |
| `id` | ✅ | `^[a-z0-9][a-z0-9.-]{2,63}$`，建议 `作者.功能` |
| `name` / `summary` | ✅ | 至少一种语言；summary ≤ 80 字 |
| `version` | ✅ | SemVer，与 git tag 一致 |
| `author.github` | ✅ | 官方标记据此判定（见第 6 节） |
| `repo` | ✅ | `owner/name` |
| `license` | ✅ | SPDX |
| `kind` | ✅ | `widget` / `zonebar` / `appearance` / `language` / `tool` / `integration`；`zonebar` 需 `apiVersion` ≥ `2`，`tool` 需 ≥ `3`，`integration` 需 ≥ `4` |
| `kinds` | ⬜ | 一个包多类型：完整能力集合（1–4 个，`kinds[0]` 必须等于 `kind`），见 §3.5 |
| `apiVersion` | 代码类 ✅ | 按类型填：`widget` 填 `1`、`zonebar` 填 `2`、`tool` 填 `3`（要本地化名 / 设置页时填 `5`）、`integration` 填 `4`（要本地化名 / 设置页时填 `5`）；声明式填 `0`；多类型包取各能力要求的最大值（见 §3.5）。必须 ≤ 宿主当前版本（当前 **5**） |
| `minAppVersion` | ✅ | 低于此版本的宿主拒绝安装 |
| `entry` | 代码类 ✅ | 入口 DLL + 实现 `IDeskOrderPlugin` 的类型 |
| `widgets` | `widget` ✅ | 1–8 项 |
| `permissions` | ⬜ | `network` / `storage` / `notifications` |

`permissions` **不是沙箱**：插件与宿主同进程、同用户权限。它只用于安装前告知。

---

## 3. 代码插件 SDK

1. 引用 `DeskOrder.PluginApi.dll`（从插件模板或主仓库 Release 下载）；**不要**引用 `DeskOrder.dll`，安装时引用审计会拒绝。
2. 目标框架：`net10.0-windows10.0.19041.0`，`UseWPF=true`。
3. 实现 `IDeskOrderPlugin`：

```csharp
using DeskOrder.PluginApi;

public sealed class WeatherPlugin : IDeskOrderPlugin
{
    public void Initialize(IPluginHost host)
    {
        host.Widgets.Register(new PluginWidgetDescriptor
        {
            Id = "weather",
            DisplayName = "Weather",
            DefaultSize = new System.Windows.Size(320, 180),
            CreateContent = ctx =>
            {
                var text = new System.Windows.Controls.TextBlock
                {
                    Text = ctx.Settings.Get("city", "Shanghai"),
                    Foreground = ctx.Foreground
                };
                return text;
            }
        });
    }

    public void Shutdown() { }
}
```

### 契约

- `Initialize` 在 UI 线程调用；抛异常 = 加载失败（宿主记录并禁用）。
- 不要创建 `Window`；只返回内容元素，窗口/拖动/圆角由宿主负责。
- 所有回调都在 UI 线程；自己的后台线程请回到 `Application.Current.Dispatcher`。
- 每个组件实例有独立的 `ctx.Settings`（键值字符串），持久化到 `SettingsJson`。
- `ctx.SaveSettings()` 立即落盘（宿主有 300ms 防抖）。
- `ctx.Notify(title, body)` 走托盘气泡，标题会自动带插件名。
- `Shutdown` 可能会在禁用/退出时调用；不要做 UI。

### 崩溃兜底

- 加载前宿主写 `.loading` 标记，成功才删除。
- 标记残留 → 记一次崩溃，下次启动不加载；连续两次自动禁用。
- `--safe-mode` / `--no-plugins` 本次不加载任何插件。

---

## 3.1 分区插件（`zonebar`，API v2）

`kind: "zonebar"` 的分区插件给分区延伸能力：宿主负责坞窗口、四边吸附、自动隐藏、展开/收起、拖入吸收和分区安全；插件只画内容。当前实现的形态是「贴边分区坞」——插件只画芯片条（宿主下发的 42 DIP 命中区 + 30 DIP 图标 + 12 DIP 长边内边距，与原生快捷栏同一把尺子）。

```jsonc
{
  "kind": "zonebar",
  "apiVersion": 2,
  "minAppVersion": "1.0.27",
  "entry": { "assembly": "lib/ZoneBay.dll", "type": "Vendor.ZoneBay.Plugin" },
  "zoneBar": { "id": "default", "name": { "zh": "分区坞", "en": "Zone Bay" }, "icon": "icon.png" },
  "permissions": ["zones.read", "zones.control"]
}
```

- 入口类型实现 `IDeskOrderPlugin`；`Initialize` 里调 `host.ZoneBays.Register(...)`。
- `CreateContent` 返回芯片条（可空，宿主有兜底）；`PluginZoneBayContext.Zones` 提供 `Chips/Toggle/Expand/Collapse/HoverEnter/HoverLeave/OpenMenu/BeginChipDrag/EndChipDrag`。`Bar.Settings` 下发 `ChipSize/ChipGap/IconSize/ChipFill/ChipHoverFill/ChipBorder/ChipCornerRadius`，插件不要写死 36×36。
- **芯片居中**：芯片条按内容在坞里居中（宿主兜底条也是居中），不要左对齐。
- **右键分工**：芯片右键 → 该分区的原生菜单（`Zones.OpenMenu`）；坞主体右键 → 坞菜单。插件不要自己伪造坞菜单。
- **拖动**：芯片按下后移动超过阈值时调 `Zones.BeginChipDrag(zoneId, chip)`，松开调 `Zones.EndChipDrag()`。宿主接管跟随影子，并按落点决定「坞内换位」还是「拖出变回桌面 36×36 恢复按钮」，插件不用自己算坐标。
- 只能读取分区列表/状态、请求展开/收起；**不能**修改分区内容、读写文件或建自己的桌面窗口。
- 插件被禁用/卸载时宿主会把坞内分区放回桌面（36×36 恢复按钮），不会丢分区。
- 四边（上/下/左/右）、组合分区标签栏、多显示器（每屏 DPI）、同边多坞叠放都由宿主处理；插件按 `Bar.IsVertical` 切换横/纵排布即可。示例见 `samples/zone-bay/`。

### 3.2 装好之后怎么用

- `widget`：插件安装并在「插件市场 → 已安装」里启用后，到侧栏「组件 → 插件组件」点「新建组件」创建桌面组件；插件市场「已安装」行上的「新建组件」是同一入口。
- `zonebar`：安装启用后，侧栏「分区」组出现「分区坞」入口，把最小化的分区恢复按钮收进贴边坞。
- `tool`：安装启用并重启后，命令自动出现在托盘 / 面板 / 分区右键的「插件工具」子菜单；给命令配全局热键在侧栏「插件 → 插件工具」页（见 §3.3）。
- `integration`：安装启用并重启后，媒体播放器（律动条 / 唱片机）属性面板 →「播放与显示」→「数据源」下拉里会出现该插件注册的媒体源，显示为「源名 · 插件名」；选中后播放器改用插件数据渲染，见 §3.4。

## 3.3 工具插件（`tool`，API v3）

`kind: "tool"` 的工具插件不画界面，只往宿主已有的菜单里加命令：托盘菜单、面板（快捷面板）右键菜单、分区右键菜单各有一个「插件工具」子菜单，菜单项标题是「插件名 · 命令名」。命令本身不声明热键：**任意已启用的命令都可以由用户在应用里分配全局热键**，与它出现在哪些菜单无关。

```jsonc
{
  "kind": "tool",
  "apiVersion": 3,
  "minAppVersion": "1.1.0",
  "entry": { "assembly": "lib/QuickActions.dll", "type": "Vendor.QuickActions.Plugin" }
}
```

入口类型同样实现 `IDeskOrderPlugin`；`Initialize` 里调 `host.Tools.Register(...)`，每个插件最多 **16 条**命令（API v3 新增的 `IPluginHost.Tools` / `IPluginTools`）。

API v5 起命令可以填可选的 `LocalizedDisplayName`（`PluginLocalizedText`，中/英）：宿主的菜单、插件工具页、执行失败提示都按当前语言解析；不填（或只填一种语言时另一种语言）回退旧的 `DisplayName`，所以 v3/v4 的写法完全不用改。设置页见 §3.6（`host.Settings.Register(...)`）。

最小可运行示例（注册一条命令，写插件级 `Settings` 并 `Notify`）：

```csharp
using System;
using System.Threading.Tasks;
using DeskOrder.PluginApi;

public sealed class QuickActionsPlugin : IDeskOrderPlugin
{
    public void Initialize(IPluginHost host)
    {
        host.Tools.Register(new PluginToolCommand
        {
            Id = "rename-by-date",
            DisplayName = "按日期重命名",
            Description = "把选中的文件按修改日期重命名",
            Menus = PluginToolSurface.Tray | PluginToolSurface.Panel | PluginToolSurface.Zone,
            Execute = ExecuteAsync
        });
    }

    private static Task ExecuteAsync(PluginToolContext ctx)
    {
        // Settings 是插件级键值存储（所有命令共享，不是某个组件实例的）
        var pattern = ctx.Settings.Get("pattern", "yyyy-MM-dd");
        ctx.Log.Info($"执行 {ctx.CommandId}（来源 {ctx.Source}），规则 {pattern}");
        ctx.Settings.Set("lastRun", DateTime.Now.ToString("O"));
        ctx.Notify("按日期重命名", "已完成");
        return Task.CompletedTask;
    }

    public void Shutdown() { }
}
```

### 契约

- `IPluginHost.Tools`：API v3 新增，`IPluginTools` 只有 `Register(PluginToolCommand)`；在 `Initialize` 里调用。

```csharp
// 除 Tools / Settings 外的已有成员略（API v5 的完整接口见 §3.6）
public interface IPluginHost
{
    IPluginStorage Storage { get; }                 // 插件级键值存储（设置值也用这份文件）
    IPluginTools Tools { get; }                     // API v3
    IPluginSettings Settings { get; }               // API v5：注册由宿主渲染的设置页
}

public interface IPluginTools
{
    void Register(PluginToolCommand command);   // Initialize 里调用；每插件最多 16 条
}

public interface IPluginSettings
{
    void Register(PluginSettingsSchema schema); // Initialize 里调用；每插件最多 1 个 schema
}
```

- `PluginToolCommand`：
  - `Id`：插件内唯一，≤ 64 字符，只允许 `a-z0-9._-`；
  - `DisplayName`：菜单显示名，宿主原样显示；菜单项标题为「插件名 · 命令名」；
  - `LocalizedDisplayName?`：API v5 可选，`PluginLocalizedText`（`Zh` / `En`）。填了之后宿主按当前语言解析，未知语言回退英文 → 中文；为 null / 解析为空时回退 `DisplayName`。只影响**显示**，不影响 `Id` / 热键 / `Execute`；
  - `Description?`：菜单项 ToolTip；
  - `Menus`：`PluginToolSurface` 旗标，默认 `Tray`，可以组合：`Tray` / `Panel` / `Zone` 决定出现在哪些菜单；
  - `Execute`：`Func<PluginToolContext, Task>`，宿主在 **UI 线程**调用并 try/catch；命令失败只会托盘通知「执行失败」并记日志，**不会崩宿主**。
- `PluginToolSurface.Hotkey` **不是菜单旗标**：它只作为 `PluginToolContext.Source` 的取值，表示「这次是全局热键触发的」；写进 `Menus` 没有意义，菜单构建会忽略。热键分配见下文，与 `Menus` 无关。
- `PluginToolContext`：
  - `PluginId` / `CommandId`：当前插件与命令；
  - `Source`：触发位置 `Tray` / `Panel` / `Zone` / `Hotkey`；
  - `Settings`：插件级键值存储（与组件实例的 Settings 不同）；
  - `Ui` / `Log`：主题刷、字体、日志；
  - `Notify(title, body)`：托盘气泡，标题自动带插件名。

违反上述规则（`Id` 非法或重复、`DisplayName` 为空、命令超过 16 条）时 `Register` 抛异常，宿主按插件加载失败处理。

### 菜单出现位置

`Menus` 决定命令出现在哪几处（默认 `Tray`），可组合：

| 旗标 | 命令出现的位置 |
|---|---|
| `Tray` | 托盘菜单 →「插件工具」子菜单 |
| `Panel` | 面板（快捷面板）右键菜单 →「插件工具」子菜单 |
| `Zone` | 分区右键菜单 →「插件工具」子菜单 |

菜单项标题统一为「插件名 · 命令名」，`Description` 作为 ToolTip。`PluginToolSurface` 里另有 `Hotkey`，它不是菜单旗标，只作为 `Source` 的取值（见下）。

### 全局热键

命令本身不声明热键，能不能分配也与 `Menus` 无关：任意已启用插件的命令都能被分配全局热键。应用侧栏「插件」组有「插件工具」页，列出这些命令，每条可以分配 / 清除一个全局热键；配置存在 `AppConfig.PluginToolHotkeys`，重启后恢复。热键触发时 `Source = Hotkey`。

### 限制与签名

- `tool` 是**代码类**：官方包必须带 minisign 签名（见第 6 节），社区包可选；
- 包结构与其它代码类相同：`plugin.json` + `icon.png` + `lib/<assembly>.dll`，`entry` 指向实现 `IDeskOrderPlugin` 的类型；安装 / 启用 / 更新同样**重启生效**；
- 只做「命令入口」：不能常驻桌面 UI（要常驻用 `widget`），不能修改内置组件内部状态，不能改分区 / 面板 / 播放器数据；
- `Execute` 在 UI 线程上执行，不要在里面同步阻塞；耗时任务请自己开后台线程，碰 UI 前先回到 UI 线程。

## 3.4 数据源（`integration`，API v4）

`kind: "integration"` 的数据源插件不画界面，只向宿主提供**数据**，由宿主已有的组件消费。v1.2 的首个契约是**媒体源**：把「当前正在播放」的内容接进媒体播放器（律动条 / 唱片机）。

```jsonc
{
  "kind": "integration",
  "apiVersion": 4,
  "minAppVersion": "1.2.0",
  "entry": { "assembly": "lib/NowPlaying.dll", "type": "Vendor.NowPlaying.Plugin" }
}
```

入口类型实现 `IDeskOrderPlugin`；`Initialize` 里调 `host.Integrations.RegisterMediaSource(...)` 注册源。最小示例（注册一个源，`Poll` 返回演示快照）：

```csharp
using System;
using DeskOrder.PluginApi;

public sealed class NowPlayingPlugin : IDeskOrderPlugin
{
    static readonly TimeSpan TrackLength = TimeSpan.FromMinutes(3);
    int _seconds;

    public void Initialize(IPluginHost host)
    {
        host.Integrations.RegisterMediaSource(new PluginMediaSourceDescriptor
        {
            Id = "player",
            DisplayName = "我的播放器",
            Description = "来自插件当前正在播放的曲目",
            Poll = Poll
        });
    }

    // 宿主在后台线程约 1 秒轮询一次：快速返回、不要碰 WPF 对象/UI 线程。
    PluginMediaSnapshot? Poll()
    {
        _seconds = (_seconds + 1) % (int)TrackLength.TotalSeconds;
        return new PluginMediaSnapshot
        {
            Title = "Neon Skyline",
            Artist = "DeskOrder Demo",
            Album = "Demo Sessions",
            SourceApp = "DeskOrder Demo",
            IsPlaying = true,
            Position = TimeSpan.FromSeconds(_seconds),
            Duration = TrackLength,
            Artwork = null          // 也可以返回 PNG / JPEG 字节
        };
    }

    public void Shutdown() { }
}
```

### 契约

```csharp
public interface IPluginHost
{
    IPluginIntegrations Integrations { get; }   // API v4 新增
    IPluginSettings Settings { get; }           // API v5 新增：注册由宿主渲染的设置页
}

public interface IPluginIntegrations
{
    void RegisterMediaSource(PluginMediaSourceDescriptor descriptor);   // Initialize 里调用；每插件最多 4 个源
}

public sealed class PluginMediaSourceDescriptor
{
    public required string Id { get; init; }            // 1..64 个 [a-z0-9._-]，插件内唯一
    public required string DisplayName { get; init; }   // 「数据源」下拉里的显示名（回退值，宿主原样显示）
    public PluginLocalizedText? LocalizedDisplayName { get; init; } // API v5：中/英显示名，宿主按语言解析
    public string? Description { get; init; }           // 可选说明（暂未展示）
    public required Func<PluginMediaSnapshot?> Poll { get; init; }
}

public sealed class PluginMediaSnapshot
{
    public string Title { get; init; } = "";
    public string Artist { get; init; } = "";
    public string Album { get; init; } = "";
    public string SourceApp { get; init; } = "";        // 来源应用名，可空
    public bool IsPlaying { get; init; }
    public TimeSpan Position { get; init; }
    public TimeSpan Duration { get; init; }
    public byte[]? Artwork { get; init; }               // PNG / JPEG 字节，建议 ≤ 1.5 MB
}
```

`PluginMediaSnapshot` 字段：

| 字段 | 必填 | 说明 |
|---|---|---|
| `Title` / `Artist` / `Album` | ⬜ | 曲目信息，空串按无内容显示 |
| `SourceApp` | ⬜ | 来源应用名，可空；播放器可以显示来源 |
| `IsPlaying` | ⬜ | 播放 / 暂停状态 |
| `Position` / `Duration` | ⬜ | 当前播放器只存契约、不渲染进度（播放器没有进度条），先给后续版本留位 |
| `Artwork` | ⬜ | 封面字节：PNG / JPEG，建议 ≤ 1.5 MB；返回 `null` = 无封面 |

### 规则

- `Id` 为 1–64 个 `[a-z0-9._-]`，插件内唯一；最终键是 `<插件 id>/<源 id>`（写进播放器配置）。
- `DisplayName` 是属性面板「数据源」下拉里的名字（宿主原样显示，作为旧插件 / 解析为空时的回退值）；API v5 可以再填 `LocalizedDisplayName`（`PluginLocalizedText`），宿主按当前语言解析，未知语言回退英文 → 中文。
- 每插件最多 **4** 个源；非法 id / 空 `DisplayName` / 空 `Poll` / 重名 / 超量时 `RegisterMediaSource` 抛异常，宿主按插件加载失败处理。
- `Poll` 由宿主在**后台线程**按需轮询（约 1 秒一次），必须快速返回：宿主 **2 秒超时**，超时或抛异常都按「本次没有播放内容」处理并记日志，不会崩宿主。返回 `null` = 当前没有内容。
- 因为 `Poll` 在后台线程，**不要**在里面创建或操作 WPF 成像对象；封面请返回普通 `byte[]`（可在 `Initialize` 里预生成）。宿主在 UI 线程解码并冻结，坏图按无封面处理。
- 插件被禁用 / 卸载 / 更新时宿主自动移除它的源，不需要在 `Shutdown` 里手动注销。
- 安装 / 启用 / 更新与其它代码类一致：**重启生效**；官方包必须带 minisign 签名（见第 6 节）。

### 用户在播放器里选数据源

1. 新建一个媒体播放器（律动条或唱片机）；
2. 打开它的属性面板 →「播放与显示」→「数据源」；
3. 下拉第一项是「系统媒体会话」，后面是每个已启用插件注册的源（显示 `源名 · 插件名`）；
4. 选中插件源后，播放器用快照渲染标题 / 艺术家 / 专辑 / 封面与播放状态，不再跟随系统会话；
5. 「数据源」与「跟随的应用」互斥：选一个会清空另一个；
6. 插件源找不到（插件被禁用 / 卸载）或这一轮没有内容（`Poll` 返回 `null`）时，播放器自动回退系统媒体会话；
7. **只读数据源**：选中插件源时，播放 / 暂停 / 上一首 / 下一首仍作用于系统媒体会话，插件不参与控制。

### 限制

- 只能提供媒体数据，**不能画 UI**（要界面用 `widget`），也不能改播放器 / 面板 / 分区等宿主的内部状态；
- 当前只有「媒体源」一种数据源，天气 / 日历 / 股票等类型留待后续版本；
- `Poll` 会被周期调用，不要在里面对外做重活或长时间阻塞；需要联网请声明 `network` 权限；
- 示例：`samples/integration-demo`（`demo` 演示播放器 + `static` 固定示例，带生成封面）。

## 3.5 一个包多类型（`kinds`）

一个代码插件可以同时提供多种能力：`widget` / `zonebar` / `tool` / `integration` 之间可以
**任意组合**（最多 4 种），一个包、一次安装、一次重启同时提供。声明式包（`language` /
`appearance`）保持单类型，不能与代码类混装。

```jsonc
{
  "kind": "widget",                 // 必填的「主类型」，决定市场卡片/已安装行的主标签
  "kinds": ["widget", "tool"],      // 可选：完整能力集合，kinds[0] 必须等于 kind
  "apiVersion": 4,                  // 取所有能力要求的最大值（widget=1 / zonebar=2 / tool=3 / integration=4）
  "entry": { "assembly": "lib/QuickClock.dll", "type": "Vendor.QuickClock.Plugin" },
  "widgets": [
    { "id": "clock", "name": { "zh": "时钟", "en": "Clock" }, "defaultWidth": 300, "defaultHeight": 160 }
  ]
}
```

### 规则

- `kind` 仍是必填；`kinds` 一旦设置就是**完整集合**（含 `kind`），1–4 个；
- 每个元素必须是合法类型，不允许重复（大小写不敏感），`kinds[0]` 必须等于 `kind`；
- 代码类之间任意组合；**不允许**声明式与代码类混装；声明式包只能不写 `kinds`
  或写 `["<kind>"]`；
- 每种能力按自己的要求校验：含 `widget` → `widgets` 1–8 个且 id 唯一；含 `zonebar` →
  声明 `zoneBar` 且 `apiVersion >= 2`；含 `integration` → `apiVersion >= 4`；
- `apiVersion` 必须 ≥ 所有能力的最低要求，且 ≤ 宿主当前插件 API 版本（当前 4）；
- registry 条目的 `kinds` 与包内 manifest 必须**完全一致**（集合相等，顺序无关），
  否则安装器拒装；非法 `kinds` 的市场条目会被整条丢弃。

### 运行时

宿主对任何代码插件都会发布 `host.Widgets` / `host.ZoneBays` / `host.Tools` /
`host.Integrations` 四个注册表，所以两类能力都在**同一个 `Initialize`** 里注册即可：

```csharp
public void Initialize(IPluginHost host)
{
    host.Widgets.Register(new PluginWidgetDescriptor { /* ... */ });
    host.Tools.Register(new PluginToolCommand { /* ... */ });
}
```

- 市场卡片 / 详情 / 已安装行显示全部类型（如「桌面组件 + 工具插件」）；
- 类型筛选命中任一能力即显示；详情「内容与能力」区逐条列出能力（已加载时带运行时计数）；
- 更新到新增能力的版本时，更新弹窗会提示「新版本新增能力：…」，但不额外增加勾选门槛
  （权限变化仍按 §6.2）；
- 示例：`samples/multikind-demo`（`widget` + `tool`，`kinds: ["widget", "tool"]`，API v4）。

## 3.6 插件设置（API v5）

API v5 起，代码插件可以在 `Initialize` 里注册**一份**设置 schema，由宿主设置页统一渲染（应用「设置 → 插件 → 插件设置…」），插件自己不需要画任何界面。字段类型四种：`Toggle` / `Text` / `Int` / `Choice`。

### 契约

```csharp
public interface IPluginHost
{
    IPluginSettings Settings { get; }               // API v5
    IPluginStorage Storage { get; }                 // 设置值与其它插件数据同一份文件
}

public interface IPluginSettings
{
    void Register(PluginSettingsSchema schema);     // Initialize 里调用；每插件最多 1 个
}

public sealed class PluginSettingsSchema
{
    public required PluginLocalizedText Title { get; init; }
    public List<PluginSettingField> Fields { get; } = new();     // 最多 20 个
    public Action<string, string>? Changed { get; init; }        // key, newValue（UI 线程，保存后回调）
}

public sealed class PluginSettingField
{
    public required string Key { get; init; }          // ^[a-z0-9][a-z0-9._-]{0,63}$
    public required PluginSettingKind Kind { get; init; }
    public required PluginLocalizedText Label { get; init; }
    public PluginLocalizedText? Hint { get; init; }
    public string DefaultValue { get; init; } = "";
    public int? Min { get; init; }                     // 仅 Int
    public int? Max { get; init; }                     // 仅 Int
    public List<PluginSettingChoice>? Choices { get; init; }     // 仅 Choice
}

public enum PluginSettingKind { Toggle, Text, Int, Choice }

public sealed class PluginSettingChoice
{
    public required string Value { get; init; }
    public required PluginLocalizedText Label { get; init; }
}

public sealed class PluginLocalizedText
{
    public string? Zh { get; init; }
    public string? En { get; init; }
    public bool HasAny { get; }
    public string Get(string language);                // zh 优先中文；其它语言英文 → 中文 → 空串
    public static PluginLocalizedText From(string? zh, string? en);
}
```

### 规则

- 每个插件最多 **1 个 schema、20 个字段**；`Key` 必须匹配 `^[a-z0-9][a-z0-9._-]{0,63}$` 且在 schema 内唯一。
- `Title` / `Label` / `Choice.Label` 至少要一种语言有文本。以下情况 `Register` 抛异常，宿主按该插件加载失败处理（与 `host.Tools` / `host.Integrations` 的注册失败一致）：`Kind` 无效、`Choices` 为空、`Choice.Value` 重复、`Int` 的 `Min > Max`、`Toggle` 的 `DefaultValue` 不是 `"true"` / `"false"`、`DefaultValue` 不是 `Choice` 的候选值。
- `Int` 的 `DefaultValue` 留空 = `Min`（没有 `Min` 则 0）；`Text` 的 `DefaultValue` 原样保存（空串是合法的「清空」值），宿主限制 4096 字符。
- 宿主设置页在**数字框失焦**和**保存**时都校验范围；任何一个字段非法都会阻止保存（不会写入半套值）。

### 存储与 `Changed`

- 所有值写进**插件级存储**（与 `IPluginHost.Storage` / 工具命令的 `ctx.Settings` 同一份 `settings.json`），键 = `settings.<fieldKey>`：

```json
{
  "settings.suffix": " · 实验室",
  "settings.uppercase": "true",
  "settings.format": "long"
}
```

- 值为字符串：`Toggle` 是 `"true"` / `"false"`，`Int` 是十进制字符串，`Choice` 是候选的 `Value`。
- 插件在加载时用 `host.Storage.Get("settings.xxx", 默认值)` 读初值；用户保存后宿主会 `Flush`，并在 **UI 线程**按字段回调 `Changed(key, newValue)`（只对值确实变化的字段），插件据此更新内存状态。
- 插件的其它存储键（如 `runs` / `last_run`）与 `settings.*` 互不影响。
- 没有注册 schema 的插件不受影响；没有任何 schema 时「插件设置…」按钮置灰。

### 示例

完整可运行示例见 `samples/tool-settings-demo`。最小片段：

```csharp
public void Initialize(IPluginHost host)
{
    var suffix = host.Storage.Get("settings.suffix", " - DeskOrder");

    host.Settings.Register(new PluginSettingsSchema
    {
        Title = PluginLocalizedText.From("时间戳设置", "Timestamp settings"),
        Changed = (key, value) => host.Log.Info($"{key} = {value}"),
        Fields =
        {
            new PluginSettingField
            {
                Key = "suffix",
                Kind = PluginSettingKind.Text,
                Label = PluginLocalizedText.From("后缀", "Suffix"),
                DefaultValue = " - DeskOrder"
            },
            new PluginSettingField
            {
                Key = "uppercase",
                Kind = PluginSettingKind.Toggle,
                Label = PluginLocalizedText.From("转大写", "Uppercase"),
                DefaultValue = "false"
            },
            new PluginSettingField
            {
                Key = "format",
                Kind = PluginSettingKind.Choice,
                Label = PluginLocalizedText.From("格式", "Format"),
                DefaultValue = "iso",
                Choices = new List<PluginSettingChoice>
                {
                    new() { Value = "iso", Label = PluginLocalizedText.From("完整", "Full") },
                    new() { Value = "short", Label = PluginLocalizedText.From("仅时分", "Time only") }
                }
            }
        }
    });
}
```

## 4. 外观包（P1）

```
material3-1.0.0.dopkg
├─ plugin.json
├─ icon.png
├─ preview-1.png
├─ presets/zone-dark.json
├─ presets/panel-glass.json
└─ materials/material3.json
```

```json
"kind": "appearance",
"apiVersion": 0,
"payload": {
  "materials": ["materials/material3.json"],
  "presets": [
    { "kind": "zone", "file": "presets/zone-dark.json" },
    { "kind": "panel", "file": "presets/panel-glass.json" }
  ]
}
```

预设 JSON 必须是**纯数据**；不允许脚本/公式。

材质文件（数组，或 `{ "materials": [ ... ] }`）：

```json
{ "materials": [
  {
    "id": "aurora.sky",
    "name": { "zh": "极光·天青", "en": "Aurora Sky" },
    "backdrop": "acrylic",
    "blur": 26,
    "grain": 0.06,
    "tint": 52,
    "luminosity": 112
  }
] }
```

规则：

- `id` 小写字母/数字/`.`/`-`，2–32 字符，包内唯一；安装后 key 为 `pack:<插件 id>:<材质 id>`。
- `backdrop`：`acrylic`（DWM 亚克力 + 经典模糊）或 `blur`（平滑模糊）。
- `blur` 0–60、`tint` 0–100、`luminosity` 0–150、`grain` 0–0.3；越界直接拒装。
- 一个包最多 32 套材质、32 张预设，单个 JSON ≤ 2 MB。
- 预设的 `kind` 支持 `zone` / `panel` / `sticky` / `clock` / `calendar` / `dock` / `media`；文件里的 `Kind` 必须与声明一致（`media` 接受律动条/唱片机两种）。
- 安装后材质出现在「外观 → 材质」下拉框，预设复制进 `Presets\<kind>\` 并出现在对应「加载预设」列表；**不会自动改现有分区/组件**。
- 停用外观包 = 材质与预设一起从列表消失；重新启用会重新导入。卸载会按 `SourcePackId` 清掉导入的预设。
- 材质与内置材质一样只在「壁纸采样」渲染方案下生效；DWM 方案下沿用模型里保存的滑块参数。
- 示例：`samples/appearance-aurora`（3 材质 + 2 预设）、`samples/appearance-bad`（参数越界/预设类型不符，应被拒）。

### 4.1 指针面盘（`payload.faces`）

外观包可以只提供指针面盘，也可以与材质/预设混装。安装并启用后，每个时钟的
「属性 → 指针样式」下拉会出现这些面盘；停用/卸载时时钟回退内置经纬，模型里的
面盘 key 保留。

```json
"payload": {
  "faces": [
    { "id": "orbit", "name": { "zh": "轨道", "en": "Orbit" }, "file": "faces/orbit.json" }
  ]
}
```

- `id`：小写字母/数字/`.`/`-`，2–32 字符，包内唯一；安装后 key 为
  `pack:<插件 id>:<面盘 id>`。
- `file` / `preview`：包内相对路径；面盘 JSON ≤ 2 MB，最多 16 个面盘。
- 面盘 JSON 是**纯数据矢量图**，宿主用 WPF `Geometry.Parse` 和基础画刷绘制；不执行
  代码、不加载 XAML、不支持 SVG filter/脚本。
- 坐标系固定为 220×220。`centerX/centerY` 是宿主旋转指针的中心（设计稿通常是
  `120,130`）；`offsetX/offsetY` 把所有图形平移到面盘中心（240×260 设计稿通常
  `-10,-20`）。
- `layers` / `overlays`：静态层 / 指针上方层，支持 `path`、`circle`、`line`、`text`；
  `text` 用 `x` / `y` 指定基线位置。
- `fill`/`stroke` 支持 `#RRGGBB`、`#AARRGGBB`、`token:ink`、`token:accent`、
  `token:signal`、`grad:<id>`、`none`。
- `gradients`：`linear`/`radial`，2–8 个停止点；坐标是**设计稿坐标**（通常是
  240×260 卡片里 220×220 面盘区域的坐标），宿主再按 `offsetX/offsetY` 平移到面盘中心。
- `hands.hour` / `hands.minute`：`data` 为指向 12 点的 SVG path data，宿主按时间旋转。
- `hands.second.mode`：
  - `rotate`：普通旋转秒针（`hand.data` 指向 12 点）；
  - `orbitArc`：02 轨道的秒弧（`radius` / `stroke` / `dotRadius`）；
  - `dot`：05 留白的巡游光点（`radius` / `dotRadius` / `trailDegrees` 可选）；
  - `none`：不画秒针。
- 宿主有颜色 token 映射：`ink` → 主体内容颜色，`accent` → 强调色，`signal` → 秒针颜色；
  面盘专属固定色可直接写十六进制。
- 示例：`samples/appearance-clockfaces`（4 个面盘，纯数据、无签名）。

### 4.2 像素律动（`payload.visualizers`）

外观包可以给播放器「律动模式」带进几套像素外观。安装并启用后，播放器属性面板的
「律动条样式 → 律动样式」里会出现这些样式；停用/卸载时播放器回退内置律动条。

```json
"payload": {
  "visualizers": [
    { "id": "led-matrix", "name": { "zh": "点阵电平", "en": "LED Matrix" },
      "file": "visualizers/led-matrix.json" }
  ]
}
```

- `id`：小写字母/数字/`.`/`-`，2–32 字符，包内唯一；安装后 key 为
  `pack:<插件 id>:<样式 id>`。一个包最多 **8** 个样式。
- `file` / `preview`：包内相对路径；单个样式 JSON ≤ **128 KB**。
- **风格是宿主实现的，包里只能调参数**（和面盘"只能画 path/circle/line/text"同一思路）：
  `style` 从 `led` / `block` / `dither` / `binary` / `vfd` 里选一种，再调格子、调色板、量化、动效。
- 样式只声明格子与间隙，**不写坐标**：列数/行数由宿主按播放器条区实际尺寸算，所以窗口
  拉大拉小、100%/125%/150% DPI 下都成立。

```jsonc
{
  "schemaVersion": 1,
  "style": "led",
  "grid":  { "cell": 6, "gapX": 2, "gapY": 2 },     // 2–24 / 0–8
  "palette": {
    "axis": "column",                                // column（按列取色）| height（按高度分档）
    "ramp": ["#FF5FE0FF", "#FF7CF5FF", "#FFA79BFF", "#FFB58CFF"],  // 1–6 个
    "peak": "#FFE9FFFF",
    "unlit": "#FF7CF5FF",
    "unlitOpacity": 0.055                            // 0–0.3，0 = 不画幽灵格
  },
  "quant":  { "steps": 0, "curve": 1.0, "floor": 0.015 },        // steps 0 = 按行数自动
  "motion": { "riseCells": 2, "fallCells": 1, "peakHoldMs": 600, "flickerHz": 0 },
  "reflect":{ "rows": 3, "opacity": 0.3 },
  "chrome": { "divider": "blocks", "icons": "pixel", "trackUnderline": false }
}
```

- `palette.axis`：`column` 沿 X 给每根条取色；`height` 沿 Y 分档（**`dither` 必须用 `height`**）。
- `dither` 样式额外支持 `dither.rowSeam`（行缝 0–0.5）/ `dither.topLine`（顶线 0–1）；
  `style: "block"` 支持 `bevel`（顶面/侧面）；`style: "vfd"` 支持 `glow` / `frame` / `ticks`。
- `chrome` 全部可选、默认全关，是「外壳像素化」：分割线打散成方块、控制图标换成宿主内置
  的 7×7 像素字形、曲名下加一行点阵下划线。图标位图由宿主提供，包里只负责开关。
- 配色以**包里的 `palette.ramp` 为准**；播放器开着「封面取色」时，宿主用封面主色替换色阶
  两端、保留中间档位（样式包的性格还在，跟专辑变色也不丢）。
- 越界数值 / 未知 `style` / 一个包超过 8 个样式 / 单文件超过 128 KB → **整包拒装**。
- 示例：`samples/appearance-pixelbars`（5 套样式，纯数据、无签名）。

---

### 4.3 日历样式（`payload.calendarStyles`）

外观包可以声明一组**日历样式**：插件只给纯数据 JSON，宿主用内置渲染器画。安装即用、
停用回退内置外观、不执行代码（与 4.1 面盘、4.2 像素律动同一套约束）。

`plugin.json`：

```json
{
  "kind": "appearance",
  "apiVersion": 0,
  "payload": {
    "calendarStyles": [
      { "id": "typographic", "name": { "zh": "排印", "en": "Typographic" },
        "file": "styles/typographic.json" }
    ]
  }
}
```

- `id`：`[a-z0-9][a-z0-9.-]{1,31}`，包内唯一；key = `pack:<pluginId>:<styleId>`。
- `file` / `preview`：包内安全相对路径；单 JSON ≤ **64 KB**；一个包最多 **8** 套。
- 声明式外观包不需要签名。

样式 JSON（`schemaVersion: 1`，纯数据，未知字段忽略）：

| 字段 | 取值 | 含义 |
|------|------|------|
| `typography.{month,weekday,date,noteTitle,noteRow}` | `size 6–24` / `weight 300–700` / `mono` / `alpha 0–1` | 字阶；`auto` 颜色仍跟随现有设置 |
| `typography.dateOutOfMonthAlpha` | 0–1 | 非本月日期透明度 |
| `header.rule` | `thickness` / `alpha` | 标题行下的横规（01 排印） |
| `header.progress` | `thickness` / `trackAlpha` / `endTick{width,height}` / `readout{size,mono,alpha}` | 月进度规（02 仪表） |
| `grid.rowRules` | `count 0–6` / `thickness` / `alpha` | 横向行线 |
| `grid.columnEtch` | `count 0–7` / `thickness` / `alpha` | 竖向蚀刻线 |
| `grid.beatStrip` | `count 25–31` / `tickWidth` / `baselineAlpha` / `heights{normal,low,mid,high,today}` / `todaySignal{size,offsetY}` | 月内节拍条（04 节拍） |
| `today.kind` | `underline` / `ring` / `none` | 今日标记；`underline` 用 width/height/radius/offsetY，`ring` 用 size/thickness |
| `selection.kind` | `box` / `corners` / `none` | 选中标记；`corners` 用 size/cornerArm/thickness |
| `noteMark.kind` | `tickAbove` / `dotBelow` / `dotAbove` / `none` | 备注标记；`lengths`/`sizes`/`alpha` 恰好 3 项（优先级 1/2/3） |
| `notes.panel` | `topRule` / `strokeBox` / `priorityBar` | 备注面板形态 |
| `notes.checkbox.kind` | `square` / `ring` | 勾选框形态 |
| `tokens` | 只接受 `"auto"` | 颜色仍由用户设置决定 |

限制：不出现脚本 / XAML / SVG / 网络地址；未知枚举、越界数值、非法颜色（非 `auto`）
**拒绝整包**并给字段级错误；其他包不受影响。宿主的渲染语义见
`UI重构/日历/DESIGN.md` §10，示例包见 `samples/appearance-calendarstyles/`。

## 5. 语言包（P1）

```
ja-1.0.0.dopkg
├─ plugin.json
├─ icon.png
├─ preview-1.png        （可选）
├─ README.md            （可选）
└─ i18n/ja.json         扁平 { "Key": "译文" }，可另带 `_plural` 段
```

```json
"kind": "language",
"apiVersion": 0,
"language": { "code": "ja", "nativeName": "日本語", "base": "en", "coverage": 0.92 },
"payload": { "file": "i18n/ja.json" }
```

复数形态写在 payload 顶层的 `_plural` 段（可选，见下）：

```json
{
  "Plugin.Count": "コミュニティ {0} 件 · インストール済み {1} 件",
  "_plural": {
    "PluginWidget.Count": { "other": "{0} 個" },
    "ZoneBay.Count": { "other": "{0} 個のゾーンベイ" }
  }
}
```

规则：

- key 必须在宿主的 i18n 词条里（`tools/host-keys.json` 快照）；未知 key 直接拒绝。
- 允许只翻一部分；缺的词条回退 `base → en → zh → key`。
- **占位符集合必须与源词条一致**（如 `{0}`）。不一致拒绝安装。
- 值 ≤ 4000 字；**空串 = 未翻译**（允许，不计入覆盖率）。
- 覆盖率 = 非空译文 key 数 / 宿主 key 总数（**`_plural` 不计入**）；用下面的命令算，manifest 里的 `coverage` 与实际值相差 > 2% 会在 CI 报错：

  ```powershell
  # 开发工作区（有 DeskOrder 源码）
  powershell -NoProfile -ExecutionPolicy Bypass -File tools\coverage.ps1 `
      -Translation samples\lang-ja\i18n\ja.json `
      -Manifest samples\lang-ja\manifest\plugin.json

  # 只有社区仓库时，用 host-keys.json 快照
  python tools/validate_language.py samples\lang-ja\i18n\ja.json --keys tools/host-keys.json
  ```

- 宿主每次启动按实际 key 重算覆盖率（不信任 manifest），并以「上次选择 → 官方 → 版本高 → 安装早」处理同 code 多包。

### RTL（从右到左）语言

- `ar` / `he` / `fa` / `ur` 等 RTL 语言**可以安装**（按 BCP-47 主语言段判断，如 `ar-EG` → `ar`）。
- 切到 RTL 语言时：**管理窗口、属性面板与所有对话框**应用 `FlowDirection=RightToLeft`（布局镜像，语言切换时即时刷新）；
- **桌面层窗口有意保持 LTR**：分区、分区坞、面板、快捷栏、时钟 / 日历 / 播放器等桌面组件、插件组件。它们用绝对坐标与拖拽命中区布局，整体镜像会把吸附边、芯片顺序和拖动落点全反过来；
- payload 与普通语言包完全一样，只是文本是 RTL 文字。

### 复数规则（`_plural`，可选）

- payload 顶层可选 `_plural` 段：`{ "<宿主词条 key>": { "<类别>": "文本" } }`。
- 类别只允许 ICU 的六类：`zero` / `one` / `two` / `few` / `many` / `other`（小写，大小写不敏感）。
- 校验规则（安装时与 CI 同一套）：
  - 嵌套 key 必须在宿主词条里，未知 key 拒绝；
  - 类别必须在允许集合内，重复 / 未知类别拒绝；
  - 文本必须非空、≤ 4000 字，**占位符集合必须与源词条一致**（源词条有 `{0}`，每个复数形态都必须带 `{0}`）；
  - 覆盖率只算普通词条，`_plural` 不计入。
- 宿主 API：`LocalizationService.Plural(key, count, params extra)`，模板里 `{0}` = `count`，`extra` 从 `{1}` 起；当前语言包没有对应 `_plural` 数据时退回普通词条模板。
- 查表顺序：当前语言的 `_plural`（先按类别，缺类别回退 `other`）→ 回退链上其它语言包的 `_plural` → 内置 `source.<lang>.json` 的 `_plural` → 普通词条模板。
- 首批内置复数语言（宿主 `PluralRules`，ICU-lite）：
  - 只有 `other`：`zh` / `ja` / `ko` / `vi` / `th` / `id`；
  - `one` / `other`：`en` / `de` / `nl` / `sv` / `da` / `no` / `fi` / `it` / `es` / `pt` / `el` / `bg` / `tr`（`fr`：0 和 1 都算 `one`）；
  - `ru` / `uk`、`pl`、`cs` / `sk`、`ar`、`he` 按各自规则；未收录语言一律回退 `other`（只写 `other` 也能正常工作）。
- 宿主词条 `i18n/source.zh.json` / `source.en.json` 也带 `_plural`（en 有 `one` / `other`，zh 只有 `other`），首批转换了 10 个单计数词条（侧栏各计数、`PluginWidget.Count`、`PluginTool.Count`、`Plugin.WidgetCount`、`ZoneBay.Count`）。

- 示例：`samples/lang-ja`（日语部分翻译）、`samples/lang-ar`（RTL + `_plural` 六类形态）、`samples/lang-bad-placeholder`（占位符错误）、`samples/lang-unknown-key`（未知 key）。

---

## 6. 官方标记与签名

`author.github` 与 `repo` 的 owner 都是 `Three-Freezen` 时显示「官方」。

**官方代码插件（`widget` / `zonebar` / `tool` / `integration`）必须带 minisign 签名**，否则应用直接拒装：

```
# 签名（上游 minisign 或 tools/minisign_lite.py，格式相同）
minisign -S -s official.key -m hello-widget-1.0.0.dopkg
#   → hello-widget-1.0.0.dopkg.minisig
```

把 `.minisig` 作为 Release 资产上传，然后在 registry 条目里二选一：

```json
"signatureUrl": "https://github.com/Three-Freezen/<repo>/releases/download/v1.0.0/hello-widget-1.0.0.dopkg.minisig"
```

```json
"signature": "untrusted comment: signature from minisign secret key\nRWT...\ntrusted comment: timestamp:...\tfile:...\nRW..."
```

规则：

- 官方公钥硬编码在应用里（与 `tools/official.pub` 一致），签名对不上 = 拒装；
- 声明式包（外观 / 语言）**可以不签**，但一旦带了签名就必须验得过；
- 社区代码插件不强制签名，签了也只当「未签名」处理（应用不认识作者的钥匙）；
- 本地导入的包若带官方签名的 `.minisig`，会被认作官方包（签名比 registry 更可信）；否则 `Source=local`，永不显示官方标记。

**签名证明的是「谁发的、有没有被改」**，不是「安全」。官方一样可能写出 bug。

---

## 6.1 紧急禁用名单

registry 顶层可以带 `blocked`，命中的版本会被**强制停用**（开关置灰、不能重新启用），用户只能卸载或等作者发修复版：

```json
{
  "schemaVersion": 1,
  "blocked": [
    {
      "id": "some.widget",
      "version": "1.2.0",
      "reason": { "zh": "该版本会上传剪贴板内容", "en": "Uploads clipboard contents" },
      "since": "2026-11-20T00:00:00Z"
    }
  ],
  "plugins": []
}
```

- `version` 省略 = 禁用该插件的**所有版本**；
- 只在正在造成伤害时使用，流程见 `TERMS.md` §5.1；
- 应用每次联网刷新 registry 都会把名单写到本地 `Plugins\.state\blocked.json`，断网也按最后一次同步的结果执行。

下架（条目从 `plugins[]` 消失）比禁用温和：已装的继续可用，只是不再展示、不再更新。

---

## 6.2 `changelog` 与更新确认

registry 条目可以带 `changelog`（`{zh,en}`），更新弹窗会显示它，并**逐条对比新旧权限**：

- 新增 `network` → 用户必须重新勾选同意才能更新；
- 其它新增权限 → 红色提示；
- 移除的权限 → 灰色提示。

```json
"changelog": { "zh": "新增天气概览，需要联网。", "en": "Adds a weather summary that needs network access." }
```

`minAppVersion` 高于宿主版本时，市场不会让用户下载（按钮直接禁用并提示）。

---

## 6.3 开发者模式（`--plugin-dev=<dir>`）

调试代码插件不必每次打包：

```powershell
DeskOrder.exe --plugin-dev="D:\code\HelloWidget\bin\Debug\net10.0-windows"
```

- 目录下每个含 `plugin.json` 的子目录算一个插件，直接以「已启用」状态加载；
- 不写 `plugins.json`、不校验 SHA、不需要 `install.json`，退出即消失；
- 崩溃不计数、不自动禁用（否则改崩两次就得删状态文件）；
- 只在 Debug 构建里生效，Release 会忽略并写一行日志。

---

## 7. 本地自测 / 打包

```powershell
# 1. 构建（示例工程写法参考 samples/hello-widget）
dotnet build .\HelloWidget.csproj -c Release

# 2. 组装目录：plugin.json / icon.png / lib/HelloWidget.dll
# 3. 打包（zip 改扩展名；根目录必须是 plugin.json）
Compress-Archive -Path .\stage\* -DestinationPath .\hello.zip
Move-Item .\hello.zip .\hello-widget-1.0.0.dopkg

# 4. 应用内「插件市场 → 从本地导入…」验证安装、启用、重启、卸载
```

示例：`samples/hello-widget`（可运行）、`samples/zone-bay`（分区插件）、`samples/tool-demo`（工具插件）、`samples/tool-settings-demo`（API v5 设置页 + 本地化命令名）、`samples/integration-demo`（数据源插件）、`samples/multikind-demo`（一个包多类型：widget + tool）、`samples/crash-widget`（崩溃兜底）、`samples/bad-ref`（引用审计）、`samples/lang-ja`（语言包）、`samples/lang-ar`（RTL + 复数语言包）、`samples/appearance-aurora`（外观包）。

---

## 8. 上架

1. 把包发到自己的 GitHub Release（tag `v<version>`，资产 `<id>-<version>.dopkg`）；
2. 在 `registry.json` 的 `plugins[]` 加一条（字段见 `schema/registry.schema.json`）；
3. 提 PR。CI 做结构校验 + 授权检查（schema、id 唯一、版本递增、sha256 与资产一致、资产可达），**没有人审**；
4. 合入即上架。下架 = 从 `registry.json` 移除；禁用 = 加进 `blocked[]`。

---

## 9. 不能做的事

- 引用 `DeskOrder.dll` 或其它插件的 DLL；
- 附带或释放 `.exe` / `.bat` / `.ps1` / 原生 DLL；
- 自开窗口、注入进程、改分区/面板/播放器；
- 静默联网（必须在 `permissions` 里声明 `network`，安装前会显示）；
- 用插件名/图标冒充官方。
