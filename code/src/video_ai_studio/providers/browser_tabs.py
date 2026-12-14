"""One automation tab in the private browser, with draft/upload protection."""

import asyncio
from urllib.parse import quote, urlsplit

import aiohttp

from video_ai_studio.domain.workflow import WorkflowError, check_cancel

HOSTS = {
    "facebook.com",
    "www.facebook.com",
    "m.facebook.com",
    "business.facebook.com",
    "youtube.com",
    "www.youtube.com",
    "studio.youtube.com",
    "tiktok.com",
    "www.tiktok.com",
}
BLANKS = {"about:blank", "chrome://newtab/", "edge://newtab/"}

TAB_STATE = r"""(()=>{
 const shown=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.height>0&&s.display!=='none'&&s.visibility!=='hidden'&&Number(s.opacity)>0&&!e.closest('[aria-hidden=true],[inert]');};
 const inputs=Array.from(document.querySelectorAll('input,textarea,[contenteditable=true]'));
 if(inputs.some(e=>e.type==='file'&&e.files&&e.files.length))return {safe:false,reason:'media'};
 if(inputs.some(e=>e.type==='password'||e.autocomplete==='one-time-code'))return {safe:false,reason:'login'};
 if(inputs.some(e=>e.isContentEditable?e.innerText.trim():shown(e)&&!['hidden','checkbox','radio','button','submit','reset','range','file'].includes(e.type)&&(e.value||'').trim()))return {safe:false,reason:'draft'};
 if(Array.from(document.querySelectorAll('[role=progressbar],progress')).some(e=>shown(e)&&(e.tagName==='PROGRESS'||e.closest('[role=dialog]')||/upload|tải lên|đang đăng/i.test((e.getAttribute('aria-label')||'')+' '+(e.getAttribute('aria-valuetext')||'')))))return {safe:false,reason:'upload'};
 const dialogs=Array.from(document.querySelectorAll('[role=dialog]')).filter(shown);
 for(const d of dialogs){
   if(/^(Chuyển trang cá nhân|Switch profile|Switch into)/i.test(d.innerText.trim()))continue;
   if(!/Tạo bài viết|Create post/i.test(d.innerText))return {safe:false,reason:'dialog'};
   if(d.querySelector('video,audio,[aria-label*="Remove video"],[aria-label*="Xóa video"]'))return {safe:false,reason:'media'};
   if(!d.querySelector('[contenteditable=true],[role=textbox],textarea')){
     const outer=d.parentElement?.closest('[role=dialog]');
     // Facebook gives the title bar its own nested dialog role. It is not a
     // second, still-loading composer when its containing composer has an editor.
     if(outer&&shown(outer)&&/^(Tạo bài viết|Create post)\s*$/i.test(d.innerText.trim())&&outer.querySelector('[contenteditable=true],[role=textbox],textarea'))continue;
     return {safe:false,reason:'loading'};
   }
 }
 if(/\/(?:reels\/create|videos\/upload|tiktokstudio\/upload)(?:\/|$)/i.test(location.pathname)||document.querySelector('ytcp-uploads-dialog,ytcp-video-upload-progress'))return {safe:false,reason:'upload'};
 return {safe:document.readyState==='complete',reason:document.readyState==='complete'?'none':'loading'};
})()"""


def managed_tab(tab):
    return tab.get("type") == "page" and (
        tab.get("url") in BLANKS or urlsplit(tab.get("url", "")).hostname in HOSTS
    )


