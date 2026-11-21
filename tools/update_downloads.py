#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 registry.json 里每个插件的 downloads 刷新成 GitHub Release 的 .dopkg 下载量。

统计口径：条目 `repo` 下**全部已发布 Release**（跳过 draft）的资产中，文件名以
`.dopkg` 结尾且不是 `.minisig` 的 `download_count` 之和。签名、图标、截图等其它
资产不计入。

为什么下载量要自动回写 / 为什么不改 updatedAt：

- `downloads` 是派生数据，作者发 PR 时不可能知道最新值，手填只会随 Release 增长
  而失真；因此改由 `.github/workflows/update-downloads.yml` 每日自动刷新，作者和
  review 都不要手填。
- 脚本刻意**不改 `updatedAt`**：`updatedAt` 表示「上架内容」（版本 / 元数据）的
  最后变更时间，应用会拿它判断索引 / 禁用名单新旧。下载量每天都会变，如果连
  `updatedAt` 一起刷新，客户端会误以为索引内容变了，所以只动 `downloads`。

用法：
    python tools/update_downloads.py [--registry PATH] [--dry-run] [--token TOKEN]

- 鉴权：默认读环境变量 `GITHUB_TOKEN` / `GH_TOKEN`；都没有就匿名调用（GitHub 匿名
  限速 60 次/小时，单个插件只需 1~2 次请求）。
- 失败策略：单个插件的网络 / 404 / 403 限流只打 `::warning::` 并跳过，不影响其它
  插件；只有 registry 读不了、解析失败、顶层结构不对这类硬错误才退出非 0。
- 幂等：只有至少一个数值真的变化时才写文件，且用「同目录临时文件 + os.replace」
  原子替换；输出保持 `indent=2`、`ensure_ascii=False`、结尾换行、原键序
  （Python dict 保序）。

仅使用标准库，Python 3.12+。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

API_ROOT = "https://api.github.com"
PER_PAGE = 100
# 每个仓库最多翻 5 页（500 个 Release）。正常插件远远用不到，纯粹防失控。
MAX_PAGES = 5
TIMEOUT_SECONDS = 30
USER_AGENT = (
    "DeskOrder-registry-downloads/1.0 "
    "(+https://github.com/Three-Freezen/DeskOrder-Plugins)"
)


class GitHubApiError(RuntimeError):
    """调用 GitHub API 失败（网络 / 404 / 403 限流 / 返回体异常）。"""


def default_registry_path() -> Path:
    """仓库根目录的 registry.json（脚本在 tools/ 下）。"""
    return Path(__file__).resolve().parents[1] / "registry.json"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Refresh plugin download counts in registry.json from GitHub releases.",
    )
    parser.add_argument(
        "--registry",
        metavar="PATH",
        default=None,
        help="registry.json path (default: <repo root>/registry.json)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="only print the old -> new values, do not write the file",
    )
    parser.add_argument(
        "--token",
        metavar="TOKEN",
        default=None,
        help="GitHub token; defaults to $GITHUB_TOKEN / $GH_TOKEN, otherwise anonymous",
    )
    return parser.parse_args(argv)


def resolve_token(args: argparse.Namespace) -> str:
    """按 --token、GITHUB_TOKEN、GH_TOKEN 的顺序取 token，都没有返回空串。"""
    if args.token:
        return args.token.strip()
    for name in ("GITHUB_TOKEN", "GH_TOKEN"):
        value = os.environ.get(name, "").strip()
        if value:
            return value
    return ""


def describe_http_error(exc: urllib.error.HTTPError) -> str:
    """把 GitHub 的 HTTP 错误翻译成一眼能看懂的原因（尤其限流）。"""
    headers = exc.headers or {}
    remaining = str(headers.get("X-RateLimit-Remaining", "") or "")
    reset = str(headers.get("X-RateLimit-Reset", "") or "")
    if exc.code in (403, 429) and remaining == "0":
        reset_at = "unknown"
        if reset.isdigit():
            reset_at = time.strftime("%Y-%m-%d %H:%M:%SZ", time.gmtime(int(reset)))
        return (
            "GitHub API rate limit exceeded "
            f"(resets at {reset_at}); set GITHUB_TOKEN to raise the limit"
        )
    if exc.code == 404:
        return (
            "HTTP 404: repository not found "
            "(check the repo field / visibility / token access)"
        )
    if exc.code == 401:
        return "HTTP 401: bad credentials (check GITHUB_TOKEN)"
    return f"HTTP {exc.code} {exc.reason}"


def api_get(url: str, token: str) -> tuple[object, object]:
    """GET 一个 GitHub API URL，返回 (解析后的 JSON, 响应头)。"""
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": USER_AGENT,
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            body = response.read()
            return json.loads(body.decode("utf-8")), response.headers
    except urllib.error.HTTPError as exc:
        raise GitHubApiError(describe_http_error(exc)) from exc
    except urllib.error.URLError as exc:
        raise GitHubApiError(f"network error: {exc.reason}") from exc
    except (TimeoutError, OSError) as exc:
        raise GitHubApiError(f"network error: {exc}") from exc
    except ValueError as exc:
        raise GitHubApiError(f"invalid JSON from GitHub API: {exc}") from exc


