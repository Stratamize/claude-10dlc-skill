"""Tests for build_guide.py."""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "sms-10dlc" / "scripts"
EXAMPLE = ROOT / "skills" / "sms-10dlc" / "examples" / "sample-business" / "business.json"
sys.path.insert(0, str(SCRIPTS))

import build_guide  # noqa: E402
import render  # noqa: E402

PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000"
                    "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082")


def setup(tmp_path, biz=None):
    biz = biz or json.loads(EXAMPLE.read_text(encoding="utf-8"))
    out = tmp_path / "out"
    render.render_all(biz, out)
    return biz, out


def test_guide_has_steps_copy_and_fees(tmp_path):
    biz, out = setup(tmp_path)
    guide = build_guide.build(biz, out, tmp_path / "guide", None)
    page = guide.read_text(encoding="utf-8")
    assert "Sample Home Services" in page
    for step in ["Legal pages", "Trust Hub", "Brand", "Messaging Service", "Campaign", "Launch"]:
        assert step in page, step
    assert "$15" in page and "$4.50" in page
    assert "not legal advice" in page.lower()
    assert "<img" not in page  # no screenshots supplied


def test_guide_includes_only_existing_shots(tmp_path):
    biz, out = setup(tmp_path)
    shots = tmp_path / "shots"
    shots.mkdir()
    (shots / "signup.png").write_bytes(PNG)
    guide = build_guide.build(biz, out, tmp_path / "guide", shots)
    page = guide.read_text(encoding="utf-8")
    assert 'src="img/signup.png"' in page
    assert "img/brand.png" not in page
    assert (tmp_path / "guide" / "img" / "signup.png").is_file()


def test_guide_escapes_campaign_copy(tmp_path):
    biz = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    biz["business_name"] = "A&B <Co>"
    biz, out = setup(tmp_path, biz)
    page = build_guide.build(biz, out, tmp_path / "guide", None).read_text(encoding="utf-8")
    assert "<Co>" not in page
    assert "A&amp;B &lt;Co&gt;" in page


def test_guide_has_prompt_quotes_and_api_sections(tmp_path):
    biz, out = setup(tmp_path)
    page = build_guide.build(biz, out, tmp_path / "guide", None).read_text(encoding="utf-8")
    assert 'id="prompt"' in page and "never print, echo, cat or decrypt my credentials" in page
    assert 'id="quotes"' in page and "AC repair" in page and "Quote follow-up" in page
    assert 'id="api"' in page and "--approve" in page
    assert "TWILIO_API_KEY_SECRET" in page  # variable name only, never a value


THEME = ROOT / "skills" / "sms-10dlc" / "themes" / "stratamize"


def test_stratamize_theme_inlines_fonts_and_wraps_page(tmp_path):
    biz, out = setup(tmp_path)
    page = build_guide.build(biz, out, tmp_path / "guide", None, THEME).read_text(encoding="utf-8")
    assert '<html lang="en" data-theme="dark">' in page
    assert "data:font/woff2;base64," in page
    assert "url('dm-sans/" not in page  # no font requests left
    assert "stratamize<span" in page and "github.com/Stratamize/claude-10dlc-skill" in page
    assert 'id="main"' in page and "Sample Home Services" in page


def test_default_guide_has_no_brand(tmp_path):
    biz, out = setup(tmp_path)
    page = build_guide.build(biz, out, tmp_path / "guide", None).read_text(encoding="utf-8")
    assert "stratamize" not in page.lower()


def test_theme_files_must_stay_inside_theme_folder(tmp_path):
    import pytest
    theme = tmp_path / "theme"
    theme.mkdir()
    (theme / "theme.json").write_text('{"css": ["../evil.css"]}', encoding="utf-8")
    (tmp_path / "evil.css").write_text("body{}", encoding="utf-8")
    with pytest.raises(ValueError, match="outside"):
        build_guide.load_theme(theme)
