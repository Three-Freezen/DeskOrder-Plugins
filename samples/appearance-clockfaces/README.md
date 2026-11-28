# 指针面盘 · 经典四式

DeskOrder 外观包，包含 4 套纯数据矢量指针面盘：

| id | 名称 | 秒针 |
|----|------|------|
| orbit | 轨道 | 12 点起扫的弧光 |
| instrument | 仪表 | 普通旋转秒针 |
| aurora | 极光 | 普通旋转秒针 |
| void | 留白 | 沿表盘巡游的光点 |

安装并启用后，在时钟属性面板 →「指针样式」里选择。停用外观包时回退内置经纬；
本包不执行代码，无需重启。

`powershell
# 组装（根目录必须有 plugin.json）
Compress-Archive -Path .\manifest\plugin.json,.\icon.png,.\faces,.\previews -DestinationPath .\clockfaces.zip
`

实际发布时把 manifest/plugin.json、icon.png、aces/、previews/ 放到 zip 根目录，
再重命名为 <id>-<version>.dopkg。
