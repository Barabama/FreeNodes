"""Tests for README generation: subscription links and mirror entries."""
from src.config import Config, CrawlConfig, LLMConfig
from src.merger import MergeResult
from src.readme_updater import GITHUB_BASE, GITHUB_PROXY, build_readme


PUBLISH = "https://raw.githubusercontent.com/fork/mirror/refs/heads/main/nodes"


def _config(tmp_path) -> Config:
    return Config(
        sites=[], crawl=CrawlConfig(),
        output={"dir": str(tmp_path / "nodes")}, llm=LLMConfig(),
    )


def _artifacts(nodes, provider: str):
    (nodes / "merged.txt").write_text("", encoding="utf-8")
    (nodes / "merged.yaml").write_text("", encoding="utf-8")
    (nodes / "provider.yaml").write_text(provider, encoding="utf-8")


def _merged_row(text: str) -> str:
    return next(line for line in text.splitlines() if line.startswith("| [merged]"))


def test_local_provider_is_not_advertised_as_subscription(tmp_path, monkeypatch):
    """A local file-style provider.yaml must not be listed as a remote URL."""
    monkeypatch.chdir(tmp_path)
    nodes = tmp_path / "nodes"
    nodes.mkdir()
    _artifacts(nodes, "proxy-providers:\n  alpha: {type: file, path: ./nodes/alpha.yaml}\n")

    text = build_readme(_config(tmp_path))
    row = _merged_row(text)

    assert f"{GITHUB_BASE}/main/nodes/merged.yaml" in row
    assert "provider.yaml" not in row
    assert "客户端需能直接访问 GitHub Raw" not in text


def test_http_provider_has_no_mirror_entry(tmp_path, monkeypatch):
    """A mirror of provider.yaml cannot mirror its GitHub Raw sub-requests."""
    monkeypatch.chdir(tmp_path)
    nodes = tmp_path / "nodes"
    nodes.mkdir()
    _artifacts(nodes, f"proxy-providers:\n  alpha: {{type: http, url: {PUBLISH}/alpha.yaml}}\n")
    config = _config(tmp_path)
    config.output["repo"] = "fork/mirror"

    text = build_readme(
        config, publish_url=PUBLISH, merge_result=MergeResult(provider_rebuilt=True)
    )
    row = _merged_row(text)

    assert f"{PUBLISH}/provider.yaml" in row
    assert "gh-proxy" in row  # merged.yaml keeps a mirror; provider.yaml does not
    assert "/fork/mirror/" in row.split("gh-proxy", 1)[1]
    assert f"{GITHUB_BASE}/main/nodes/provider.yaml" not in row  # fork repo, not upstream
    assert "客户端需能直接访问 GitHub Raw" in text


def test_kept_provider_is_not_advertised_despite_publish_url(tmp_path, monkeypatch):
    """File existence + publish prefix is not proof the provider was rebuilt."""
    monkeypatch.chdir(tmp_path)
    nodes = tmp_path / "nodes"
    nodes.mkdir()
    _artifacts(nodes, f"proxy-providers:\n  alpha: {{type: http, url: {PUBLISH}/alpha.yaml}}\n")

    text = build_readme(
        _config(tmp_path), publish_url=PUBLISH,
        merge_result=MergeResult(provider_rebuilt=False),
    )
    row = _merged_row(text)

    assert "provider.yaml" not in row
    assert "客户端需能直接访问 GitHub Raw" not in text
