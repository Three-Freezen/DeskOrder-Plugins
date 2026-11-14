## 插件上架

- 插件 id：
- 版本：
- 类型（widget / appearance / language / tool / integration）：
- 仓库：
- Release 链接：

## 自查

- [ ] 已在本地「从本地导入」完整走通安装 → 启用 → 重启 → 禁用 → 卸载
- [ ] `plugin.json` 的 id / version / kind / entry 与包内文件一致
- [ ] 没有引用 `DeskOrder.dll` 或其它插件 DLL
- [ ] 没有 `.exe` / `.bat` / `.ps1` / 原生 DLL
- [ ] `sha256` 与 `size` 按 Release 资产计算
- [ ] 已阅读并接受 [TERMS.md](../TERMS.md)
- [ ] 只修改了 `registry.json`（或说明为什么还改了别的）
- [ ] 更新了 `changelog`（`{zh,en}`），能让用户看懂这次改了什么
- [ ] 权限有变化时，在说明里单独写一段（新增 `network` 会让用户重新确认）

## 官方条目额外要求

> 只有 `Three-Freezen` 自己的插件需要看这一节。

- [ ] 已用官方私钥签名：`minisign -S -s official.key -m <包名>.dopkg`
- [ ] `.dopkg.minisig` 已作为 Release 资产上传
- [ ] `registry.json` 条目里填了 `signatureUrl`（或内联 `signature`）
- [ ] `python tools/validate_registry.py --check-signatures registry.json` 通过

未签名的官方代码插件会被应用**直接拒装**，CI 也会 fail。

## 说明

<!-- 联网行为、数据落点、已知限制、下架方式等 -->
