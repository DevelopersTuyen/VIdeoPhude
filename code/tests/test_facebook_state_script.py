"""Runs the in-page Facebook state script against a tiny fake DOM (requires Node.js)."""

import json
import shutil
import subprocess

import pytest

from video_ai_studio.providers.facebook_publish import STATE, post_link, same_page
from video_ai_studio.providers.facebook_session import SCRIPT, composer_page

NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="Node.js is not installed")

FAKE_DOM = r"""
class El {
  constructor(sels, text = '', attrs = {}, kids = []) {
    this.sels = sels; this.text = text; this.attrs = attrs; this.kids = kids; this.parentElement = null;
    for (const k of kids) k.parentElement = this;
  }
  get innerText() { return [this.text, ...this.kids.map(k => k.innerText)].filter(s => s !== '').join('\n'); }
  getAttribute(n) { return n in this.attrs ? this.attrs[n] : null; }
  getBoundingClientRect() { return {x: 0, y: 0, width: 10, height: 10, top: 0}; }
  getClientRects() { return [1]; }
  closest(sel) {
    for (let p = this; p; p = p.parentElement)
      if (sel.includes('aria-hidden') && p.attrs['aria-hidden'] === 'true') return p;
    return null;
  }
  contains(e) { for (let p = e; p; p = p.parentElement) if (p === this) return true; return false; }
  all() { return this.kids.flatMap(k => [k, ...k.all()]); }
  querySelectorAll(sel) { const want = sel.split(','); return this.all().filter(e => e.sels.some(s => want.includes(s))); }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
}
// Facebook keeps one dialog and slides earlier screens out as aria-hidden.
const screen = (title, hidden, editor) => new El([], '', hidden ? {'aria-hidden': 'true'} : {}, [
  new El(['h2', '[role=heading]'], title),
  ...(editor ? [new El(['[contenteditable=true]'], '', {'aria-label': 'Bạn đang nghĩ gì?'})] : []),
  new El(['[role=button]'], 'Công khai'),
  new El(['[role=button]'], 'Tiếp'),
]);
const dialog = new El(['[role=dialog]'], '', {'aria-label': DIALOG_LABEL}, [
  new El(['span'], ' 100%'),
  ...SCREENS.map(([title, hidden, editor]) => screen(title, hidden, editor)),
  new El(['video']),
  // The full-page composer (/post/create) names the acting Page only in its preview card.
  ...(PREVIEW ? [new El([], 'Bản xem trước'), new El([], PREVIEW)] : []),
]);
const headings = PAGE_HEADINGS ? [new El(['h1'], 'Quản lý trang'), new El(['h1'], 'Page')] : [];
const root = new El([], '', {}, [...headings, dialog]);
root.body = root;
globalThis.document = root;
globalThis.window = globalThis;
EXTRA_JS
globalThis.location = {href: PAGE_URL};
globalThis.getComputedStyle = () => ({display: 'block', visibility: 'visible', opacity: '1'});
"""


TARGET = "https://www.facebook.com/profile.php?id=1"
CREATE = "https://www.facebook.com/post/create"


