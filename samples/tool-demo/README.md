# 工具命令示例（`tool` / API v3）

不画界面的工具插件：向宿主已有的右键菜单里加命令，命令可以被用户分配全局热键。
这是工具插件规范（`kind=tool`、`apiVersion=3`、宿主 ≥ 1.1.0）的最小可运行示例。

目录：

```
ToolDemo.csproj       AssemblyName=ToolDemo；SDK 目录由 MSBuild 属性 DeskOrderPluginApiDir 决定
Plugin.cs             IDeskOrderPlugin -> host.Tools.Register(...) 注册两条命令
manifest/plugin.json  kind=tool, apiVersion=3, minAppVersion=1.1.0
```

## 两条命令

| id | 显示名 | 说明 | 行为 |
|---|---|---|---|
| `stamp` | 复制时间戳 | 把当前时间写到剪贴板 | `Clipboard.SetText("yyyy-MM-dd HH:mm:ss")`，把时间写进插件数据 `last_stamp`，并弹托盘通知 |
| `counter` | 记录一次执行 | 演示/自测：把执行次数写进插件数据 | 读插件数据 `runs` + 1 写回，再写一行 `last_run` 时间戳；自测台用它验证命令落盘 |

两条命令都声明 `Menus = PluginToolSurface.Menus`（托盘 / 面板 / 分区三处右键菜单的「插件工具」子菜单）。
**任意命令都能被用户分配全局热键**，不需要额外旗标：应用侧栏「插件 → 插件工具」页给命令配热键，
热键触发时 `PluginToolContext.Source = PluginToolSurface.Hotkey`。

`Execute` 由宿主在 UI 线程调用，`ctx.Settings` 是插件级键值存储（落盘到
`<数据目录>\Plugins\data\three-freezen.tool-demo\settings.json`），`ctx.Notify` 弹托盘通知，`ctx.Log` 写宿主日志。
每个插件最多 **16 条**命令。

## 构建

需要先构建宿主，生成 `DeskOrder.PluginApi.dll`；然后用构建脚本指定 SDK 目录（worktree / CI 不用手改 csproj）：

```powershell
# 1) 构建宿主（在 DeskOrder 仓库根目录）
dotnet build DeskOrder\DesktopZones.csproj -c Debug -v q

# 2) 构建本示例，把 SDK 目录传给 MSBuild 属性
dotnet build plugin-community\samples\tool-demo\ToolDemo.csproj -c Release -v q `
    -p:DeskOrderPluginApiDir=D:\path\to\DeskOrder\bin\Debug\net10.0-windows10.0.19041.0
```

插件作者也可以直接改 `ToolDemo.csproj` 里 `DeskOrderPluginApiDir` 的默认值（默认指向仓库内的宿主输出目录）。

## 打包 / 自测

打包（`.dopkg` 根目录放 `plugin.json` / `icon.png`，DLL 放 `lib\`）。仓库脚本会顺带把 size/sha 写回
`registry.example.json` 的 tool 条目：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File plugin-community\tools\build-labs.ps1 `
    -SkipHostBuild -PluginApiDir D:\path\to\DeskOrder\bin\Debug\net10.0-windows10.0.19041.0
# -> plugin-community\dist\tool-demo-1.0.0.dopkg
```

自测：宿主内置 `--plugin-case=tool`，会把 `dist\tool-demo-1.0.0.dopkg` 装进隔离数据目录、启用、重新加载，
断言 `stamp` / `counter` 两条命令来自真实 DLL、调两次 `counter` 后 `runs >= 2` 落盘，禁用后命令消失。

```powershell
DeskOrder.exe --plugin-lab=<dir> --plugin-case=tool --data-root=<dir>\data
```
