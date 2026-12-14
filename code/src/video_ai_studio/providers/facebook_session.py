"""Verify/switch the exact acting Page and open an empty, fully loaded composer.

Only Page context switching and opening the composer are allowed here. This
helper never selects a file, enters content or submits a post.
"""

import asyncio
import json
from urllib.parse import urlsplit

import aiohttp

from video_ai_studio.domain.workflow import WorkflowError, check_cancel
from video_ai_studio.storage.openclaw import destination_url

SCRIPT = r"""(config=>{
 const {target,name,action}=config;
 const norm=s=>(s||'').normalize('NFKC').trim().replace(/\s+/g,' ').toLocaleLowerCase();
 const visible=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);
   return r.width>0&&r.height>0&&s.display!=='none'&&s.visibility!=='hidden'&&Number(s.opacity)>0&&
     !e.closest('[aria-hidden=true],[inert]')&&e.getAttribute('aria-disabled')!=='true'&&!e.disabled;};
 const page=new URL(location.href), expected=new URL(target);
 const same=page.origin===expected.origin&&(expected.pathname==='/profile.php'?
   page.pathname==='/profile.php'&&page.searchParams.get('id')===expected.searchParams.get('id'):
   page.pathname.replace(/\/$/,'')===expected.pathname.replace(/\/$/,''));
 // Facebook may open the composer as its own page (/post/create) instead of a modal on the Page.
 const create=page.origin===expected.origin&&/^\/post\/create\/?$/.test(page.pathname);
 if(!same&&!create)return {ready:false,reason:'destination'};
 const heading=Array.from(document.querySelectorAll('h1,h2')).some(e=>e.getClientRects().length&&norm(e.innerText)===norm(name));
 const managed=Array.from(document.querySelectorAll('h1,h2')).some(e=>e.getClientRects().length&&['quản lý trang','manage page'].includes(norm(e.innerText)));
 const dialogs=Array.from(document.querySelectorAll('[role=dialog]')).filter(visible);
 // The full-page composer first renders as an empty dialog that only carries its label; it is
 // still loading, not an unrelated dialog.
 const composer=dialogs.find(e=>/Tạo bài viết|Create post|Tạo thước phim|Create reel/i.test(e.innerText)||/^(Tạo bài viết|Create post)$/i.test((e.getAttribute('aria-label')||'').trim()));
 const buttons=e=>Array.from(e.querySelectorAll('[role=button],button')).filter(visible);
 const label=e=>(e.getAttribute('aria-label')||e.innerText||'').trim();
 if(composer){
   const pending=Array.from(composer.querySelectorAll('[contenteditable=true]')).some(e=>e.innerText.trim())||Array.from(document.querySelectorAll('input[type=file]')).some(e=>e.files.length);
   if(pending)return {ready:false,reason:'draft'};
   const editor=Array.from(composer.querySelectorAll('[contenteditable=true]')).filter(visible);
   if(!editor.length)return {ready:false,reason:'loading'};
   const lines=composer.innerText.split('\n').map(s=>s.trim()).filter(Boolean);
   // The full-page composer names the acting Page only in its preview card.
   const preview=lines.findIndex(s=>/^(Bản xem trước|Preview)$/i.test(s));
   const actor=create?(preview>=0?lines[preview+1]||'':''):lines[1]||'';
   if(create&&!actor)return {ready:false,reason:'loading',page:'create'};
   const actorMatches=norm(actor)===norm(name);
   const draft=editor.some(e=>e.innerText.trim())||Array.from(document.querySelectorAll('input[type=file]')).some(e=>e.files.length);
   const located=create||heading&&managed;
   // Attaching a video turns this page into "Create reel" and removes the preview card, so the
   // verified identity is remembered on this document only (a reload/navigation clears it).
   if(create&&actorMatches&&!draft)window.__videoOtComposer={target,name};
   return {ready:located&&actorMatches&&!draft,reason:draft?'draft':!actorMatches?'actor':!located?'loading':'none',actor:actor.slice(0,200),page:create?'create':'page'};
 }
 if(!heading){
   const login=!!document.querySelector('input[type=password]');
   return {ready:false,reason:login?'login':'loading'};
 }
 const phrases=[`Chuyển sang ${name} để`,`Chuyển sang Trang của ${name} để`,
   `Switch to ${name}`,`Switch into ${name}`].map(norm);
 const switchDialog=dialogs.find(e=>phrases.some(p=>norm(e.innerText).includes(p)));
 const switchButton=switchDialog&&buttons(switchDialog).find(e=>/^(Chuyển|Switch|Switch now)$/i.test(label(e)));
 const banner=phrases.some(p=>norm(document.body.innerText).includes(p));
 const pageSwitch=!dialogs.length&&banner&&buttons(document).find(e=>/^(Chuyển|Switch|Switch now)$/i.test(label(e)));
 const switchControl=switchButton||pageSwitch;
 const candidates=!dialogs.length?buttons(document).filter(e=>/^(Bạn đang nghĩ gì|What's on your mind)/i.test(label(e))):[];
 const open=candidates.length>0;
 const hit=e=>{e.scrollIntoView({block:'center',behavior:'instant'});const r=e.getBoundingClientRect(),h=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return h&&(h===e||e.contains(h));};
 const stage=switchDialog?'confirm':'banner';
 if(action==='switch'&&switchControl&&hit(switchControl)){switchControl.click();return {ready:false,reason:'loading',clicked:stage};}
 if(action==='open'&&open&&!banner){const control=candidates.find(hit);if(control){control.click();return {ready:false,reason:'loading',clicked:'open'};}}
 return {ready:false,reason:switchControl?'switch':open&&!banner?'open':dialogs.length?'dialog':'loading',stage};
})(CONFIG_JSON)"""


