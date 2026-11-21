# 阿拉伯语语言包示例（RTL + `_plural`）

`kind=language` 的 **RTL** 示例：只翻约 30 条宿主词条，缺的词条按 `base → en → zh` 回退；
payload 的 `_plural` 段给 `PluginWidget.Count` / `ZoneBay.Count` 写了阿拉伯语的
`zero / one / two / few / many / other` 六种形态（首批 10 个计数词条里的两个）。

目录：

```
manifest/plugin.json   kind=language, apiVersion=0, language.code=ar, nativeName=العربية, base=en
i18n/ar.json           约 30 条普通词条 + _plural（2 个计数词条的六类形态）
```

## 要点

- **RTL 语言不再被拒装**：`ar` 等 RTL 语言可以安装。切到该语言时，管理窗口、属性面板与所有对话框
  应用 `FlowDirection=RightToLeft`（布局镜像）；**桌面层窗口**（分区、分区坞、面板、时钟/日历/播放器、
  便签、插件组件）有意保持 LTR —— 它们用绝对坐标和拖拽命中区，整体镜像会把吸附边与落点反过来。
- **`_plural` 的占位符也要和源词条一致**：宿主校验每个复数形态的占位符集合必须等于源词条
  （本示例源词条是 `{0} 项` / `{0} 个分区坞`），所以六类形态里都保留了 `{0}`，而不是只用数字前缀。
- 当前语言下没有 `_plural` 的计数词条会退回普通词条模板；`_plural` 不计入覆盖率
  （覆盖率只算普通词条：本示例 30/996 ≈ 3%）。
- 装好后到 `设置 → 语言` 切到「العربية」；卸载/停用当前语言包会回退中文并提示。

## 校验与打包

```powershell
# 校验：key 白名单 / 占位符 / 复数类别 / 覆盖率
python tools/validate_language.py samples/lang-ar/i18n/ar.json `
    --keys tools/host-keys.json --manifest samples/lang-ar/manifest/plugin.json
# -> OK: 30/996 keys (3.01% coverage), _plural: 2 key(s) / 12 form(s)

# 打包（只用于本地导入与自测；不写 registry.example.json）
powershell -NoProfile -ExecutionPolicy Bypass -File tools/build-labs.ps1 `
    -SkipHostBuild -PluginApiDir 'D:\...\DeskOrder\bin\Debug\net10.0-windows10.0.19041.0'
# -> dist\lang-ar-1.0.0.dopkg
```
