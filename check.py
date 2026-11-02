#!/usr/bin/env python3
"""Check a list of URLs and write shields-style SVG badges for each one.

Reads a links.json file (a list of {name, url, expected_status} entries),
GETs each URL with a short timeout, and writes badges/<name>.svg -- green
"up" or red "down", with the last-checked date baked into the label.

Python stdlib only.
"""

import argparse
import datetime
import html
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

DEFAULT_TIMEOUT = 10.0
USER_AGENT = "linkcheck-badge/1.0"

# freeproxy.dev, a free no-signup forwarding proxy: GET /p?url=<urlencoded>
# fetches the target server-side and passes the upstream status back.
FREEPROXY = "https://freeproxy.dev/p"

GREEN = "#4c1"
RED = "#e05d44"

CHAR_WIDTH = 7  # rough average width of an 11px Verdana glyph
PADDING = 6

BADGE_TEMPLATE = """<svg xmlns="http://www.w3.org/2000/svg" width="{total}" height="20" role="img" aria-label="{label}: {status}">
  <title>{label}: {status}</title>
  <linearGradient id="b" x2="0" y2="100%">
    <stop offset="0" stop-color="#bbb" stop-opacity=".1"/>
    <stop offset="1" stop-opacity=".1"/>
  </linearGradient>
  <clipPath id="c"><rect width="{total}" height="20" rx="3" fill="#fff"/></clipPath>
  <g clip-path="url(#c)">
    <rect width="{label_w}" height="20" fill="#555"/>
    <rect x="{label_w}" width="{status_w}" height="20" fill="{color}"/>
    <rect width="{total}" height="20" fill="url(#b)"/>
  </g>
  <g fill="#fff" text-anchor="middle" font-family="Verdana,Geneva,DejaVu Sans,sans-serif" font-size="11">
    <text x="{label_x}" y="14">{label}</text>
    <text x="{status_x}" y="14">{status}</text>
  </g>
</svg>
"""


def proxy_url(target, base=FREEPROXY):
    """Return the freeproxy.dev /p URL that fetches target server-side."""
    return f"{base}?url={urllib.parse.quote(target, safe='')}"


def fetch_status(url, timeout=DEFAULT_TIMEOUT, proxy=False):
    """GET url (directly, or through freeproxy.dev) and return the status code.

    Returns None when the request fails outright (DNS failure, timeout,
    refused connection, ...). HTTP error statuses like 404 are still real
    responses, so they return their code.
    """
    request_url = proxy_url(url) if proxy else url
    req = urllib.request.Request(request_url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status
    except urllib.error.HTTPError as err:
        return err.code
    except (urllib.error.URLError, TimeoutError, OSError):
        return None


def badge(label, up):
    """Return a shields-style SVG badge string for one link."""
    status = "up" if up else "down"
    color = GREEN if up else RED
    label_w = len(label) * CHAR_WIDTH + 2 * PADDING
    status_w = len(status) * CHAR_WIDTH + 2 * PADDING
    total = label_w + status_w
    return BADGE_TEMPLATE.format(
        total=total,
        label_w=label_w,
        status_w=status_w,
        label_x=label_w // 2,
        status_x=label_w + status_w // 2,
        label=html.escape(label),
        status=status,
        color=color,
    )


def check_links(links, out_dir, timeout=DEFAULT_TIMEOUT, proxy=False):
    """Check every link, write badges/<name>.svg, return the number down."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    today = datetime.date.today().isoformat()
    down = 0
    for link in links:
        name = link["name"]
        expected = link.get("expected_status", 200)
        status = fetch_status(link["url"], timeout=timeout, proxy=proxy)
        up = status == expected
        if not up:
            down += 1
        got = "no response" if status is None else str(status)
        print(f"{'up  ' if up else 'down'} {name} (got {got}, expected {expected})")
        svg = badge(f"{name} | {today}", up)
        (out / f"{name}.svg").write_text(svg, encoding="utf-8")
    return down


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Check URLs and write shields-style up/down badges."
    )
    parser.add_argument(
        "links", nargs="?", default="links.json", help="links config file (default: links.json)"
    )
    parser.add_argument("--out", default="badges", help="badge output directory (default: badges/)")
    parser.add_argument(
        "--timeout", type=float, default=DEFAULT_TIMEOUT, help="per-request timeout in seconds"
    )
    parser.add_argument(
        "--proxy",
        action="store_true",
        help="route requests through freeproxy.dev (for sites that block CI runners)",
    )
    args = parser.parse_args(argv)

    links = json.loads(Path(args.links).read_text(encoding="utf-8"))
    down = check_links(links, args.out, timeout=args.timeout, proxy=args.proxy)
    if down:
        print(f"{down} link(s) down", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
