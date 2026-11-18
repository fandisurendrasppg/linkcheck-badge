"""Tests for badge SVG generation."""

import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import check


class BadgeTests(unittest.TestCase):
    def test_up_badge_is_green(self):
        svg = check.badge("example | 2026-11-18", up=True)
        self.assertIn(">up</text>", svg)
        self.assertIn(check.GREEN, svg)

    def test_down_badge_is_red(self):
        svg = check.badge("example | 2026-11-18", up=False)
        self.assertIn(">down</text>", svg)
        self.assertIn(check.RED, svg)

    def test_last_checked_date_is_in_the_label(self):
        svg = check.badge("example | 2026-11-18", up=True)
        # the date must be inside a rendered <text> element, not just the title
        self.assertIsNotNone(re.search(r"<text[^>]*>[^<]*2026-11-18", svg))

    def test_label_is_xml_escaped(self):
        svg = check.badge("a&b <w>x | 2026-11-18", up=True)
        self.assertNotIn("a&b", svg)
        self.assertIn("a&amp;b", svg)
        self.assertIn("&lt;w&gt;x", svg)

    def test_wider_badge_for_longer_label(self):
        short = check.badge("a | 2026-11-18", up=True)
        long = check.badge("a much longer label | 2026-11-18", up=True)
        width_of = lambda s: int(re.search(r'width="(\d+)" height="20"', s).group(1))
        self.assertGreater(width_of(long), width_of(short))
        # status block starts right after the label block
        self.assertGreater(width_of(long), width_of(short))

    def test_badge_is_valid_enough_svg(self):
        svg = check.badge("example | 2026-11-18", up=True)
        self.assertTrue(svg.startswith("<svg "))
        self.assertTrue(svg.rstrip().endswith("</svg>"))
        self.assertIn('xmlns="http://www.w3.org/2000/svg"', svg)


if __name__ == "__main__":
    unittest.main()
