# 插件设置 + 本地化命令名示例（`tool` / API v5）

演示 API v5 新增的两个能力：

1. **本地化显示名**：命令可以填 `LocalizedDisplayName`（中/英），宿主的菜单、插件工具页和执行失败提示按当前语言显示；不填则退回旧的 `DisplayName`。
2. **由宿主渲染的插件设置页**：插件在 `Initialize` 里用 `host.Settings.Register(...)` 声明字段（Toggle / Text / Int / Choice），宿主负责画界面、校验与写盘，并对变化的字段回调 `Changed`。

目录：

```
ToolSettingsDemo.csproj   AssemblyName=ToolSettingsDemo；SDK 目录由 MSBuild 属性 DeskOrderPluginApiDir 决定
Plugin.cs                 host.Tools.Register(...) 两条命令 + host.Settings.Register(...) 三个字段
manifest/plugin.json      kind=tool, apiVersion=5, minAppVersion=1.2.2
```

## 两条命令

| id | 显示名 | 行为 |
|---|---|---|
| `insert-timestamp` | 中「插入时间戳」/ 英 “Insert timestamp” | 按设置里的格式生成时间戳，按设置决定后缀与是否转大写，写到剪贴板并写进插件数据 `last_insert` |
| `preview-settings` | `Preview settings`（普通英文名，v3 写法） | 把插件级存储里 `settings.*` 的当前值拼成一行写到剪贴板，并写进 `last_preview` |

`LocalizedDisplayName` 只影响**显示**；命令的 `Id`、热键分配、`Execute` 都与 v3 完全一致。
第二个命令故意不填本地化名，用来验证旧插件零改动仍按 `DisplayName` 显示。

## 三个设置字段

| Key | Kind | 默认值 | 说明 |
|---|---|---|---|
| `suffix` | Text | ` - DeskOrder` | 追加到时间戳后面 |
| `uppercase` | Toggle | `false` | 复制时把拉丁字母转大写 |
| `format` | Choice | `iso` | `iso` / `short` / `long`（候选带中英标签） |

宿主把用户保存的值写进插件级存储（与 `IPluginHost.Storage` 同一份文件）：

```
<数据目录>\Plugins\data\three-freezen.tool-settings-demo\settings.json
{
  "settings.suffix": " · 实验室",
  "settings.uppercase": "true",
  "settings.format": "long"
}
```

注意值是字符串（Toggle 是 `"true"` / `"false"`，Int 是十进制字符串）。插件自己的其它键（例如
`last_insert`）与 `settings.*` 互不影响。

## 契约要点

- **一个插件最多 1 个 schema、最多 20 个字段**；`Key` 必须匹配 `^[a-z0-9][a-z0-9._-]{0,63}$` 且唯一。
- **Int** 可声明 `Min` / `Max`，宿主在文本框失焦时和保存时都会校验。
- **Choice** 的 `Choices` 不能为空、`Value` 唯一，`DefaultValue` 必须是其中一个值（留空 = 第一个）。
- **Toggle** 的 `DefaultValue` 只能是 `"true"` / `"false"`。
- 违反任何一条，`Register` 抛异常 → 宿主按该插件加载失败处理（与 `host.Tools` / `host.Integrations` 一致）。
- 用户点「保存」后：宿主先整体校验（任何字段非法都不写盘），再写存储并 `Flush`，然后在 **UI 线程**
  对值确实变化的字段回调 `Changed(key, newValue)`；插件可以在回调里更新内存状态，也可以在命令里
  用 `ctx.Settings.Get("settings.xxx")` 读当前值。
- 设置入口：应用「设置 → 插件 → 插件设置…」；没有任何插件注册 schema 时按钮是禁用的。

## 本地化文本

`PluginLocalizedText` 的解析规则：当前语言是中文 → 中文优先、否则英文；其它语言（含 ja / ar）→
英文优先、回退中文；两种都没有 → 空串（宿主再用 `DisplayName` 兜底）。

```csharp
PluginLocalizedText.From("插入时间戳", "Insert timestamp")
```

## 构建 / 打包 / 自测

```powershell
# 1) 构建宿主（在 DeskOrder 仓库根目录）
dotnet build DeskOrder\DesktopZones.csproj -c Debug -v q

# 2) 打包示例（build-labs 会用 -p:DeskOrderPluginApiDir 指向宿主输出目录）
powershell -NoProfile -ExecutionPolicy Bypass -File plugin-community\tools\build-labs.ps1 `
    -SkipHostBuild -PluginApiDir D:\path\to\DeskOrder\bin\Debug\net10.0-windows10.0.19041.0
# -> plugin-community\dist\tool-settings-demo-1.0.0.dopkg
```

或手动构建：

```powershell
dotnet build samples\tool-settings-demo\ToolSettingsDemo.csproj -c Release -v q `
    -p:DeskOrderPluginApiDir=D:\path\to\DeskOrder\bin\Debug\net10.0-windows10.0.19041.0
```

自测：宿主内置 `--plugin-case=plugin-settings`，会安装这个包、启用并重新加载，然后断言 schema
字段数、命令名在中英下不同、保存设置后命令读到新值、禁用后设置块消失，并截图设置窗口与插件工具页。
