"""The page's tags: what a link preview, a home-screen shortcut and a search engine read."""

import importlib.util
import struct
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://deuvarney.github.io/Blackjack_Python/"


class Head(HTMLParser):
    def __init__(self):
        super().__init__()
        self.meta, self.links = {}, {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta":
            self.meta[attrs.get("property") or attrs.get("name")] = attrs.get("content")
        elif tag == "link":
            self.links[attrs["rel"]] = attrs["href"]


def page():
    head = Head()
    head.feed((ROOT / "web" / "page.tmpl").read_text())
    return head


def size(path):
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", f"{path} is not a PNG"
    return struct.unpack(">II", data[16:24])


def test_the_page_describes_itself():
    meta = page().meta
    assert 50 < len(meta["description"]) < 200
    for name in ("og:title", "og:description", "og:image", "og:image:alt", "twitter:card"):
        assert meta[name], name


def test_link_preview_picture_is_where_the_page_says_and_the_size_it_says():
    head = page()
    assert head.meta["og:image"].startswith(BASE)  # Previews need an absolute address.
    picture = ROOT / "web" / head.meta["og:image"].removeprefix(BASE)
    expected = (int(head.meta["og:image:width"]), int(head.meta["og:image:height"]))
    assert size(picture) == expected


def test_home_screen_icon_is_opaque_and_180_pixels():
    path = ROOT / "web" / page().links["apple-touch-icon"]
    assert size(path) == (180, 180)
    assert path.read_bytes()[25] == 2  # PNG colour type 2 is RGB: no alpha, so no black corners.


def test_the_build_copies_every_picture_the_page_names():
    spec = importlib.util.spec_from_file_location("build_web", ROOT / "tools" / "build_web.py")
    build_web = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build_web)
    head = page()
    named = {head.meta["og:image"].removeprefix(BASE), head.links["apple-touch-icon"]}
    assert named <= set(build_web.EXTRAS)
    for name in build_web.EXTRAS:
        assert (ROOT / "web" / name).is_file(), name
