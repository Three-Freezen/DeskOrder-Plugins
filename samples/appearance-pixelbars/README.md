# 像素律动 · Pixel Rhythm

DeskOrder 播放器「律动模式」的像素外观包：把律动条换成像素方块，5 套可选，整包零代码。

- 作者向说明：[`PLUGIN-SPEC.md` §4.2](../../PLUGIN-SPEC.md)
- 校验：`python tools/validate_appearance.py samples/appearance-pixelbars/manifest/plugin.json`

## 装完长什么样

播放器属性面板 →「律动条样式」→「律动样式」里多出 5 项：

| 样式 | id | 说明 |
|---|---|---|
| 点阵电平 | `led-matrix` | 点阵屏 + 未点亮格 + 1 格峰值保持（推荐默认） |
| 像素柱 | `block-stack` | 10 px 实心方块，8 级台阶，无格线 |
| 抖动阶梯 | `dither-ramp` | 4 色苔绿 + 4×4 有序抖动补半格 |
| 二值脉冲 | `binary-pulse` | 只有亮与灭，顶端 10 Hz 时间抖动 |
| 荧光刻度 | `vfd-gauge` | 6×3 分段 + 1 px 辉光 + 25/50/75% 刻度 |

第一项永远是「原始律动条」，随时可以切回。

## 外壳像素化（默认开）

选中任一像素样式时，播放器外壳跟着像素化——三项都在每个 `visualizers/*.json` 的 `chrome` 里：

| 项 | 值 | 效果 |
|---|---|---|
| `divider` | `blocks` | 分割线：1 px 实线 → 3 px 方块 + 2 px 断口 |
| `icons` | `pixel` | 控制按钮：矢量描边 → 宿主内置 7×7 像素字形（prev / play / pause / next） |
| `trackUnderline` | `true` | 曲名 15 → 13.5 px，下面加一行点阵下划线（取样式色阶最亮的一档；有封面取色时用封面主色） |

**五个样式默认全开**，作者可以按样式关掉任意一项（`"divider": "solid"` / `"icons": "native"` /
`"trackUnderline": false`）。像素字形是宿主内置数据，包只能开关、不能自带图片；正文仍是系统字体
——外观包不允许带 `.ttf`。切回「原始律动条」时外壳完全恢复原样。

## 包里有什么

```
appearance-pixelbars-1.0.0.dopkg     （.dopkg 就是 zip，plugin.json 在根目录）
├─ plugin.json            kind: appearance / apiVersion 0 / minAppVersion 1.2.4
├─ icon.png               256×256 点阵柱
├─ preview-1.png          16:10 市场预览（点阵电平 + 外壳像素化）
├─ preview-2.png          16:10 市场预览（抖动阶梯）
├─ README.md
└─ visualizers/           5 个样式 JSON
   ├─ led-matrix.json
   ├─ block-stack.json
   ├─ dither-ramp.json
   ├─ binary-pulse.json
   └─ vfd-gauge.json
```

`payload.visualizers` 每项：`id` / `name` / `file`，安装后 key 为
`pack:three-freezen.pixel-rhythm:<id>`（例如 `pack:three-freezen.pixel-rhythm:led-matrix`）。

## 怎么装

插件市场 →「从本地导入…」→ 选 `appearance-pixelbars-1.0.0.dopkg` → 立即生效，不用重启。
v1.0.0 还没发 GitHub Release，所以市场「市场」tab 里暂时没有它。

## 打包

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools/build-pixelbars.ps1
# → dist/appearance-pixelbars-1.0.0.dopkg（约 154 KB）
```

脚本做的事：`manifest/plugin.json` → 包根 `plugin.json`，再带上 `icon.png`、`preview-*.png`、
`README.md`、`visualizers/`，用 `Compress-Archive` 打成 zip 后改名 `.dopkg`。

## 规则

- 纯数据：不执行代码、不联网、不读文件，`permissions` 为空。
- 一个包最多 8 个样式，单文件 ≤ 128 KB；越界或字段非法 → 整包拒装。
- 声明式外观包**不需要 minisign 签名**（代码类才强制）。
- 停用 / 卸载：下拉里的 5 项一起消失，播放器回退内置律动条，已选的 key 保留，重新启用后自动恢复。
- 最低宿主版本 `1.2.4`（`payload.visualizers` 从这一版开始支持）。

## 署名

图标、预览、样式参数全部由 `DeskOrder` 仓库外的设计稿生成器产出，无外部素材。
