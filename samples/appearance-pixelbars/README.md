# 像素律动 · Pixel Rhythm

DeskOrder 播放器「律动模式」的像素外观包：把律动条换成像素方块，5 套可选。

> **状态：设计稿。** 这个目录是包源的设计稿，宿主还没有实现 `payload.visualizers`
> （见 [`../像素律动插件方案.md`](../像素律动插件方案.md)）。现在装上不会被识别。

## 装完长什么样

播放器属性面板 →「律动条样式」→「律动样式」里多出 5 项：

| 样式 | 说明 |
|---|---|
| 点阵电平 | 点阵屏 + 未点亮格 + 1 格峰值保持（推荐默认） |
| 像素柱 | 10 px 实心方块，8 级台阶，无格线 |
| 抖动阶梯 | 4 色苔绿 + 4×4 有序抖动补半格 |
| 二值脉冲 | 只有亮与灭，顶端 10 Hz 时间抖动 |
| 荧光刻度 | 6×3 分段 + 1 px 辉光 + 25/50/75% 刻度 |

第一项永远是「原始律动条」，随时可以切回。

## 包里有什么

```
pixel-rhythm-1.0.0.dopkg
├─ plugin.json            kind: appearance / apiVersion 0
├─ icon.png               256×256
├─ preview-1.png          16:10
├─ preview-2.png
├─ README.md
└─ visualizers/           5 个样式 JSON
```

`plugin.json` 的 `payload.visualizers` 每项：`id` / `name` / `file`，安装后 key 为
`pack:three-freezen.pixel-rhythm:<id>`。

## 规则

- 纯数据：不执行代码、不联网、不读文件，`permissions` 为空。
- 一个包最多 8 个样式，单文件 ≤ 128 KB；越界或字段非法 → 整包拒装。
- 声明式外观包**不需要 minisign 签名**。
- 停用 / 卸载：下拉里的 5 项一起消失，已选的 key 保留，重新启用后自动恢复。

## 打包（宿主支持后）

```powershell
Compress-Archive -Path .\plugin.json,.\icon.png,.\preview-1.png,.\preview-2.png,.\README.md,.\visualizers `
                 -DestinationPath .\pixel-rhythm.zip
Move-Item .\pixel-rhythm.zip .\pixel-rhythm-1.0.0.dopkg
```

## 署名

图标、预览、样式参数全部由本仓库的 `../tools/` 生成，无外部素材。
