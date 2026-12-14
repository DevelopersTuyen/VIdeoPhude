"""Read one public Douyin video using a new, isolated browser profile and bundled Deno."""

import asyncio
import json
import os
import re
import subprocess
import sys
from contextlib import contextmanager, nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from video_ai_studio.domain.workflow import WorkflowError, check_cancel
from video_ai_studio.services.connectivity import network_policy


def _registry_value(hive, key, name=""):
    if os.name != "nt":
        return ""
    import winreg

    for view in (0, winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
        try:
            with winreg.OpenKey(getattr(winreg, hive), key, 0, winreg.KEY_READ | view) as handle:
                value, _ = winreg.QueryValueEx(handle, name)
                return value if isinstance(value, str) else ""
        except OSError:
            continue
    return ""


def _browser_family(path):
    name = path.name.lower()
    if name == "msedge.exe":
        return "edge"
    if name == "chrome.exe":
        return "chrome"
    if name == "browser.exe" and any(
        part.lower().replace(" ", "") == "coccoc" for part in path.parts[:-1]
    ):
        return "coccoc"
    return ""


def _command_executable(command):
    # Read an executable path only; never run a registry command or its arguments.
    value = os.path.expandvars(command.strip())
    match = re.match(r'^"([^"\r\n]+\.exe)"(?:\s|$)|^([^"\r\n]+?\.exe)(?:\s|$)', value, re.I)
    return Path(match.group(1) or match.group(2)) if match else None


def browser_executables():
    candidates = []
    registered_families = {}
    prog_id = _registry_value(
        "HKEY_CURRENT_USER",
        r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice",
        "ProgId",
    )
    default_family = next(
        (
            family
            for prefix, family in (
                ("msedgehtm", "edge"),
                ("chromehtml", "chrome"),
                ("coccochtm", "coccoc"),
            )
            if prog_id.lower().startswith(prefix)
        ),
        "",
    )
    if default_family:
        command = _registry_value("HKEY_CLASSES_ROOT", prog_id + r"\shell\open\command")
        expected_name = {"edge": "msedge.exe", "chrome": "chrome.exe", "coccoc": "browser.exe"}
        if (path := _command_executable(command)) and path.name.lower() == expected_name[
            default_family
        ]:
            candidates.append(path)
            registered_families[path] = default_family
    for hive in ("HKEY_CURRENT_USER", "HKEY_LOCAL_MACHINE"):
        for executable in ("msedge.exe", "chrome.exe", "browser.exe"):
            value = _registry_value(
                hive, rf"Software\Microsoft\Windows\CurrentVersion\App Paths\{executable}"
            )
            if value:
                candidates.append(Path(os.path.expandvars(value.strip().strip('"'))))
    for variable in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        if location := os.environ.get(variable):
            for relative in (
                "Microsoft/Edge/Application/msedge.exe",
                "Google/Chrome/Application/chrome.exe",
                "CocCoc/Browser/Application/browser.exe",
            ):
                candidates.append(Path(location) / relative)
    found = []
    for path in candidates:
        try:
            if (
                path.is_absolute()
                and (_browser_family(path) or path in registered_families)
                and path.is_file()
            ):
                resolved = path.resolve()
                if path in registered_families:
                    registered_families[resolved] = registered_families[path]
                if resolved not in found:
                    found.append(resolved)
        except OSError:
            continue
    if not found:
        raise WorkflowError("douyin.browser_missing")
    if default_family:
        found.sort(
            key=lambda path: registered_families.get(path, _browser_family(path)) != default_family
        )
    return found


def browser_executable():
    return browser_executables()[0]


def deno_executable():
    if getattr(sys, "frozen", False):
        candidate = Path(sys._MEIPASS) / "bin/deno.exe"
        if candidate.is_file():
            return candidate
        raise WorkflowError("douyin.helper_missing")
    try:
        from deno import find_deno_bin

        return Path(find_deno_bin())
    except (ImportError, RuntimeError, FileNotFoundError) as error:
        raise WorkflowError("error.dependencies") from error


def _stop(process, tree=False):
    if process is None or process.poll() is not None:
        return
    if tree and os.name == "nt":
        try:
            # This PID is still held by our Popen handle, and owns only the new guest profile.
            subprocess.run(
                ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW,
                timeout=5,
            )
        except (OSError, subprocess.TimeoutExpired):
            pass
    if process.poll() is None:
        process.kill()
    process.wait(timeout=5)


def _failure_code(error):
    return (
        f"winerror={error.winerror}"
        if getattr(error, "winerror", None) is not None
        else f"errno={error.errno}"
    )


def _close_handoff_browser(port, endpoint):
    # The endpoint came from our unique temporary profile, never from a user's browser.
    if not endpoint.startswith("/devtools/browser/") or any(
        char in endpoint for char in "?#\\\r\n"
    ):
        return

    async def close():
        import aiohttp

        async with aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=2), trust_env=False
        ) as client:
            async with client.ws_connect(f"http://127.0.0.1:{port}{endpoint}") as socket:
                await socket.send_json({"id": 1, "method": "Browser.close"})
                await socket.receive(timeout=1)

    try:
        asyncio.run(close())
    except Exception:  # noqa: BLE001 - cleanup must preserve the original operation/error
        pass


