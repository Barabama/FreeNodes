"""Tests for README generation: subscription links and mirror entries."""
from src.config import Config, CrawlConfig, LLMConfig, SiteConfig
from src.merger import MergeResult
from src.utils import GITHUB_BASE, GITHUB_PROXY
from src.readme_updater import build_readme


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
    return next(line for line in text.splitlines() if line.startswith("| ") and "merged" in line)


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
    assert "客户端需能直接访问发布 URL" not in text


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
    assert "客户端需能直接访问发布 URL" in text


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
    assert "客户端需能直接访问发布 URL" not in text


DEV_PUBLISH = "https://raw.githubusercontent.com/example/repo/refs/heads/dev/artifacts"


def test_publish_url_drives_every_artifact_link(tmp_path, monkeypatch):
    """A non-canonical publish prefix must be the only source of README URLs."""
    monkeypatch.chdir(tmp_path)
    nodes = tmp_path / "nodes"
    nodes.mkdir()
    (nodes / "alpha.txt").write_text("", encoding="utf-8")
    (nodes / "alpha.yaml").write_text("", encoding="utf-8")
    _artifacts(nodes, f"proxy-providers:\n  alpha: {{type: http, url: {DEV_PUBLISH}/alpha.yaml}}\n")
    config = _config(tmp_path)
    config.sites = [SiteConfig(name="alpha", start_url="https://example.com")]

    text = build_readme(
        config, publish_url=DEV_PUBLISH, merge_result=MergeResult(provider_rebuilt=True)
    )

    # Every artifact link uses the exact prefix, including branch and directory.
    assert "main/nodes" not in text
    for fname in ("alpha.txt", "alpha.yaml", "merged.txt", "merged.yaml", "provider.yaml"):
        assert f"{DEV_PUBLISH}/{fname}" in text
    # Mirrors derive from the full artifact URL, not the canonical upstream path.
    assert (
        "https://gh-proxy.com/raw.githubusercontent.com/example/repo/refs/heads/dev/artifacts/merged.yaml"
        in text
    )
    assert "https://github.com/example/repo/tree/dev/artifacts" in text

    # A raw URL without the /refs/heads/ segment must derive the same tree link.
    short = DEV_PUBLISH.replace("/refs/heads", "")
    short_text = build_readme(config, publish_url=short)
    assert "https://github.com/example/repo/tree/dev/artifacts" in short_text

    # A branch-root prefix (with or without trailing slash) keeps the branch.
    for root_url in ("https://raw.githubusercontent.com/example/repo/dev",
                     "https://raw.githubusercontent.com/example/repo/dev/"):
        root_text = build_readme(config, publish_url=root_url)
        assert "https://github.com/example/repo/tree/dev" in root_text
        assert "https://github.com/example/repo/tree/main" not in root_text

    # A literal "refs" branch (no /heads segment) must not raise IndexError.
    for refs_url in ("https://raw.githubusercontent.com/example/repo/refs",
                     "https://raw.githubusercontent.com/example/repo/refs/"):
        refs_text = build_readme(config, publish_url=refs_url)
        assert "https://github.com/example/repo/tree/refs" in refs_text


def test_non_github_publish_url_has_no_guessed_mirror(tmp_path, monkeypatch):
    """Mirror links must not be fabricated for a non-GitHub publication host."""
    monkeypatch.chdir(tmp_path)
    nodes = tmp_path / "nodes"
    nodes.mkdir()
    _artifacts(nodes, "")
    config = _config(tmp_path)

    text = build_readme(config, publish_url="https://cdn.example.com/artifacts")

    row = _merged_row(text)
    assert "https://cdn.example.com/artifacts/merged.yaml" in row
    assert "gh-proxy" not in row
    assert "github.com/Barabama/FreeNodes" not in row
    assert "[merged]" not in row
