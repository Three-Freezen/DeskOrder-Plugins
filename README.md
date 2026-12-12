# DeskOrder Plugins

DeskOrder 的社区插件索引。**不是**插件代码仓库——每个插件在自己的仓库里，这里只维护 `registry.json`。

- 应用内入口：DeskOrder → 侧栏「插件」→ 插件市场
- 规范：[PLUGIN-SPEC.md](PLUGIN-SPEC.md)
- 上架流程：[CONTRIBUTING.md](CONTRIBUTING.md)
- 条款与下架：[TERMS.md](TERMS.md)
- JSON Schema：[schema/plugin.schema.json](schema/plugin.schema.json)（插件 manifest）、[schema/registry.schema.json](schema/registry.schema.json)（registry 条目）

> ⚠ 插件全部由社区制作，官方不做代码审核。安装即代表你把当前用户权限交给它。

## 目录

```
registry.json          ← 应用唯一拉取的索引（当前上架：官方日语全量语言包 three-freezen.ja）
registry.example.json  ← 带示例条目的索引（自测台/本地预览用）
PLUGIN-SPEC.md         ← 作者规范（包结构 / manifest / SDK / 语言包）
CONTRIBUTING.md        ← 发 Release + 改 registry + PR
TERMS.md               ← 作者责任 / 禁止内容 / 下架
schema/                ← JSON Schema（manifest / registry）
tools/
  validate_registry.py ← CI 与本地共用的校验器
  validate_schema.py   ← manifest / registry 的 JSON Schema 校验
  validate_language.py ← 语言包校验（key / 占位符 / `_plural` / 覆盖率）
  validate_appearance.py← 外观包校验（材质参数 / 预设类型 / 指针面盘）
  update_downloads.py  ← 从 GitHub Release 统计并回写 downloads（CI 每日跑）
  coverage.ps1         ← 语言包覆盖率 + manifest 声明值对比
  export-host-keys.py  ← 重新导出宿主词条快照（host-keys.json）
  build-labs.ps1       ← 构建示例包并生成 registry.example.json
  build-ja-pack.ps1    ← 构建官方日语语言包（+ minisign 签名，密钥不进仓库）
  run-plugin-lab.ps1   ← 跑宿主自测台（安装/加载/重启/安全/语言包）
samples/
  hello-widget/        ← 可运行示例
  tool-demo/           ← 工具插件示例（tool / API v3：托盘/面板/分区菜单 + 热键）
  integration-demo/    ← 数据源插件示例（integration / API v4：媒体源）
  multikind-demo/      ← 一个包多类型示例（kinds = widget + tool / API v4）
  zone-bay/            ← 分区插件示例（zonebar / API v2）
  crash-widget/        ← 崩溃兜底测试
  bad-ref/             ← 引用宿主（应被拒）测试
  lang-ja/             ← 日语语言包（可安装，部分翻译）
  lang-ar/             ← 阿拉伯语语言包（RTL + `_plural`，可安装）
  lang-bad-placeholder/← 占位符错误（应被拒）
  lang-unknown-key/    ← 未知 key（应被拒）
  appearance-aurora/   ← 外观包（3 材质 + 2 预设，可安装）
  appearance-clockfaces/ ← 外观包（4 个指针面盘，可安装，纯数据）
  appearance-bad/      ← 材质越界 / 预设类型不符（应被拒）
```

## 已上架插件

| id | 类型 | 仓库 | 说明 |
|---|---|---|---|
| `three-freezen.ja` | language | [DeskOrder-Plugin-Japanese](https://github.com/Three-Freezen/DeskOrder-Plugin-Japanese) | 日语全量翻译（1143/1143 = 100%，官方签名，需宿主 1.2.6+） |

> `downloads` 由 CI 每日从 GitHub Release 自动回写（`tools/update_downloads.py`），作者和 PR 不要手填。

## 本地校验

```powershell
python tools/validate_registry.py registry.json
python tools/validate_registry.py --check-assets registry.json   # 需要联网
python tools/update_downloads.py --dry-run                       # 需要联网，只打印下载量变化

# 语言包：覆盖率 + 占位符（有宿主源码时）
powershell -NoProfile -ExecutionPolicy Bypass -File tools\coverage.ps1 `
    -Translation samples\lang-ja\i18n\ja.json `
    -Manifest samples\lang-ja\manifest\plugin.json
```

## 官方标记

`author.github` 与 `repo` 的 owner 都是 `Three-Freezen` 才显示「官方」。本地导入的包永远不算官方。
