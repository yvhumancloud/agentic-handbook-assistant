"""Download a few pages of GitLab's public handbook into handbook/ as clean markdown.

    uv run python fetch_handbook.py && uv run python ingest.py

Source: https://handbook.gitlab.com (c) GitLab B.V., licensed CC BY-SA 4.0.
Changes made here: front matter, Hugo shortcodes, HTML tags and link targets are stripped.
"""
import re
import urllib.parse
import urllib.request
from pathlib import Path

REF = "1bac5f6d308b194a1deb1f755ae9ca3daa912136"  # pinned so the eval stays reproducible
API = "https://gitlab.com/api/v4/projects/gitlab-com%2Fcontent-sites%2Fhandbook/repository/files/{}/raw?ref=" + REF
PAGES = [
    "people-group/time-off-and-absence/time-off-types.md",
    "people-group/time-off-and-absence/leave-types.md",
    "people-group/contracts-probation-periods.md",
    "people-group/general-onboarding/_index.md",
    "people-group/general-onboarding/onboarding-buddies.md",
    "people-group/acceptable-use-policy.md",
    "finance/expenses.md",
    "finance/spending-company-money.md",
    "security/password-guidelines.md",
    "company/culture/all-remote/workspace.md",
    "company/culture/all-remote/working-while-traveling.md",
]
OUT = Path(__file__).parent / "handbook"


def clean(raw: str) -> str:
    front, _, body = raw.removeprefix("---").partition("\n---")
    title = re.search(r"^title:\s*[\"']?(.+?)[\"']?\s*$", front, re.M).group(1)
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    body = re.sub(r"\{\{[<%].*?[>%]\}\}", "", body, flags=re.S)  # Hugo shortcodes
    body = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", body)  # images
    body = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", body)  # links -> their text
    body = re.sub(r"</?[a-zA-Z][^>]*>", "", body)  # HTML tags
    body = re.sub(r"\{[^{}\n]*=[^{}\n]*\}", "", body)  # kramdown attributes like {style="..."}
    body = re.sub(r"\n{3,}", "\n\n", body).strip()
    return f"# {title}\n\n{body}\n"


if __name__ == "__main__":
    for old in OUT.glob("*.md"):
        old.unlink()
    for page in PAGES:
        url = API.format(urllib.parse.quote("content/handbook/" + page, safe=""))
        raw = urllib.request.urlopen(url, timeout=30).read().decode()
        name = page.removesuffix("/_index.md").removesuffix(".md").rsplit("/", 1)[-1] + ".md"
        (OUT / name).write_text(clean(raw))
        print(f"{name:<36} https://handbook.gitlab.com/handbook/{page.removesuffix('_index.md').removesuffix('.md')}")