def run_script(
    source, label, screens, url=TARGET, preview=None, headings=None, extra_js="", tail="", **config
):
    config = dict(
        dict(target=TARGET, name="Page", caption="Nội dung cần đăng #test", synthetic=False),
        action="inspect",
        **config,
    )
    dom = (
        FAKE_DOM.replace("DIALOG_LABEL", json.dumps(label))
        .replace("SCREENS", json.dumps(screens))
        .replace("PAGE_URL", json.dumps(url))
        .replace("PAGE_HEADINGS", json.dumps(url == TARGET if headings is None else headings))
        .replace("PREVIEW", json.dumps(preview))
        .replace("EXTRA_JS", extra_js)
    )
    script = (
        dom
        + "process.stdout.write(JSON.stringify("
        + source.replace("CONFIG_JSON", json.dumps(config))
        + tail
        + "));"
    )
    result = subprocess.run(
        [NODE, "-"], input=script, capture_output=True, text=True, encoding="utf8", timeout=30
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def page_state(label, screens, **options):
    return run_script(STATE, label, screens, **options)


@pytest.mark.parametrize("label", ["Tạo bài viết", None])
def test_composer_is_recognised_when_upload_badge_precedes_title(label):
    state = page_state(label, [["Tạo bài viết", False, True]])

    assert state["stage"] == "composer"
    assert state["identity"] is True
    assert state["editor"] is True and state["caption_empty"] is True
    assert state["next"] is True and state["busy"] is False


def test_visible_reel_screen_wins_over_hidden_composer_and_dialog_label():
    state = page_state(
        "Tạo bài viết", [["Tạo bài viết", True, True], ["Chỉnh sửa thước phim", False, False]]
    )

    assert state["stage"] == "reel_edit"
    assert state["editor"] is False  # The hidden composer editor is not reused.
    assert state["next"] is True


def test_unrecognised_dialog_stays_unknown():
    assert page_state(None, [["Hộp thoại khác", False, False]])["stage"] == "unknown"


COMPOSER = [["Tạo bài viết", False, True]]


def test_full_page_composer_is_the_page_only_when_its_preview_names_the_page():
    state = page_state("Tạo bài viết", COMPOSER, url=CREATE, preview="Page")

    assert state["stage"] == "composer" and state["identity"] is True
    assert state["editor"] is True and state["caption_empty"] is True
    for other in ("Another Page", None):  # Wrong actor, or preview not loaded yet.
        state = page_state("Tạo bài viết", COMPOSER, url=CREATE, preview=other)
        assert state["reason"] == "identity"


def test_page_session_accepts_full_page_composer_for_the_exact_page_only():
    ready = run_script(SCRIPT, "Tạo bài viết", COMPOSER, url=CREATE, preview="Page")
    assert ready["ready"] is True and ready["page"] == "create"

    wrong = run_script(SCRIPT, "Tạo bài viết", COMPOSER, url=CREATE, preview="Another Page")
    assert wrong["ready"] is False and wrong["reason"] == "actor"

    loading = run_script(SCRIPT, "Tạo bài viết", COMPOSER, url=CREATE)
    assert loading["ready"] is False and loading["reason"] == "loading"

    elsewhere = run_script(
        SCRIPT, "Tạo bài viết", COMPOSER, url="https://www.facebook.com/", preview="Page"
    )
    assert elsewhere == {"ready": False, "reason": "destination"}


def test_url_helpers_for_the_full_page_composer_and_post_links():
    assert composer_page(CREATE, TARGET) and composer_page(CREATE + "/", TARGET)
    assert not composer_page("https://m.facebook.com/post/create", TARGET)
    assert not composer_page("https://www.facebook.com/post/create/x", TARGET)

    assert same_page(TARGET + "&sk=reels", TARGET)
    assert not same_page("https://www.facebook.com/profile.php?id=2", TARGET)
    assert not same_page(CREATE, TARGET)

    assert post_link("https://www.facebook.com/reel/123/", TARGET)
    assert post_link("https://www.facebook.com/Page/videos/456", TARGET)
    assert post_link("https://www.facebook.com/watch/?v=789", TARGET)
    assert post_link("https://www.facebook.com/permalink.php?story_fbid=1&id=2", TARGET)
    for other in (CREATE, "https://www.facebook.com/", "https://evil.example/reel/1"):
        assert not post_link(other, TARGET)


def test_empty_full_page_composer_that_is_still_loading_is_not_an_unrelated_dialog():
    # Facebook switches to /post/create in-page; the Page stays behind an empty labelled dialog.
    state = run_script(SCRIPT, "Tạo bài viết", [], url=CREATE, headings=True)
    assert state["ready"] is False and state["reason"] == "loading"


REEL = [["Tạo thước phim", False, True]]  # After a video is attached; no preview card any more.


def test_session_marks_the_verified_full_page_composer_for_later_steps():
    marker = run_script(
        SCRIPT,
        "Tạo bài viết",
        COMPOSER,
        url=CREATE,
        preview="Page",
        tail="&&window.__videoOtComposer",
    )
    assert marker == {"target": TARGET, "name": "Page"}


def test_reel_mode_keeps_identity_only_through_the_marker_for_this_page():
    mark = "window.__videoOtComposer = {target: %s, name: %s};"
    state = page_state(
        "Tạo bài viết", REEL, url=CREATE, extra_js=mark % (json.dumps(TARGET), '"Page"')
    )
    assert state["stage"] == "composer" and state["identity"] is True
    assert state["next"] is False  # The full-page composer posts directly; never click "Tiếp".

    for target, name in ((TARGET, "Other"), ("https://www.facebook.com/profile.php?id=2", "Page")):
        other = page_state(
            "Tạo bài viết", REEL, url=CREATE, extra_js=mark % (json.dumps(target), json.dumps(name))
        )
        assert other["reason"] == "identity"
    assert page_state("Tạo bài viết", REEL, url=CREATE)["reason"] == "identity"


def test_upload_progress_line_of_the_full_page_composer_means_busy():
    mark = "window.__videoOtComposer = {target: %s, name: 'Page'};" % json.dumps(TARGET)
    line = (
        "document.querySelectorAll('[role=dialog]')[0].kids.push(new El([], 'Đang tải lên 15%'));"
    )
    assert page_state("Tạo bài viết", REEL, url=CREATE, extra_js=mark + line)["busy"] is True
    done = line.replace("15%", "100%")
    assert page_state("Tạo bài viết", REEL, url=CREATE, extra_js=mark + done)["busy"] is False