@contextmanager
def browser_session(cancel, *, profile_dir=None, headless=True):
    failures = []
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    browsers = browser_executables()
    persistent = Path(profile_dir).resolve() if profile_dir is not None else None
    if persistent is not None:
        persistent.mkdir(parents=True, exist_ok=True)
        saved_browser = persistent / "browser-path.txt"
        if saved_browser.exists():
            chosen = Path(saved_browser.read_text(encoding="utf8"))
            if chosen not in browsers:
                raise WorkflowError("content.login_browser_missing")
            browsers = [chosen]
    for browser in browsers:
        check_cancel(cancel)
        network_policy().require_internet()
        try:
            temporary_profile = (
                nullcontext(str(persistent))
                if persistent is not None
                else TemporaryDirectory(prefix="video-o-t-guest-", ignore_cleanup_errors=True)
            )
        except OSError as error:
            raise WorkflowError("douyin.profile_failed", detail=_failure_code(error)) from error
        with temporary_profile as temporary:
            directory = Path(temporary).resolve()
            assert persistent is not None or directory.name.startswith("video-o-t-guest-")
            process, port, endpoint = None, None, ""
            try:
                try:
                    if persistent is not None:
                        (directory / "profile/DevToolsActivePort").unlink(missing_ok=True)
                    process = subprocess.Popen(
                        [
                            str(browser),
                            *(["--headless=new"] if headless else []),
                            *(["--window-size=1280,900"] if persistent is not None else []),
                            "--no-first-run",
                            "--no-default-browser-check",
                            "--disable-sync",
                            "--remote-debugging-address=127.0.0.1",
                            "--remote-debugging-port=0",
                            f"--user-data-dir={directory / 'profile'}",
                            "--autoplay-policy=no-user-gesture-required",
                            "about:blank",
                        ],
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        creationflags=flags,
                    )
                    deadline = monotonic() + 30
                    while monotonic() < deadline:
                        check_cancel(cancel)
                        network_policy().require_internet()
                        try:
                            lines = (
                                (directory / "profile/DevToolsActivePort").read_text().splitlines()
                            )
                            value = int(lines[0])
                            if 0 < value < 65536:
                                port = value
                                endpoint = lines[1] if len(lines) > 1 else ""
                                break
                        except (OSError, ValueError, IndexError):
                            pass
                        # A launcher can hand off to a child and exit normally before the port is ready.
                        if process.poll() not in (None, 0):
                            break
                        sleep(0.1)
                except OSError as error:
                    failures.append(f"{browser.name}: {_failure_code(error)}")
                    continue
                if port is None:
                    failures.append(f"{browser.name}: exit={process.poll()}, no_debugging_port")
                    continue
                if persistent is not None:
                    saved_browser.write_text(str(browser), encoding="utf8")
                yield port
                return
            finally:
                if (
                    process is not None
                    and port is not None
                    and (persistent is not None or process.poll() is not None)
                ):
                    _close_handoff_browser(port, endpoint)
                    if persistent is not None:
                        try:
                            process.wait(timeout=3)
                        except subprocess.TimeoutExpired:
                            pass
                _stop(process, tree=True)
    raise WorkflowError("douyin.browser_start_failed", detail="; ".join(failures))


def extract_guest_video(url, video_id, cancel):
    check_cancel(cancel)
    network_policy().require_internet()
    deno = deno_executable()
    helper = Path(__file__).with_name("douyin_guest.js")
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    with network_policy().operation(cancel), browser_session(cancel) as port:
        helper_process = None
        try:
            helper_process = subprocess.Popen(
                [
                    str(deno),
                    "run",
                    "--no-config",
                    "--no-lock",
                    "--no-prompt",
                    f"--allow-net=127.0.0.1:{port}",
                    str(helper),
                    f"http://127.0.0.1:{port}",
                    url,
                    video_id or "",
                ],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                creationflags=flags,
                env=os.environ | {"DENO_NO_UPDATE_CHECK": "1"},
            )
            deadline = monotonic() + 65
            while True:
                check_cancel(cancel)
                network_policy().require_internet()
                if monotonic() > deadline:
                    raise WorkflowError("douyin.guest_unavailable")
                try:
                    output, _ = helper_process.communicate(timeout=0.15)
                    break
                except subprocess.TimeoutExpired:
                    pass
            check_cancel(cancel)
            if helper_process.returncode or len(output) > 4 * 1024 * 1024:
                raise WorkflowError("douyin.guest_unavailable")
            try:
                result = json.loads(output)
            except (ValueError, UnicodeError) as error:
                raise WorkflowError("douyin.guest_unavailable") from error
            if not result.get("ok"):
                key = result.get("error")
                raise WorkflowError(
                    key
                    if key in {"douyin.verification_required", "douyin.photo_post"}
                    else "douyin.guest_unavailable"
                )
            return result
        except OSError as error:
            raise WorkflowError(
                "douyin.helper_start_failed", detail=_failure_code(error)
            ) from error
        finally:
            _stop(helper_process)
