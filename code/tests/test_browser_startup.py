"""Browser failover and actionable component errors without a browser/network dependency."""

import json
from pathlib import Path
from threading import Event

import pytest

from video_ai_studio.domain.workflow import Cancelled, WorkflowError
from video_ai_studio.providers import guest_browser as guest
from video_ai_studio.ui.i18n import translate


@pytest.mark.parametrize(
    "prog_id,relative",
    [
        ("MSEdgeHTM", "Microsoft/Edge/Application/msedge.exe"),
        ("ChromeHTML.test", "Google/Chrome/Application/chrome.exe"),
        ("CocCocHTM.test", "CocCoc/Browser/Application/browser.exe"),
        ("CocCocHTML.test", "CocCoc/Browser/Application/browser.exe"),
        ("CocCocHTML.custom", "Trình duyệt riêng/browser.exe"),
    ],
)
def test_windows_default_browser_custom_install_is_preferred(
    monkeypatch, tmp_path, prog_id, relative
):
    root = tmp_path / "Windows apps"
    edge = root / "Microsoft/Edge/Application/msedge.exe"
    edge.parent.mkdir(parents=True)
    edge.touch()
    custom = tmp_path / "Ổ cài riêng" / relative
    custom.parent.mkdir(parents=True)
    custom.touch()
    monkeypatch.setenv("ProgramFiles", str(root))
    monkeypatch.delenv("ProgramFiles(x86)", raising=False)
    monkeypatch.delenv("LOCALAPPDATA", raising=False)

    def registry(hive, key, name=""):
        if name == "ProgId":
            return prog_id
        if hive == "HKEY_CLASSES_ROOT":
            return f'"{custom}" --single-argument "%1"'
        return ""

    monkeypatch.setattr(guest, "_registry_value", registry)
    assert guest.browser_executables() == [custom.resolve(), edge.resolve()]


def test_app_paths_detects_coccoc_and_deduplicates_without_using_unrelated_browser(
    monkeypatch, tmp_path
):
    paths = [tmp_path / "CocCoc/browser.exe", tmp_path / "Apps/chrome.exe"]
    unrelated = tmp_path / "Other/browser.exe"
    for path in [*paths, unrelated]:
        path.parent.mkdir(parents=True)
        path.touch()
    for name in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        monkeypatch.delenv(name, raising=False)

    def registry(hive, key, name=""):
        if name == "ProgId":
            return "FirefoxURL"
        if key.endswith("chrome.exe"):
            return f'"{paths[1]}"'
        if key.endswith("browser.exe"):
            return str(paths[0] if hive == "HKEY_CURRENT_USER" else unrelated)
        return ""

    monkeypatch.setattr(guest, "_registry_value", registry)
    assert guest.browser_executables() == [paths[1].resolve(), paths[0].resolve()]


def test_only_coccoc_in_local_appdata_is_sufficient(monkeypatch, tmp_path):
    browser = tmp_path / "CocCoc/Browser/Application/browser.exe"
    browser.parent.mkdir(parents=True)
    browser.touch()
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.delenv("ProgramFiles", raising=False)
    monkeypatch.delenv("ProgramFiles(x86)", raising=False)
    monkeypatch.setattr(guest, "_registry_value", lambda *a: "")
    assert guest.browser_executables() == [browser.resolve()]


def test_missing_browsers_has_install_instructions_for_all_three(monkeypatch):
    for name in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(guest, "_registry_value", lambda *a: "")
    with pytest.raises(WorkflowError, match="douyin.browser_missing"):
        guest.browser_executables()
    for language in ("vi", "en"):
        message = translate(language, "douyin.browser_missing")
        assert all(name in message for name in ("Edge", "Chrome", "Cốc Cốc"))


def test_failed_edge_and_chrome_can_fall_back_to_coccoc(monkeypatch):
    calls, stopped = [], []

    def launch(args, **kwargs):
        calls.append(args[0])
        failed = args[0] in {"msedge.exe", "chrome.exe"}
        return Process(args, code=3 if failed else None, ready=not failed)

    setup(monkeypatch, launch)
    monkeypatch.setattr(
        guest,
        "browser_executables",
        lambda: list(map(Path, ["msedge.exe", "chrome.exe", "browser.exe"])),
    )
    cleanup(monkeypatch, stopped)
    assert guest.extract_guest_video("https://www.douyin.com/video/123", "123", Event())["ok"]
    assert calls == ["msedge.exe", "chrome.exe", "browser.exe", "deno.exe"]
    assert stopped[-1] == ("browser.exe", True)


def setup(monkeypatch, factory):
    monkeypatch.setattr(
        guest, "browser_executables", lambda: [Path("msedge.exe"), Path("chrome.exe")]
    )
    monkeypatch.setattr(guest, "deno_executable", lambda: Path("deno.exe"))
    monkeypatch.setattr(guest.subprocess, "Popen", factory)


class Process:
    def __init__(self, args, *, code=None, ready=True):
        self.args, self.code, self.pid = args, code, 100
        self.profile = None
        if args[0] != "deno.exe":
            self.profile = Path(
                next(arg.split("=", 1)[1] for arg in args if arg.startswith("--user-data-dir="))
            )
            self.profile.mkdir()
            if ready:
                (self.profile / "DevToolsActivePort").write_text(
                    "23456\n/devtools/browser/test-owned"
                )

    def poll(self):
        return self.code

    def communicate(self, timeout):
        self.returncode = 0
        return json.dumps({"ok": True, "id": "123", "cookies": [], "video": {}}).encode(), b""

    def kill(self):
        self.code = -1

    def wait(self, timeout):
        return self.code