def next_page_url(link_header: str) -> str:
    """从 GitHub 的 Link 头里取 rel="next" 的 URL，没有返回空串。"""
    for part in (link_header or "").split(","):
        segments = part.split(";")
        if len(segments) < 2:
            continue
        target = segments[0].strip()
        if not (target.startswith("<") and target.endswith(">")):
            continue
        for attribute in segments[1:]:
            if attribute.strip() == 'rel="next"':
                return target[1:-1]
    return ""


def fetch_downloads(repo: str, token: str) -> tuple[int, int, int]:
    """统计 repo 下全部已发布 Release 的 .dopkg 下载量。

    Returns:
        (下载量之和, Release 数, .dopkg 资产数)
    """
    total = 0
    release_count = 0
    asset_count = 0
    url = f"{API_ROOT}/repos/{repo}/releases?per_page={PER_PAGE}"
    for page in range(1, MAX_PAGES + 1):
        payload, headers = api_get(url, token)
        if not isinstance(payload, list):
            raise GitHubApiError(
                f"unexpected response for {repo}: expected a release list"
            )
        for release in payload:
            if not isinstance(release, dict) or release.get("draft"):
                # 草稿 Release 还没发布：带 token 时能看到、匿名看不到，统一跳过保证结果一致。
                continue
            release_count += 1
            for asset in release.get("assets") or []:
                if not isinstance(asset, dict):
                    continue
                name = str(asset.get("name", "")).lower()
                # 排除签名文件；只统计 .dopkg 安装包本身。
                if name.endswith(".minisig") or not name.endswith(".dopkg"):
                    continue
                count = asset.get("download_count", 0)
                if not isinstance(count, int) or isinstance(count, bool):
                    continue
                asset_count += 1
                total += count
        following = next_page_url(headers.get("Link", "") if headers else "")
        if not following:
            break
        if page == MAX_PAGES:
            print(
                f"::warning::{repo}: more than {MAX_PAGES * PER_PAGE} releases; "
                f"only the first {MAX_PAGES * PER_PAGE} were counted"
            )
            break
        url = following
    return total, release_count, asset_count


def write_registry(path: Path, data: dict) -> None:
    """原子写回：同目录临时文件 + os.replace，避免写一半损坏 registry.json。"""
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    fd, tmp_path = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent)
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
    except BaseException:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    registry_path = (
        Path(args.registry).expanduser() if args.registry else default_registry_path()
    )

    try:
        raw = registry_path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        print(f"ERROR: cannot read {registry_path}: {exc}", file=sys.stderr)
        return 1
    try:
        data = json.loads(raw)
    except ValueError as exc:
        print(f"ERROR: {registry_path} is not valid JSON: {exc}", file=sys.stderr)
        return 1
    if not isinstance(data, dict) or not isinstance(data.get("plugins"), list):
        print(
            f"ERROR: {registry_path} must be an object with a plugins[] array",
            file=sys.stderr,
        )
        return 1

    token = resolve_token(args)
    print(f"registry: {registry_path}")
    if token:
        print("auth: token (GITHUB_TOKEN / GH_TOKEN)")
    else:
        print(
            "auth: anonymous - GitHub API allows 60 requests/hour; "
            "set GITHUB_TOKEN to raise the limit"
        )

    changes: list[tuple[str, int | None, int]] = []
    # 同一个 repo 可能被多个条目引用（例如一个仓库多个包），统计结果按 repo 缓存，
    # 既省请求也避免同一仓库在一次运行里出现两个不一致的数字。
    repo_cache: dict[str, tuple[int, int, int] | None] = {}

    for entry in data["plugins"]:
        if not isinstance(entry, dict):
            print("::warning::plugins[] contains a non-object entry; skipped")
            continue
        pid = str(entry.get("id") or "<no id>")
        repo = entry.get("repo")
        if not isinstance(repo, str) or not repo.strip():
            print(f"[skip] {pid}: no repo field, downloads left untouched")
            continue
        repo = repo.strip()

        cache_key = repo.casefold()
        if cache_key in repo_cache:
            result = repo_cache[cache_key]
        else:
            try:
                result = fetch_downloads(repo, token)
            except GitHubApiError as exc:
                print(f"::warning::{pid}: cannot update downloads from {repo}: {exc}")
                result = None
            repo_cache[cache_key] = result
        if result is None:
            print(f"[skip] {pid}: {repo} - API request failed, downloads left untouched")
            continue

        downloads, release_count, asset_count = result
        detail = (
            f"repo={repo}, releases={release_count}, "
            f".dopkg assets={asset_count}"
        )
        old = entry.get("downloads")
        old_value = old if isinstance(old, int) and not isinstance(old, bool) else None
        if old_value == downloads:
            print(f"{pid}: downloads {downloads} (unchanged; {detail})")
            continue

        entry["downloads"] = downloads
        changes.append((pid, old_value, downloads))
        old_text = str(old_value) if old_value is not None else "<missing>"
        prefix = "[dry-run] " if args.dry_run else ""
        print(f"{prefix}{pid}: downloads {old_text} -> {downloads} ({detail})")

    if args.dry_run:
        if changes:
            print(
                f"dry-run: {len(changes)} change(s); {registry_path} not written"
            )
        else:
            print("no changes")
        return 0

    if not changes:
        print("no changes")
        return 0

    try:
        write_registry(registry_path, data)
    except OSError as exc:
        print(f"ERROR: cannot write {registry_path}: {exc}", file=sys.stderr)
        return 1
    print(f"updated {registry_path} ({len(changes)} plugin(s))")
    return 0


if __name__ == "__main__":
    sys.exit(main())