async def tab_state(runtime, tab, cancel):
    check_cancel(cancel)
    endpoint = tab.get("webSocketDebuggerUrl", "")
    if not endpoint.startswith(f"ws://127.0.0.1:{runtime.port}/devtools/page/"):
        raise WorkflowError("openclaw.browser_error")
    async with (
        asyncio.timeout(6),
        aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=6), trust_env=False) as client,
    ):
        async with client.ws_connect(endpoint) as socket:
            await socket.send_json(
                {
                    "id": 1,
                    "method": "Runtime.evaluate",
                    "params": {
                        "expression": TAB_STATE,
                        "returnByValue": True,
                    },
                }
            )
            while True:
                check_cancel(cancel)
                try:
                    message = await asyncio.wait_for(socket.receive_json(), 0.2)
                except TimeoutError:
                    continue
                if message.get("id") == 1:
                    value = message.get("result", {}).get("result", {}).get("value")
                    if not isinstance(value, dict) or type(value.get("safe")) is not bool:
                        raise WorkflowError("openclaw.tabs_check_failed")
                    return value


async def prepare_work_tab(runtime, url, cancel):
    """Inspect everything before mutation; never close unknown or protected tabs."""
    check_cancel(cancel)
    pages = [t for t in await runtime._browser_request("GET", "/json/list") if managed_tab(t)]
    for tab in pages:
        state = await tab_state(runtime, tab, cancel)
        deadline = asyncio.get_running_loop().time() + 4
        while not state["safe"] and state.get("reason") == "loading":
            if asyncio.get_running_loop().time() >= deadline:
                raise WorkflowError("openclaw.tabs_check_failed")
            await asyncio.sleep(0.2)
            state = await tab_state(runtime, tab, cancel)
        if not state["safe"]:
            raise WorkflowError("openclaw.tabs_protected")
    preferred = getattr(runtime, "_work_tab_id", None)
    tab = next((t for t in pages if t.get("id") == preferred), None)
    tab = tab or next((t for t in pages if t.get("url", "").rstrip("/") == url.rstrip("/")), None)
    tab = tab or next((t for t in pages if t.get("url") in BLANKS), None)
    tab = tab or (pages[0] if pages else None)
    if tab is None:
        tab = await runtime._browser_request("PUT", "/json/new?about:blank")
    identifier = tab.get("id")
    if not isinstance(identifier, str) or not identifier:
        raise WorkflowError("openclaw.tabs_check_failed")
    for other in pages:
        check_cancel(cancel)
        if other["id"] != identifier:
            # Recheck immediately: content may have changed since the first inspection.
            if not (await tab_state(runtime, other, cancel))["safe"]:
                raise WorkflowError("openclaw.tabs_protected")
            await runtime._browser_request("GET", "/json/close/" + quote(other["id"], safe=""))
    closing = {t["id"] for t in pages if t["id"] != identifier}
    deadline = asyncio.get_running_loop().time() + 3
    while True:
        check_cancel(cancel)
        remaining = [
            t for t in await runtime._browser_request("GET", "/json/list") if managed_tab(t)
        ]
        identifiers = {t.get("id") for t in remaining}
        if identifiers == {identifier}:
            break
        if (
            identifier not in identifiers
            or identifiers - {identifier} - closing
            or asyncio.get_running_loop().time() >= deadline
        ):
            raise WorkflowError("openclaw.tabs_changed")
        await asyncio.sleep(0.1)
    if not (await tab_state(runtime, remaining[0], cancel))["safe"]:
        raise WorkflowError("openclaw.tabs_protected")
    return identifier


async def check_work_tab(runtime, identifier, cancel):
    check_cancel(cancel)
    pages = [t for t in await runtime._browser_request("GET", "/json/list") if managed_tab(t)]
    if len(pages) != 1 or pages[0].get("id") != identifier:
        raise WorkflowError("openclaw.tabs_changed")


def verify_work_tab(runtime, identifier, cancel):
    try:
        asyncio.run(check_work_tab(runtime, identifier, cancel))
    except (aiohttp.ClientError, OSError, TimeoutError, ValueError, KeyError, TypeError):
        raise WorkflowError("openclaw.tabs_check_failed") from None


def single_work_tab(runtime, url, cancel):
    try:
        return asyncio.run(prepare_work_tab(runtime, url, cancel))
    except (aiohttp.ClientError, OSError, TimeoutError, ValueError, KeyError, TypeError):
        raise WorkflowError("openclaw.tabs_check_failed") from None
