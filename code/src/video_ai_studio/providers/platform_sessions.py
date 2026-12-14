"""Owned, persistent discovery browser; login is performed by the user on the platform."""

import asyncio
import json
import os
from contextlib import contextmanager
from pathlib import Path
from time import monotonic

from video_ai_studio.domain.workflow import Progress, WorkflowError, check_cancel
from video_ai_studio.providers.guest_browser import browser_session
from video_ai_studio.providers.platform_search import NativeSearchPage, browser_closed
from video_ai_studio.services.connectivity import network_policy

LOGIN_URLS = {
    "douyin": "https://www.douyin.com/",
    "rednote": "https://www.xiaohongshu.com/explore",
}

LOGIN_INSPECT = r"""((platform) => {
  const hosts = platform === 'douyin' ? ['www.douyin.com', 'douyin.com']
    : ['www.xiaohongshu.com', 'www.rednote.com'];
  if (location.protocol !== 'https:' || !hosts.includes(location.hostname)) return 'unknown';
  const visible = e => e && e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden';
  const body = (document.body?.innerText || '').slice(0, 8000);
  if (/安全限制|access denied|访问受限|IP at risk|request blocked/i.test(document.title + body)) return 'restricted';
  if (/captcha|verifycenter/i.test(location.pathname)
    || /captcha|安全验证|验证码中间页/i.test(document.title)) return 'verification';
  const dialogs = [...document.querySelectorAll('[role="dialog"], [aria-modal="true"], .login-container, .login-mask')].filter(visible);
  if (dialogs.some(e => /log in|sign in|登录|登入|đăng nhập/i.test(e.innerText))
    || /\/(login|passport|signin)(\/|$)/i.test(location.pathname)) return 'required';
  if (platform === 'rednote' && [...document.querySelectorAll('button.xhs-third-party-login-button')].some(visible)) return 'required';
  const selfLinks = [...document.querySelectorAll(platform === 'rednote'
    ? 'aside a[href*="/user/profile/"], .side-bar a[href*="/user/profile/"], .channel-list a[href*="/user/profile/"], a.link-wrapper[href*="/user/profile/"]'
    : 'header a[href*="/user/"], [data-e2e="user-avatar"] a[href*="/user/"]')].filter(visible);
  if (selfLinks.some(e => /^(我|我的|个人主页|个人中心|me|profile)$/i.test(e.innerText.trim())
    || e.closest('[data-e2e="user-avatar"]'))) return 'signed_in';
  const logout = [...document.querySelectorAll('button, [role="menuitem"]')].filter(visible)
    .some(e => /^(退出登录|登出|log out|sign out)$/i.test(e.innerText.trim()));
  if (logout) return 'signed_in';
  const login = [...document.querySelectorAll('button, a, [role="button"], .login-btn')].filter(visible)
    .some(e => /^(登录|登录注册|立即登录|log in|sign in)$/i.test(e.innerText.trim()));
  return login ? 'required' : 'unknown';
})"""


@contextmanager
def profile_lock(directory):
    """OS lock is released on crashes; never attach to another process's CDP port."""
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / "session.lock").open("a+b") as handle:
        handle.seek(0, 2)
        if not handle.tell():
            handle.write(b"0")
            handle.flush()
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise WorkflowError("content.login_busy") from error
        try:
            yield
        finally:
            handle.seek(0)
            if os.name == "nt":
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


class PlatformSessions:
    def __init__(self, root, *, session_factory=browser_session, page_factory=NativeSearchPage):
        self.directory = Path(root) / ".private" / "research-browser"
        self.session_factory, self.page_factory = session_factory, page_factory

    @contextmanager
    def session(self, cancel, *, headless=True):
        check_cancel(cancel)
        network_policy().require_internet()
        with profile_lock(self.directory):
            with self.session_factory(
                cancel, profile_dir=self.directory, headless=headless
            ) as port:
                yield port
            if not browser_closed(port):
                raise WorkflowError("content.browser_cleanup_failed")

    def check(self, platform, report, cancel):
        return self._run(platform, report, cancel, interactive=False)

    def login(self, platform, report, cancel):
        return self._run(platform, report, cancel, interactive=True)

    def _run(self, platform, report, cancel, *, interactive):
        if platform not in LOGIN_URLS:
            raise WorkflowError("content.invalid_query")
        import aiohttp

        with (
            network_policy().operation(cancel),
            self.session(cancel, headless=not interactive) as port,
        ):
            try:
                return asyncio.run(self._inspect(port, platform, report, cancel, interactive))
            except (OSError, TimeoutError, ValueError, KeyError, aiohttp.ClientError) as error:
                # Closing the login window by hand is allowed; it is not evidence of sign-in.
                if interactive and browser_closed(port, timeout=0):
                    return "unknown"
                raise WorkflowError("content.login_check_failed") from error
            except WorkflowError:
                check_cancel(cancel)
                if (
                    interactive
                    and network_policy().internet_allowed
                    and browser_closed(port, timeout=0)
                ):
                    return "unknown"
                raise

    async def _inspect(self, port, platform, report, cancel, interactive):
        async with self.page_factory(port) as page:
            try:
                await page.rpc("Page.enable", {}, cancel)
                result = await page.rpc("Page.navigate", {"url": LOGIN_URLS[platform]}, cancel)
                if result.get("errorText"):
                    raise WorkflowError("content.login_check_failed")
                expression = LOGIN_INSPECT + "(" + json.dumps(platform) + ")"
                deadline = monotonic() + (600 if interactive else 18)
                state, stable = "unknown", 0
                while monotonic() < deadline:
                    check_cancel(cancel)
                    network_policy().require_internet()
                    value = await page.rpc(
                        "Runtime.evaluate",
                        {"expression": expression, "returnByValue": True},
                        cancel,
                    )
                    current = value.get("result", {}).get("value", "unknown")
                    if current not in {
                        "signed_in",
                        "required",
                        "verification",
                        "restricted",
                        "unknown",
                    }:
                        current = "unknown"
                    stable = stable + 1 if current == state else 0
                    state = current
                    report(
                        Progress(
                            "research",
                            message="content.login_wait"
                            if interactive
                            else "content.login_checking",
                        )
                    )
                    if state == "signed_in" and stable >= 1:
                        return state
                    if not interactive and state != "unknown" and stable >= 2:
                        return state
                    await asyncio.sleep(0.4)
                return state
            finally:
                await page.close_browser()