def cleanup(monkeypatch, stopped):
    def stop(process, tree=False):
        if process is not None:
            stopped.append((process.args[0], tree))
            process.kill()

    monkeypatch.setattr(guest, "_stop", stop)


def test_failed_edge_launch_tries_chrome_and_keeps_profiles_isolated(monkeypatch):
    processes, stopped = [], []

    def launch(args, **kwargs):
        process = Process(
            args, code=1 if args[0] == "msedge.exe" else None, ready=args[0] != "msedge.exe"
        )
        processes.append(process)
        assert not any(arg == "--no-sandbox" for arg in args)
        return process

    setup(monkeypatch, launch)
    cleanup(monkeypatch, stopped)
    assert guest.extract_guest_video("https://www.douyin.com/video/123", "123", Event())["ok"]
    assert [p.args[0] for p in processes] == ["msedge.exe", "chrome.exe", "deno.exe"]
    assert processes[0].profile != processes[1].profile
    assert all(not p.profile.exists() for p in processes if p.profile)
    assert stopped == [("msedge.exe", True), ("deno.exe", False), ("chrome.exe", True)]


def test_browser_oserror_falls_back_but_deno_oserror_has_its_own_error(monkeypatch):
    calls, stopped = [], []

    def launch(args, **kwargs):
        calls.append(args[0])
        if args[0] in {"msedge.exe", "deno.exe"}:
            raise PermissionError(13, "sensitive path must not appear in the UI")
        return Process(args)

    setup(monkeypatch, launch)
    cleanup(monkeypatch, stopped)
    with pytest.raises(WorkflowError, match="douyin.helper_start_failed") as error:
        guest.extract_guest_video("https://www.douyin.com/video/123", "123", Event())
    assert error.value.params == {"detail": "errno=13"}
    assert calls == ["msedge.exe", "chrome.exe", "deno.exe"]
    assert stopped == [("chrome.exe", True)]


def test_all_browsers_fail_with_safe_codes_in_both_languages(monkeypatch):
    stopped = []
    setup(monkeypatch, lambda args, **kwargs: Process(args, code=7, ready=False))
    cleanup(monkeypatch, stopped)
    with pytest.raises(WorkflowError, match="douyin.browser_start_failed") as error:
        guest.extract_guest_video("https://www.douyin.com/video/123", "123", Event())
    assert (
        "msedge.exe" in error.value.params["detail"]
        and "chrome.exe" in error.value.params["detail"]
    )
    assert "exit=7" in error.value.params["detail"]
    for language in ("vi", "en"):
        message = translate(language, error.value.key).format(**error.value.params)
        assert "exit=7" in message


def test_slow_start_and_normal_launcher_exit_wait_for_child_port(monkeypatch):
    stopped, closed, processes = [], [], []
    clock = [0.0]
    monkeypatch.setattr(guest, "monotonic", lambda: clock[0])

    def launch(args, **kwargs):
        process = Process(args, code=0 if args[0] == "msedge.exe" else None, ready=False)
        processes.append(process)
        return process

    def delay(_):
        clock[0] += 5
        if clock[0] == 20:
            (processes[0].profile / "DevToolsActivePort").write_text(
                "23456\n/devtools/browser/test-owned"
            )

    monkeypatch.setattr(guest, "sleep", delay)
    monkeypatch.setattr(
        guest, "_close_handoff_browser", lambda port, path: closed.append((port, path))
    )
    setup(monkeypatch, launch)
    cleanup(monkeypatch, stopped)
    assert guest.extract_guest_video("https://www.douyin.com/video/123", "123", Event())["ok"]
    assert clock[0] == 20 and [p.args[0] for p in processes] == ["msedge.exe", "deno.exe"]
    assert closed == [(23456, "/devtools/browser/test-owned")]


def test_missing_bundled_deno_is_not_mislabeled_as_browser_failure(tmp_path, monkeypatch):
    monkeypatch.setattr(guest.sys, "frozen", True, raising=False)
    monkeypatch.setattr(guest.sys, "_MEIPASS", str(tmp_path), raising=False)
    with pytest.raises(WorkflowError, match="douyin.helper_missing"):
        guest.deno_executable()


def test_profile_permission_error_is_explained_without_launching_process(monkeypatch):
    monkeypatch.setattr(guest, "browser_executables", lambda: [Path("msedge.exe")])
    monkeypatch.setattr(guest, "deno_executable", lambda: Path("deno.exe"))

    def fail(*args, **kwargs):
        raise PermissionError(13, "private path")

    monkeypatch.setattr(guest, "TemporaryDirectory", fail)
    with pytest.raises(WorkflowError, match="douyin.profile_failed") as error:
        guest.extract_guest_video("https://www.douyin.com/video/123", "123", Event())
    assert error.value.params["detail"] == "errno=13"


def test_cancelled_start_does_not_try_another_browser(monkeypatch):
    cancel, stopped, processes = Event(), [], []

    def launch(args, **kwargs):
        process = Process(args, ready=False)
        processes.append(process)
        cancel.set()
        return process

    setup(monkeypatch, launch)
    cleanup(monkeypatch, stopped)
    with pytest.raises(Cancelled):
        guest.extract_guest_video("https://www.douyin.com/video/123", "123", cancel)
    assert len(processes) == 1 and stopped == [("msedge.exe", True)]
