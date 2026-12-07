"""Shared utilities for content detection and artifact URLs."""
import re


GITHUB_RAW_BASE = "https://raw.githubusercontent.com/"
GITHUB_PROXY_BASE = "https://gh-proxy.com/raw.githubusercontent.com/"
GITHUB_BASE = f"{GITHUB_RAW_BASE}Barabama/FreeNodes/refs/heads"
GITHUB_PROXY = f"{GITHUB_PROXY_BASE}Barabama/FreeNodes/refs/heads"
BRANCH = "main"


def repo_from_publish_url(publish_url: str | None) -> str | None:
    """Extract ``owner/repo`` from a GitHub Raw publication URL, if present."""
    if not publish_url:
        return None
    parts = publish_url.split("/")
    if len(parts) >= 6 and parts[2].endswith("githubusercontent.com"):
        return f"{parts[3]}/{parts[4]}"
    return None


def github_raw_url(filename: str, branch: str = BRANCH, repo: str = "Barabama/FreeNodes") -> str:
    """Return the GitHub Raw URL for a published artifact under nodes/."""
    return f"{GITHUB_RAW_BASE}{repo}/refs/heads/{branch}/nodes/{filename}"


def github_proxy_url(filename: str, branch: str = BRANCH, repo: str = "Barabama/FreeNodes") -> str:
    """Return the gh-proxy mirror URL for a published artifact under nodes/."""
    return f"{GITHUB_PROXY_BASE}{repo}/refs/heads/{branch}/nodes/{filename}"


def published_url(publish_url: str, filename: str) -> str:
    """Return the URL of *filename* under a publication URL prefix.

    The prefix points to the directory that holds the published artifacts,
    e.g. ``https://raw.githubusercontent.com/<owner>/<repo>/refs/heads/main/nodes``.
    It must be supplied explicitly by the caller; local crawls have none.
    """
    return f"{publish_url.rstrip('/')}/{filename}"


def mirror_url(artifact_url: str) -> str | None:
    """Return the gh-proxy mirror for a GitHub Raw artifact URL.

    The mirror keeps the repository, branch, and directory of the original URL.
    Non-GitHub hosts return None — no mirror is guessed for them.
    """
    if artifact_url.startswith(GITHUB_RAW_BASE):
        return GITHUB_PROXY_BASE + artifact_url[len(GITHUB_RAW_BASE):]
    return None


def has_subscription_content(text: str, html: str) -> bool:
    """Check if page content contains subscription URLs or protocol URIs.

    Only matches actual subscription URLs and protocol links, not generic
    keywords like "clash" or "v2ray" which appear in ads and navigation.
    """
    combined = text + html
    patterns = [
        r'https?://[^"\'<\s]+\.(txt|yaml)',
        r'(vmess|vless|trojan|ss|ssr)://[a-zA-Z0-9+/=:@.#-]+',
    ]
    return any(re.search(p, combined, re.IGNORECASE) for p in patterns)
