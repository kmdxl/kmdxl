#!/usr/bin/env python3
"""Generate a profile SVG from public GitHub account data only.

No personal access token or additional GitHub permission is used for data reads.
The workflow's built-in GITHUB_TOKEN is used only to commit the generated SVG.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

USERNAME = "kmdxl"
API_ROOT = "https://api.github.com"
OUTPUT = Path("assets/activity-milestones.svg")
HEADERS = {
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "kmdxl-public-profile-milestones",
}
# Workflow token is scoped to this repository; API reads remain public-only.
if os.environ.get("GITHUB_TOKEN"):
    HEADERS["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]


def get_json(url: str):
    request = Request(url, headers=HEADERS)
    try:
        with urlopen(request, timeout=25) as response:
            if response.status != 200:
                raise RuntimeError(f"GitHub API returned HTTP {response.status}: {url}")
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"GitHub API HTTP {exc.code}: {detail}") from exc
    except URLError as exc:
        raise RuntimeError(f"Could not reach GitHub API: {exc.reason}") from exc


def fetch_public_data():
    profile = get_json(f"{API_ROOT}/users/{USERNAME}")
    repositories = []
    page = 1

    while True:
        batch = get_json(
            f"{API_ROOT}/users/{USERNAME}/repos?type=owner&per_page=100&page={page}"
        )
        if not isinstance(batch, list):
            raise RuntimeError("Unexpected response while reading public repositories.")
        repositories.extend(batch)
        if len(batch) < 100:
            break
        page += 1

    expected = int(profile.get("public_repos", len(repositories)))
    if len(repositories) != expected:
        raise RuntimeError(
            "Public repository pagination was incomplete: "
            f"API profile reports {expected}, but {len(repositories)} were received."
        )

    stars = sum(int(repo.get("stargazers_count", 0)) for repo in repositories)
    forks = sum(int(repo.get("forks_count", 0)) for repo in repositories)
    return {
        "repositories": len(repositories),
        "stars": stars,
        "forks": forks,
        "followers": int(profile.get("followers", 0)),
    }


def make_svg(values: dict[str, int]) -> str:
    updated = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    cards = [
        ("PUBLIC REPOSITORIES", values["repositories"], "REPOSITORIES"),
        ("STARS ON YOUR REPOS", values["stars"], "STARS"),
        ("FORKS OF YOUR REPOS", values["forks"], "FORKS"),
        ("FOLLOWERS", values["followers"], "FOLLOWERS"),
    ]

    card_markup = []
    card_width = 276
    gap = 16
    start_x = 32
    for index, (label, value, accessible_label) in enumerate(cards):
        x = start_x + index * (card_width + gap)
        formatted = f"{value:,}"
        card_markup.append(f"""
  <g transform="translate({x},128)">
    <rect width="{card_width}" height="132" rx="16" fill="#101F30"
          stroke="#24506A" stroke-width="1.5"/>
    <rect x="0" y="0" width="5" height="132" rx="2.5" fill="#00C6FF"/>
    <text x="22" y="38" class="label">{escape(label)}</text>
    <text x="22" y="94" class="value">{escape(formatted)}</text>
    <text x="22" y="116" class="unit">{escape(accessible_label)}</text>
  </g>""")

    return f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="1220" height="310"
     viewBox="0 0 1220 310" role="img"
     aria-labelledby="title description">
  <title id="title">GitHub Activity Milestones for @{USERNAME}</title>
  <desc id="description">A public profile snapshot showing repositories, stars, forks, and followers.</desc>
  <defs>
    <linearGradient id="background" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#0D1117"/>
      <stop offset="1" stop-color="#12304A"/>
    </linearGradient>
    <style>
      .heading {{ font: 700 25px Arial, Helvetica, sans-serif; fill: #F4F8FC; letter-spacing: 1px; }}
      .subtitle {{ font: 14px Arial, Helvetica, sans-serif; fill: #9BB4C5; }}
      .label {{ font: 700 13px Arial, Helvetica, sans-serif; fill: #8FAFC2; letter-spacing: .6px; }}
      .value {{ font: 700 42px Arial, Helvetica, sans-serif; fill: #00C6FF; }}
      .unit {{ font: 10px Arial, Helvetica, sans-serif; fill: #7893A5; letter-spacing: 1.1px; }}
      .footer {{ font: 12px Arial, Helvetica, sans-serif; fill: #9BB4C5; }}
    </style>
  </defs>
  <rect width="1220" height="310" rx="20" fill="url(#background)"/>
  <path d="M32 28H112" stroke="#00C6FF" stroke-width="4" stroke-linecap="round"/>
  <text x="32" y="69" class="heading">GITHUB ACTIVITY MILESTONES</text>
  <text x="32" y="94" class="subtitle">A live snapshot of the public profile for @{USERNAME}</text>
  {''.join(card_markup)}
  <text x="32" y="286" class="footer">
    Public profile data only · Private repositories excluded · Updated {updated} UTC
  </text>
  <text x="1188" y="286" text-anchor="end" class="footer">KMDXL</text>
</svg>
'''


def main() -> int:
    try:
        values = fetch_public_data()
        svg = make_svg(values)
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        OUTPUT.write_text(svg, encoding="utf-8")
        print("Generated public profile activity milestones:")
        for key, value in values.items():
            print(f"  {key}: {value}")
        print(f"Output: {OUTPUT}")
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
