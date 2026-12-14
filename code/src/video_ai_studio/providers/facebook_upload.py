"""Attach one staged video to the verified Page composer, without submitting it."""

import asyncio
import json
from pathlib import Path

import aiohttp

from video_ai_studio.domain.workflow import WorkflowError, check_cancel
from video_ai_studio.providers.facebook_session import SCRIPT, composer_page, preparation_error

FILE_INPUT = r"""(()=>{
 const visible=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.height>0&&s.display!=='none'&&s.visibility!=='hidden'&&Number(s.opacity)>0&&!e.closest('[aria-hidden=true],[inert]');};
 const dialogs=Array.from(document.querySelectorAll('[role=dialog]')).filter(visible);
 const composers=dialogs.filter(e=>(/Tạo bài viết|Create post|Tạo thước phim|Create reel/i.test(e.innerText)||/^(Tạo bài viết|Create post)$/i.test((e.getAttribute('aria-label')||'').trim()))&&e.querySelector('[contenteditable=true]'));
 if(composers.length!==1)return null;
 const files=Array.from(composers[0].querySelectorAll('input[type=file]'))
   .filter(e=>!e.disabled&&/video\//i.test(e.accept)&&!e.files.length);
 return files.length===1?files[0]:null;
})()"""

PREVIEW = r"""(()=>{
 const visible=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.height>0&&s.display!=='none'&&s.visibility!=='hidden'&&Number(s.opacity)>0&&!e.closest('[aria-hidden=true],[inert]');};
 const dialogs=Array.from(document.querySelectorAll('[role=dialog]')).filter(visible);
 const composers=dialogs.filter(e=>(/Tạo bài viết|Create post|Tạo thước phim|Create reel/i.test(e.innerText)||/^(Tạo bài viết|Create post)$/i.test((e.getAttribute('aria-label')||'').trim()))&&e.querySelector('[contenteditable=true]'));
 return composers.length===1&&!!composers[0].querySelector('video,[aria-label*="Remove video"],[aria-label*="Xóa video"],[aria-label*="Remove photo"],[aria-label*="Xóa ảnh"],[aria-label*="Gỡ file đính kèm"],[aria-label*="Remove attachment"],[aria-label="Gỡ video"]');
})()"""


async def select_video(runtime, target, name, tab_id, path, cancel):
    check_cancel(cancel)
    path = Path(path).resolve(strict=True)
    if path.suffix.lower() != ".mp4" or not path.is_file() or path.stat().st_size <= 0:
        raise WorkflowError("social.media_changed")
    tabs = await runtime._browser_request("GET", "/json/list")
    tab = next((t for t in tabs if t.get("type") == "page" and t.get("id") == tab_id), None)
    url = tab.get("url", "") if tab else ""
    if not tab or (url.rstrip("/") != target.rstrip("/") and not composer_page(url, target)):
        raise WorkflowError("openclaw.tabs_changed")
    endpoint = tab.get("webSocketDebuggerUrl", "")
    if not endpoint.startswith(f"ws://127.0.0.1:{runtime.port}/devtools/page/"):
        raise WorkflowError("openclaw.browser_error")
    async with (
        asyncio.timeout(25),
        aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=25), trust_env=False) as client,
    ):
        async with client.ws_connect(endpoint) as socket:
            counter = 0

            async def call(method, params):
                nonlocal counter
                check_cancel(cancel)
                counter += 1
                await socket.send_json({"id": counter, "method": method, "params": params})
                while True:
                    check_cancel(cancel)
                    try:
                        result = await asyncio.wait_for(socket.receive_json(), 0.2)
                    except TimeoutError:
                        continue
                    if result.get("id") != counter:
                        continue
                    if result.get("error") or result.get("result", {}).get("exceptionDetails"):
                        raise WorkflowError("openclaw.facebook_file_failed")
                    return result.get("result", {})

            # Inspect only: never reload a composer or erase a pre-existing draft.
            proof = await call(
                "Runtime.evaluate",
                {
                    "expression": SCRIPT.replace(
                        "CONFIG_JSON",
                        json.dumps({"target": target, "name": name, "action": "inspect"}),
                    ),
                    "returnByValue": True,
                },
            )
            proof = proof.get("result", {}).get("value", {})
            if not proof.get("ready"):
                raise preparation_error(dict(proof, verified_by="facebook_dom"))
            selected = await call("Runtime.evaluate", {"expression": FILE_INPUT})
            object_id = selected.get("result", {}).get("objectId")
            if not object_id:
                raise WorkflowError("openclaw.facebook_file_input")
            try:
                await call(
                    "Runtime.callFunctionOn",
                    {
                        "objectId": object_id,
                        "functionDeclaration": "function(){this._videoOtFiles=null;this.addEventListener('change',()=>{this._videoOtFiles=Array.from(this.files||[]).map(f=>({name:f.name,size:f.size}));},{once:true});}",
                    },
                )
                await call("DOM.setFileInputFiles", {"objectId": object_id, "files": [str(path)]})
                # Confirm the exact file on that node, not another profile/feed input.
                selected = await call(
                    "Runtime.callFunctionOn",
                    {
                        "objectId": object_id,
                        "functionDeclaration": "function(){return this._videoOtFiles;}",
                        "returnByValue": True,
                    },
                )
                if selected.get("result", {}).get("value") != [
                    {"name": path.name, "size": path.stat().st_size}
                ]:
                    raise WorkflowError("openclaw.facebook_file_failed")
                deadline = asyncio.get_running_loop().time() + 15
                while True:
                    state = await call(
                        "Runtime.evaluate", {"expression": PREVIEW, "returnByValue": True}
                    )
                    if state.get("result", {}).get("value") is True:
                        return
                    if asyncio.get_running_loop().time() >= deadline:
                        raise WorkflowError("openclaw.facebook_file_failed")
                    await asyncio.sleep(0.2)
            finally:
                await call("Runtime.releaseObject", {"objectId": object_id})


def attach_facebook_video(runtime, target, name, tab_id, path, cancel):
    try:
        asyncio.run(select_video(runtime, target, name, tab_id, path, cancel))
    except (aiohttp.ClientError, OSError, TimeoutError, ValueError, KeyError, TypeError):
        raise WorkflowError("openclaw.facebook_file_failed") from None
