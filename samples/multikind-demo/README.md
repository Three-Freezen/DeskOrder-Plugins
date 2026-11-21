# multikind-demo —— 一个包多类型（widget + tool）

示例 `plugin.json`：

```json
{
  "kind": "widget",
  "kinds": ["widget", "tool"],
  "apiVersion": 4,
  "entry": { "assembly": "lib/MultikindDemo.dll", "type": "MultikindDemo.MultikindDemoPlugin" },
  "widgets": [
    { "id": "mk-clock", "name": { "zh": "多类型时钟", "en": "Multikind clock" }, "defaultWidth": 300, "defaultHeight": 160 }
  ]
}
```

## 规则

- `kind` 仍是**必填的主类型**，决定市场卡片/已安装行的「主类型」与代码插件的通用规则；
- `kinds` 可选，一旦写了就是**完整能力集合**（1–4 个），且 `kinds[0]` 必须等于 `kind`；
- 代码类（`widget` / `zonebar` / `tool` / `integration`）之间可以任意组合；声明式包
  （`language` / `appearance`）**不允许**写多种能力，只能不写 `kinds` 或写
  `["<kind>"]`；
- 每种能力按自己的要求校验：含 `widget` 必须声明 1–8 个 `widgets`；含 `zonebar` 必须
  声明 `zoneBar` 且 `apiVersion >= 2`；含 `integration` 必须 `apiVersion >= 4`；
- `apiVersion` 取所有能力要求的最大值即可（本示例是 v4，widget 本身只要 v1）。宿主支持
  的上限是当前插件 API 版本；旧宿主装不上会提前在卡片上置灰。

## 运行时

两类能力都在**同一次 `Initialize`** 里注册：

```csharp
public void Initialize(IPluginHost host)
{
    host.Widgets.Register(new PluginWidgetDescriptor { /* ... */ });
    host.Tools.Register(new PluginToolCommand { /* ... */ });
}
```

- 组件：安装并在「已安装」里启用后，到「组件 → 插件组件」新建「多类型时钟」；
- 工具：启用后命令出现在托盘 / 面板 / 分区右键的「插件工具」子菜单，可在「插件工具」页分配热键；
- 市场卡片与详情会显示「桌面组件 + 工具插件」，详情「内容与能力」区分别列出这两类能力；
- 更新到新增了能力的版本时，更新弹窗会多一行「新版本新增能力：…」提示（不额外增加勾选门槛）。

## 构建 / 安装

```powershell
# 在 plugin-community 仓库根目录：
powershell -NoProfile -ExecutionPolicy Bypass -File tools\build-labs.ps1 `
    -SkipHostBuild -PluginApiDir 'D:\...\DeskOrder\bin\Debug\net10.0-windows10.0.19041.0'
# 产物：dist\multikind-demo-1.0.0.dopkg
```

然后把 `.dopkg` 拖进 DeskOrder → 插件市场 →「从本地导入…」即可。

> 注意：示例的 `id` / `author` 是自测用的 lab 值，不是官方包；照抄时请换成自己的 id、
> 作者与仓库地址。