async def inspect_page_session(runtime, target, name, cancel):
    check_cancel(cancel)
    tabs = await runtime._browser_request("GET", "/json/list")
    tab = None
    work_tab = getattr(runtime, "_work_tab_id", None)
    for item in tabs:
        if item.get("type") != "page" or (work_tab and item.get("id") != work_tab):
            continue
        try:
            same_page = destination_url("facebook_page", item.get("url", "")) == target
        except WorkflowError:
            same_page = False
        # The Page may redirect this exact owned tab to /post/create before inspection starts.
        # The script below must still verify the preview's acting Page; the URL alone is not proof.
        if same_page or (work_tab and composer_page(item.get("url", ""), target)):
            tab = item
            break
    if not tab:
        return {"ready": False, "reason": "destination"}
    endpoint = tab.get("webSocketDebuggerUrl", "")
    if not endpoint.startswith(f"ws://127.0.0.1:{runtime.port}/devtools/page/"):
        raise WorkflowError("openclaw.browser_error")
    async with (
        asyncio.timeout(40),
        aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=40), trust_env=False) as client,
    ):
        async with client.ws_connect(endpoint) as socket:
            counter, clicked, opened, refreshed = 0, set(), False, False
            last = {"ready": False, "reason": "loading"}
            deadline = asyncio.get_running_loop().time() + 35
            while asyncio.get_running_loop().time() < deadline:
                check_cancel(cancel)
                action = (
                    "switch"
                    if last["reason"] == "switch" and last.get("stage") not in clicked
                    else "open"
                    if last["reason"] == "open" and not opened
                    else "inspect"
                )
                expression = SCRIPT.replace(
                    "CONFIG_JSON", json.dumps({"target": target, "name": name, "action": action})
                )
                counter += 1
                await socket.send_json(
                    {
                        "id": counter,
                        "method": "Runtime.evaluate",
                        "params": {
                            "expression": expression,
                            "returnByValue": True,
                            "userGesture": True,
                        },
                    }
                )
                while True:
                    check_cancel(cancel)
                    try:
                        message = await asyncio.wait_for(socket.receive_json(), 0.2)
                    except TimeoutError:
                        continue
                    if message.get("id") == counter:
                        last = message.get("result", {}).get("result", {}).get("value", {})
                        break
                if not isinstance(last, dict) or "reason" not in last:
                    last = {"ready": False, "reason": "loading"}
                if last["reason"] in {"login", "draft", "destination", "dialog"}:
                    return last
                if not refreshed:
                    # Switching the Page affects every tab in this profile. An
                    # old tab can retain a stale switch dialog/acting identity.
                    # Reload only after ruling out draft content and other dialogs.
                    counter += 1
                    await socket.send_json({"id": counter, "method": "Page.reload", "params": {}})
                    while True:
                        check_cancel(cancel)
                        try:
                            message = await asyncio.wait_for(socket.receive_json(), 0.2)
                        except TimeoutError:
                            continue
                        if message.get("id") == counter:
                            break
                    refreshed = True
                    last = {"ready": False, "reason": "loading"}
                    await asyncio.sleep(0.5)
                    continue
                if last.get("ready"):
                    return last
                if last["reason"] in {"login", "actor", "draft", "destination", "dialog"}:
                    return last
                if last.get("clicked") in {"banner", "confirm"}:
                    clicked.add(last["clicked"])
                    await asyncio.sleep(0.6)
                elif last.get("clicked") == "open":
                    opened = True
                await asyncio.sleep(0.2)
            return last


def composer_page(url, target):
    """True for Facebook's full-page composer on the target Page's host."""
    page, expected = urlsplit(url), urlsplit(target)
    same_host = (page.scheme, page.netloc) == (expected.scheme, expected.netloc)
    return same_host and page.path.rstrip("/") == "/post/create"


def prepare_page_session(runtime, target, name, cancel):
    try:
        return asyncio.run(inspect_page_session(runtime, target, name, cancel))
    except (aiohttp.ClientError, TimeoutError, OSError, ValueError, KeyError, TypeError):
        return {"ready": False, "reason": "loading"}


def preparation_error(result):
    if result.get("verified_by") != "facebook_dom":
        return WorkflowError("openclaw.login_required")
    return WorkflowError(
        {
            "login": "openclaw.login_required",
            "destination": "openclaw.wrong_target",
            "actor": "openclaw.facebook_actor",
            "draft": "openclaw.facebook_draft",
            "dialog": "openclaw.facebook_dialog",
        }.get(result.get("reason"), "openclaw.facebook_loading")
    )
