"""Tests for README generation: subscription links and mirror entries."""
from src.config import Config, CrawlConfig, LLMConfig
from src.readme_updater import GITHUB_BASE, GITHUB_PROXY, build_readme


def _config() -> Config:
    return Config(sites=[], crawl=CrawlConfig(), output={}, llm=LLMConfig())


def test_provider_yaml_has_no_mirror_entry(tmp_path, monkeypatch):
    """A mirror of provider.yaml cannot mirror its GitHub Raw sub-requests."""
    monkeypatch.chdir(tmp_path)
    nodes = tmp_path / "nodes"
    nodes.mkdir()
    for name in ("merged.txt", "merged.yaml", "provider.yaml"):
        (nodes / name).write_text("", encoding="utf-8")

    text = build_readme(_config())
    row = next(line for line in text.splitlines() if line.startswith("| [merged]"))

    assert f"{GITHUB_BASE}/main/nodes/provider.yaml" in row
    assert f"{GITHUB_PROXY}/main/nodes/provider.yaml" not in row
    assert f"{GITHUB_PROXY}/main/nodes/merged.yaml" in row
    assert "客户端需能直接访问 GitHub Raw" in text
