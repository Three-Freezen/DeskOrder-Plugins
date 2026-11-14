# 分区坞示例（`zonebar` / API v2）

目录：

```
ZoneBay.csproj
ZoneBayPlugin.cs      IDeskOrderPlugin -> host.ZoneBays.Register(...)
ZoneBayStrip.cs       原生快捷栏样式芯片条（42 命中区 / 30 图标、居中、悬停放大、
                      芯片右键=分区菜单、按下拖动=坞内换位/拖出恢复）
manifest/plugin.json  kind=zonebar, apiVersion=2, minAppVersion=1.0.27
icon.png              256×256
```

构建（需要先构建宿主，生成 `DeskOrder.PluginApi.dll`）：

```powershell
dotnet build DeskOrder\DesktopZones.csproj -c Debug -v q
dotnet build plugin-community\samples\zone-bay\ZoneBay.csproj -c Debug -v q
```

组装 `.dopkg`（根目录 `plugin.json` / `icon.png`，DLL 放 `lib/`）：

```powershell
$stage = "_scratch\zone-bay-pkg"
New-Item -ItemType Directory -Force "$stage\lib" | Out-Null
Copy-Item samples\zone-bay\manifest\plugin.json $stage
Copy-Item samples\zone-bay\icon.png $stage
Copy-Item samples\zone-bay\bin\Release\net10.0-windows10.0.19041.0\ZoneBay.dll "$stage\lib"
Compress-Archive -Path "$stage\*" -DestinationPath dist\zone-bay-1.0.0.zip -Force
Move-Item dist\zone-bay-1.0.0.zip dist\zone-bay-1.0.0.dopkg -Force
```

自测：

```powershell
DeskOrder.exe --zonebay-lab=<dir> --data-root=<dir>\data
```

`<dir>` 里放 `zone-bay-1.0.0.dopkg`；报告在 `zonebay-lab-report.json`。

限制：无（四边、组合分区标签栏、多显示器、同边多坞叠放都由宿主处理；插件只按 `IsVertical` 换排布）。
