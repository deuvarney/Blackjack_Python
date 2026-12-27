"""Offline play and installing: the manifest, its icons and the service worker's contents."""

import importlib.util
import json
import re
import struct
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def build_web():
    spec = importlib.util.spec_from_file_location("build_web", ROOT / "tools" / "build_web.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def png(path):
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", f"{path} is not a PNG"
    return struct.unpack(">II", data[16:24]), data[25]  # Size, and colour type (2 is no alpha).


def manifest():
    return json.loads((ROOT / "web" / "manifest.webmanifest").read_text())


def test_the_page_names_the_manifest():
    assert 'rel="manifest" href="manifest.webmanifest"' in (ROOT / "web" / "page.tmpl").read_text()


def test_an_app_can_be_installed_from_the_manifest():
    data = manifest()
    assert data["name"] and data["short_name"]
    assert data["display"] in ("standalone", "fullscreen")
    assert data["start_url"] == "./" and data["scope"] == "./"  # Under a sub-path, not the root.
    assert re.fullmatch(r"#[0-9a-f]{6}", data["theme_color"])


def test_the_manifest_has_the_icons_browsers_ask_for():
    icons = manifest()["icons"]
    sizes = {(icon["sizes"], icon["purpose"]) for icon in icons}
    assert {("192x192", "any"), ("512x512", "any"), ("512x512", "maskable")} <= sizes


def test_every_manifest_icon_exists_at_its_stated_size_and_is_copied_by_the_build(build_web):
    for icon in manifest()["icons"]:
        size, colour = png(ROOT / "web" / icon["src"])
        assert f"{size[0]}x{size[1]}" == icon["sizes"], icon["src"]
        assert icon["src"] in build_web.EXTRAS
        if icon["purpose"] == "maskable":
            assert colour == 2  # Full bleed: the phone cuts the shape, so no transparent corners.


def test_the_worker_keeps_the_game_and_everything_the_manifest_needs(build_web):
    kept = set(build_web.SHELL_FILES)
    assert {"./", "src.tar.gz", "manifest.webmanifest"} <= kept
    assert {icon["src"] for icon in manifest()["icons"]} <= kept
    for name in kept - {"./", "src.tar.gz", "favicon.png"}:  # pygbag makes these itself.
        assert name in build_web.EXTRAS


def test_the_worker_is_filled_in(build_web):
    text = build_web.service_worker()
    assert "__" not in text.replace("__proto__", "")
    assert re.search(r'const VERSION = "[0-9a-f]{12}"', text)
    assert json.dumps(build_web.SHELL_FILES) in text


@pytest.fixture
def tree(tmp_path, build_web, monkeypatch):
    """A small copy of the project, for changing files in."""
    (tmp_path / "src" / "build").mkdir(parents=True)
    (tmp_path / "src" / "game.py").write_text("print('v1')")
    (tmp_path / "web").mkdir()
    (tmp_path / "web" / "page.tmpl").write_text("<html>")
    monkeypatch.setattr(build_web, "ROOT", tmp_path)
    return tmp_path


def test_the_version_is_the_same_until_the_game_changes(tree, build_web):
    first = build_web.version()
    assert build_web.version() == first
    (tree / "src" / "game.py").write_text("print('v2')")
    assert build_web.version() != first


def test_the_version_changes_with_the_page_too(tree, build_web):
    first = build_web.version()
    (tree / "web" / "page.tmpl").write_text("<html><body>")
    assert build_web.version() != first


def test_build_output_and_caches_do_not_change_the_version(tree, build_web):
    first = build_web.version()
    (tree / "src" / "build" / "web.tar.gz").write_text("dated differently each time")
    (tree / "src" / "__pycache__").mkdir()
    (tree / "src" / "__pycache__" / "game.cpython-312.pyc").write_bytes(b"x")
    assert build_web.version() == first
