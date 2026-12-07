"""README.md generator — builds subscription table from config + nodes/."""
from datetime import datetime
from pathlib import Path

import yaml

from src.config import Config
from src.merger import MergeResult
from src.utils import BRANCH, GITHUB_BASE, GITHUB_PROXY, github_proxy_url, github_raw_url


def _provider_is_http(nodes_dir: Path, publish_url: str | None, merge_result: MergeResult | None) -> bool:
    """Whether provider.yaml is a freshly built HTTP config for *publish_url*.

    An old local-style file can survive a run whose probe was unavailable, so
    file existence alone must not turn it into a advertised subscription.
    """
    if not publish_url or not (nodes_dir / "provider.yaml").exists():
        return False
    if merge_result is not None and not merge_result.provider_rebuilt:
        return False
    try:
        doc = yaml.safe_load((nodes_dir / "provider.yaml").read_text(encoding="utf-8"))
        providers = (doc or {}).get("proxy-providers") or {}
    except Exception:
        return False
    return bool(providers) and all(
        p.get("type") == "http"
        and p.get("url", "").startswith(publish_url.rstrip("/") + "/")
        for p in providers.values() if isinstance(p, dict)
    ) and len(providers) == sum(isinstance(p, dict) for p in providers.values())


def build_readme(config: Config, publish_url: str | None = None,
                 merge_result: MergeResult | None = None) -> str:
    """Generate README.md with subscription table from config site list."""
    today = datetime.now().strftime("%Y-%m-%d")
    nodes_dir = Path(config.output.get("dir", "nodes"))
    repo_for_links = config.output.get("repo") or "Barabama/FreeNodes"
    # When publishing to another repo, mirror links must point to that repo.
    publish_branch = BRANCH

    lines = [
        "# FreeNodes",
        "",
        "v2ray、Clash 免费节点爬虫（AI 版），每日 12:00 自动运行。",
        "",
        "## 免责声明",
        "",
        "订阅节点仅作学习交流使用，用于查找资料，学习知识，不做任何违法行为。",
        "所有资源均来自互联网，仅供大家交流学习使用，出现违法问题概不负责。",
        "",
        "## v2ray / Clash 订阅列表",
        "",
        "| 爬虫目标 | 订阅链接 | 镜像加速订阅链接 | 更新日期 |",
        "| --- | --- | --- | --- |",
    ]

    for site in config.sites:
        name = site.name
        url = site.start_url
        up_date = site.up_date or "—"
        node_count = site.node_count

        # Build file links — one row per available file
        txt_path = nodes_dir / f"{name}.txt"
        yaml_path = nodes_dir / f"{name}.yaml"

        links = []
        mirror_links = []

        if txt_path.exists():
            raw = github_raw_url(f"{name}.txt", repo=repo_for_links)
            mirror = github_proxy_url(f"{name}.txt", repo=repo_for_links)
            links.append(f"[{name}.txt]({raw})")
            mirror_links.append(f"[镜像]({mirror})")
        if yaml_path.exists():
            raw = github_raw_url(f"{name}.yaml", repo=repo_for_links)
            mirror = github_proxy_url(f"{name}.yaml", repo=repo_for_links)
            links.append(f"[{name}.yaml]({raw})")
            mirror_links.append(f"[镜像]({mirror})")

        count_str = f" ({node_count} nodes)" if node_count else ""
        lines.append(
            f"| [{name}]({url}) "
            f"| {'<br>'.join(links) or '—'}{count_str} "
            f"| {'<br>'.join(mirror_links) or '—'} "
            f"| {up_date} |"
        )

    # Merged files row (no blank line before — would break the table)
    merged_links = []
    merged_mirror = []
    provider_is_http = _provider_is_http(nodes_dir, publish_url, merge_result)
    for fname in ("merged.txt", "merged.yaml", "provider.yaml"):
        fpath = nodes_dir / fname
        if not fpath.exists():
            continue
        # A kept stale local-style provider.yaml is not an HTTP subscription.
        if fname == "provider.yaml" and not provider_is_http:
            continue
        raw = github_raw_url(fname, repo=repo_for_links)
        merged_links.append(f"[{fname}]({raw})")
        # provider.yaml fetches site YAMLs from GitHub Raw itself; a mirror of
        # the outer config cannot mirror those sub-requests, so don't advertise
        # a mirror entry for it.
        if fname != "provider.yaml":
            merged_mirror.append(
                f"[镜像]({github_proxy_url(fname, repo=repo_for_links)})"
            )
    if merged_links:
        lines.append(
            f"| [merged](https://github.com/{repo_for_links}/tree/{publish_branch}) "
            f"| {'<br>'.join(merged_links)} "
            f"| {'<br>'.join(merged_mirror)} "
            f"| {today} |"
        )

    lines.extend([
        "",
        "## 关于 merged 订阅",
        "",
        "`merged.txt` 与 `merged.yaml` 在发布前做了三步处理：",
        "",
        "1. **去重** — 按连接配置去重，同一节点被多个站点以不同名称重复发布时只保留一条；"
        "凭据或传输参数不同的节点不会被合并。",
        f"2. **过期源剔除** — 上次成功抓取早于 {config.merge.max_node_age_days} 天的站点"
        "不再并入 merged，避免失效节点长期滞留。",
        "3. **连通性筛选** — 默认对每个节点的端口做 TCP 握手，"
        f"超过 {config.probe.max_delay_ms} ms 或无法连接的节点会被移除。"
        "TCP 测速只说明端口在时限内可连，**不能验证代理认证或实际转发是否可用**；"
        "UDP 类协议（Hysteria2、TUIC 等）无法用 TCP 判定，一律保留。"
        "如需真实可用性，可将 `probe.backend` 改为 `mihomo`。",
        "",
        ("`provider.yaml` 引用的是各站点原始文件：已排除过期站点，但不做节点级去重与连通性筛选。"
         "客户端需能直接访问 GitHub Raw 以下载这些站点文件；无法直连的用户请改用 `merged.yaml` 订阅。")
        if provider_is_http else "",
        "",
        "---",
        "",
        f"*上次更新: {today} | "
        f"运行方式: GitHub Actions (main)*",
        "",
    ])

    return "\n".join(lines) + "\n"


def write_readme(config: Config, path: str = "README.md", publish_url: str | None = None,
                 merge_result: MergeResult | None = None):
    """Generate and write README.md."""
    content = build_readme(config, publish_url=publish_url, merge_result=merge_result)
    Path(path).write_text(content, encoding="utf-8")
    print(f"  [readme] {path} updated ({len(content)} chars)")
