"""Finite Page/Reel publishing steps in the owned tab; submit once, verify separately."""

import asyncio
import json
import re
from urllib.parse import parse_qs, urlsplit

import aiohttp

from video_ai_studio.domain.workflow import Progress, WorkflowError, check_cancel
from video_ai_studio.providers.browser_tabs import TAB_STATE

STATE = r"""(c=>{
 const norm=s=>(s||'').normalize('NFKC').replace(/[\u200b\ufeff]/g,'').trim().replace(/\s+/g,' ');
 const shown=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.height>0&&s.display!=='none'&&s.visibility!=='hidden'&&Number(s.opacity)>0&&!e.closest('[aria-hidden=true],[inert]');};
 const enabled=e=>shown(e)&&!e.disabled&&e.getAttribute('aria-disabled')!=='true';
 const label=e=>norm(e.getAttribute('aria-label')||e.innerText||'');
 const page=new URL(location.href),target=new URL(c.target);
 const same=page.origin===target.origin&&page.pathname===target.pathname&&(target.pathname!=='/profile.php'||page.searchParams.get('id')===target.searchParams.get('id'));
 // Facebook may open the composer as its own page instead of a modal on the Page.
 const create=page.origin===target.origin&&/^\/post\/create\/?$/.test(page.pathname);
 // Facebook marks the underlying Page aria-hidden while its own composer is open.
 // Its rendered headings still identify the Page; interactive controls remain scoped to the modal.
 const headings=Array.from(document.querySelectorAll('h1,h2')).filter(e=>e.getClientRects().length).map(e=>norm(e.innerText));
 const managedPage=same&&headings.includes(norm(c.name))&&headings.some(s=>/^(Quản lý trang|Manage Page)$/i.test(s));
 const mediaLink=u=>{try{const p=new URL(u);return p.hostname===target.hostname&&(/^\/reel\/[0-9]+\/?$/.test(p.pathname)||/^\/[^/]+\/(?:videos|posts)\/[^/]+\/?$/.test(p.pathname)||/^\/watch\/?$/.test(p.pathname)&&/^\d+$/.test(p.searchParams.get('v')||'')||p.pathname==='/permalink.php'&&p.searchParams.has('story_fbid')&&p.searchParams.has('id'));}catch{return false;}};
 const articles=Array.from(document.querySelectorAll('[role=article],[data-pagelet*="FeedUnit"]')).filter(e=>!e.closest('[role=dialog]'));
 const prefix=norm(c.caption).slice(0,80);
 // Some Page feeds omit article roles and populate the timestamp permalink only on hover.
 for(const v of document.querySelectorAll('video')){if(v.closest('[role=dialog]'))continue;let p=v.parentElement;for(let i=0;i<24&&p;i++,p=p.parentElement){const text=norm(p.innerText);if(text.length>12000)break;if(p.querySelectorAll('video').length===1&&text.includes(prefix.slice(0,32))&&text.includes(norm(c.name))){articles.push(p);break;}}}
 const matching=articles.filter(e=>prefix.length>=8&&norm(e.innerText).includes(prefix)&&norm(e.innerText).includes(norm(c.name)));
 const links=Array.from(new Set(matching.flatMap(e=>Array.from(e.querySelectorAll('a[href]')).map(a=>a.href).filter(mediaLink))));
 const allLinks=Array.from(new Set(Array.from(document.querySelectorAll('a[href]')).filter(a=>!a.closest('[role=dialog]')).map(a=>a.href).filter(mediaLink)));
 const dialogs=Array.from(document.querySelectorAll('[role=dialog]')).filter(shown);
 const roots=dialogs.filter(e=>!dialogs.some(p=>p!==e&&p.contains(e)));
 const titles={composer:/^(Tạo bài viết|Create post|Tạo thước phim|Create reel)$/i,reel_edit:/^(Chỉnh sửa thước phim|Edit reel)$/i,reel_settings:/^(Cài đặt thước phim|Reel settings)$/i,post_settings:/^(Cài đặt bài viết|Post settings)$/i,post_offer:/^(Tạo điều kiện để dễ liên hệ với bạn hơn|Make it easier to contact you|Make it easier for people to contact you)$/i};
 const d=roots.length===1?roots[0]:null;
 // On the full-page composer the acting Page is named only in its preview card.
 const lines=d?(d.innerText||'').split('\n').map(norm).filter(Boolean):[];
 const preview=lines.findIndex(s=>/^(Bản xem trước|Preview)$/i.test(s));
 // Attaching a video removes that card; the Page check marked this document (see facebook_session).
 const marked=window.__videoOtComposer||{};
 const identity=managedPage||create&&(preview>=0&&lines[preview+1]===norm(c.name)||marked.target===c.target&&marked.name===c.name);
 // The first text line is not always the title: Facebook can place an upload badge ("100%") before it.
 // It also keeps one dialog (aria-label "Create post") and slides earlier screens out as aria-hidden,
 // so the visible heading decides the screen before the dialog label or raw text.
 const named=d?[...Array.from(d.querySelectorAll('h1,h2,h3,[role=heading]')).filter(shown).map(e=>e.innerText),d.getAttribute('aria-label'),...(d.innerText||'').split('\n').slice(0,8)].map(norm).filter(Boolean):[];
 const title=named.find(s=>Object.values(titles).some(r=>r.test(s)))||'';
 const stage=d?Object.keys(titles).find(k=>titles[k].test(title))||'unknown':'closed';
 const base={stage,identity,url:location.href,links,all_links:allLinks};
 if(!identity&&stage!=='closed')return {...base,reason:'identity'};
 if(!d){
   if(c.action==='reveal'){
     const anchors=Array.from(new Set(matching.flatMap(p=>{const v=p.querySelector('video');if(!v)return [];const top=v.getBoundingClientRect().top;return Array.from(p.querySelectorAll('a[href]')).filter(a=>{const u=new URL(a.href),r=a.getBoundingClientRect();return shown(a)&&u.pathname==='/profile.php'&&!u.searchParams.has('id')&&r.top<top&&r.height<60;});})));
     if(anchors.length===1){const a=anchors[0];a.scrollIntoView({block:'center',behavior:'instant'});const r=a.getBoundingClientRect();return {...base,hover:{x:r.x+r.width/2,y:r.y+r.height/2}};}
   }
   return base;
 }
 const editors=Array.from(d.querySelectorAll('[contenteditable=true],textarea')).filter(shown);
 const editor=editors.length===1?editors[0]:null;
 const content=editor?norm(editor.value===undefined?editor.innerText:editor.value):'';
 const buttons=Array.from(d.querySelectorAll('[role=button],button')).filter(enabled);
 const next=buttons.filter(e=>/^(Tiếp|Next)$/i.test(label(e)));
 const post=buttons.filter(e=>/^(Đăng|Post|Publish)$/i.test(label(e)));
 const audience=buttons.some(e=>/^(Công khai|Public)$|^(Đối tượng của bài viết|Post audience|Audience)\s+(Công khai|Public)$|^(Chỉnh sửa quyền riêng tư|Edit privacy).*?(Công khai|Public)[.]?$/i.test(label(e)));
 const switchers=Array.from(d.querySelectorAll('[role=switch],[role=checkbox],input[type=checkbox]')).filter(shown);
 const aiControl=switchers.find(e=>/nhãn AI|AI label/i.test((e.getAttribute('aria-label')||'')+' '+(e.closest('label')?.innerText||'')+' '+(e.parentElement?.innerText||'')));
 const ai=aiControl?(aiControl.type==='checkbox'?aiControl.checked:aiControl.getAttribute('aria-checked')==='true'):buttons.some(e=>/^(Nhãn AI đang bật|AI label on)$/i.test(label(e)))?true:buttons.some(e=>/^(Nhãn AI đang tắt|AI label off)$/i.test(label(e)))?false:null;
 const percentages=Array.from(d.querySelectorAll('span')).filter(shown).map(e=>norm(e.innerText)).filter(s=>/^\d{1,3}%$/.test(s)).map(s=>Number(s.slice(0,-1)));
 // The full-page composer reports the upload as one line, e.g. "Đang tải lên 15%".
 const uploading=lines.some(s=>{const m=/^(?:Đang tải lên|Uploading)\s*(\d{1,3})%$/i.exec(s);return m&&Number(m[1])<100;});
 // It then checks for copyrighted content for minutes; Post is clickable throughout, so wait it out.
 const checking=lines.some(s=>/^(Đang kiểm tra nội dung có bản quyền|Checking for copyrighted content)/i.test(s));
 const loading=create&&Array.from(d.querySelectorAll('[aria-label]')).filter(shown).some(e=>/^(Đang tải\.\.\.|Loading\.\.\.|Đang tải bản xem trước video|Loading video preview)$/i.test(norm(e.getAttribute('aria-label'))));
 const busy=uploading||checking||loading||percentages.some(n=>n<100)||Array.from(d.querySelectorAll('[role=progressbar],progress')).some(shown);
 const state={...base,editor:!!editor,caption_matches:!!editor&&content===norm(c.caption),caption_empty:!content,ai,audience,busy,next:next.length===1&&!create,post:post.length===1,video:!!d.querySelector('video,[aria-label*="Gỡ file đính kèm"],[aria-label*="Remove attachment"],[aria-label="Gỡ video"],[aria-label*="Remove video"],[aria-label*="Xóa video"]')};
 const click=e=>{e.scrollIntoView({block:'center',behavior:'instant'});const r=e.getBoundingClientRect(),h=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);if(!(h===e||e.contains(h)))return false;e.click();return true;};
 if(c.action==='dismiss'&&stage==='post_offer'&&/WhatsApp/i.test(d.innerText)){const later=buttons.filter(e=>/^(Lúc khác|Not now|Later)$/i.test(label(e)));return {...state,clicked:later.length===1&&click(later[0])};}
 if(c.action==='focus'&&editor&&(!content||content===norm(c.caption))){editor.focus();const s=getSelection(),r=document.createRange();r.selectNodeContents(editor);s.removeAllRanges();s.addRange(r);return {...state,focused:true};}
 if(c.action==='ai'&&aiControl&&ai!==c.synthetic)return {...state,clicked:click(aiControl)};
 if(c.action==='next'&&next.length===1&&state.video&&!busy&&(stage==='reel_edit'||state.caption_matches))return {...state,clicked:click(next[0])};
 if(c.action==='submit'&&post.length===1&&state.video&&!busy&&audience&&ai===c.synthetic&&(state.caption_matches||c.caption_verified&&!editor))return {...state,clicked:click(post[0])};
 return state;
})(CONFIG_JSON)"""


def same_page(url, target):
    """Same Page URL, including profile.php?id=..., ignoring other query parameters."""
    page, expected = urlsplit(url), urlsplit(target)
    if (page.netloc, page.path.rstrip("/")) != (expected.netloc, expected.path.rstrip("/")):
        return False
    if expected.path.rstrip("/") == "/profile.php":
        return parse_qs(page.query).get("id") == parse_qs(expected.query).get("id")
    return True


def post_link(url, target):
    """A permalink of a post/Reel/video on the target's host (mirrors STATE's mediaLink)."""
    page = urlsplit(url)
    query = parse_qs(page.query)
    return page.netloc == urlsplit(target).netloc and bool(
        re.fullmatch(r"/reel/\d+/?|/[^/]+/(?:videos|posts)/[^/]+/?", page.path)
        or page.path.rstrip("/") == "/watch"
        and re.fullmatch(r"\d+", (query.get("v") or [""])[0])
        or page.path == "/permalink.php"
        and "story_fbid" in query
        and "id" in query
    )


class FacebookSteps:
    # Facebook renders a new screen in parts (Post before audience/caption/AI controls),
    # so a missing precondition only fails once the screen had this long to settle.
    settle = 15.0
    # Facebook enables Post while it still uploads/checks the video and can briefly show no progress
    # between those phases; only submit after this long without any busy signal.
    quiet = 3.0
    # Clicking Post once is the success point. A posted Reel only appears on the Page after Facebook
    # processes it (minutes for large files), so the link is a short best-effort look, not a gate.
    verify_wait = 60.0
    reload_every = 45.0
    first_reload = 8.0

    def __init__(self, socket, target, name, caption, synthetic, cancel):
        self.socket, self.cancel, self.counter = socket, cancel, 0
        self.config = dict(target=target, name=name, caption=caption, synthetic=synthetic)

    async def call(self, method, params):
        check_cancel(self.cancel)
        self.counter += 1
        await self.socket.send_json({"id": self.counter, "method": method, "params": params})
        while True:
            check_cancel(self.cancel)
            try:
                message = await asyncio.wait_for(self.socket.receive_json(), 0.2)
            except TimeoutError:
                continue
            if message.get("id") != self.counter:
                continue
            if message.get("error") or message.get("result", {}).get("exceptionDetails"):
                raise WorkflowError("openclaw.facebook_steps_failed")
            return message.get("result", {})

    async def state(self, action="inspect", **params):
        result = await self.call(
            "Runtime.evaluate",
            {
                "expression": STATE.replace(
                    "CONFIG_JSON", json.dumps(dict(self.config, action=action, **params))
                ),
                "returnByValue": True,
                "userGesture": action != "inspect",
            },
        )
        value = result.get("result", {}).get("value")
        if not isinstance(value, dict) or value.get("reason") == "identity":
            raise WorkflowError("openclaw.wrong_target")
        return value

    async def finish(self, report, timeout, *, before_submit=None):
        deadline = asyncio.get_running_loop().time() + timeout
        caption_verified, typed, advanced, previous, entered = False, False, {}, None, 0.0
        last_busy = asyncio.get_running_loop().time()
        report(Progress("social_flow.content", message="openclaw.facebook_content"))
        baseline = set((await self.state()).get("all_links", []))
        while asyncio.get_running_loop().time() < deadline:
            state = await self.state()
            stage = state["stage"]
            if state.get("links"):
                raise WorkflowError(
                    "openclaw.verify_needed"
                )  # Existing matching post: never submit twice.
            if stage not in {"composer", "reel_edit", "reel_settings", "post_settings"}:
                raise WorkflowError("openclaw.facebook_steps_failed")
            if stage != previous:
                previous, entered = stage, asyncio.get_running_loop().time()
                report(Progress("social_flow.content", message="openclaw.facebook_step_" + stage))
            now = asyncio.get_running_loop().time()
            if state.get("busy"):
                last_busy = now
            # Waiting for an upload or copyright check does not use up the settle window.
            settling = now - max(entered, last_busy) < self.settle
            if state.get("editor"):
                if state.get("caption_matches"):
                    caption_verified = True
                elif not state.get("caption_empty") or typed:
                    if settling:  # The editor may still be filling in; never type twice.
                        await asyncio.sleep(0.3)
                        continue
                    raise WorkflowError("openclaw.facebook_caption_mismatch")
                else:
                    if not (await self.state("focus")).get("focused"):
                        raise WorkflowError("openclaw.facebook_steps_failed")
                    await self.call("Input.insertText", {"text": self.config["caption"]})
                    typed = True
                    await asyncio.sleep(0.2)
                    continue
            if state.get("ai") is not None and state["ai"] != self.config["synthetic"]:
                if not (await self.state("ai")).get("clicked"):
                    raise WorkflowError("openclaw.facebook_settings_failed")
                await asyncio.sleep(0.2)
                if (await self.state()).get("ai") != self.config["synthetic"]:
                    raise WorkflowError("openclaw.facebook_settings_failed")
                continue
            if state.get("busy"):
                report(
                    Progress(
                        "social_flow.content",
                        state="waiting",
                        message="openclaw.facebook_wait_upload",
                    )
                )
            elif stage in advanced and asyncio.get_running_loop().time() - advanced[stage] > 12:
                raise WorkflowError("openclaw.facebook_steps_failed")
            elif state.get("next") and state.get("video") and stage not in advanced:
                if not (await self.state("next")).get("clicked"):
                    raise WorkflowError("openclaw.facebook_steps_failed")
                advanced[stage] = asyncio.get_running_loop().time()
            elif state.get("post") and caption_verified and now - last_busy < self.quiet:
                await asyncio.sleep(0.3)
                continue
            elif state.get("post") and caption_verified:
                ready = state.get("video") and state.get("audience")
                if not ready or state.get("ai") != self.config["synthetic"]:
                    if settling:
                        await asyncio.sleep(0.3)
                        continue
                    if not state.get("video"):
                        raise WorkflowError("openclaw.facebook_file_failed")
                    raise WorkflowError("openclaw.facebook_settings_failed")
                report(
                    Progress(
                        "social_flow.content",
                        state="done",
                        message="openclaw.facebook_content_ready",
                    )
                )
                if before_submit is not None:
                    before_submit()
                report(
                    Progress(
                        "social_flow.submit", percent=90, message="openclaw.facebook_submitting"
                    )
                )
                if not (await self.state("submit", caption_verified=caption_verified)).get(
                    "clicked"
                ):
                    raise WorkflowError("openclaw.facebook_steps_failed")
                report(Progress("social_flow.submit", state="done", message="social.flow.receipt"))
                return await self.find_result(report, baseline)
            await asyncio.sleep(0.3)
        raise WorkflowError("openclaw.facebook_steps_timeout")

    async def find_result(self, report, baseline):
        report(
            Progress(
                "social_flow.verify", state="waiting", percent=95, message="social.flow.verify"
            )
        )
        start = asyncio.get_running_loop().time()
        deadline = start + self.verify_wait
        dismissed = False
        scrolls = 0
        reload_after = start + self.first_reload
        reloaded = False
        reveals = 0
        target = self.config["target"]
        while asyncio.get_running_loop().time() < deadline:
            try:
                state = await self.state()
            except WorkflowError:
                # Already submitted: an unreadable/changing screen (e.g. the full-page composer
                # finishing) only means "keep looking"; never submit again.
                state = None
            if state and state["stage"] == "post_offer" and not dismissed:
                if not (await self.state("dismiss")).get("clicked"):
                    raise WorkflowError("openclaw.facebook_steps_failed")
                dismissed = True
            on_page = bool(state) and same_page(state.get("url", ""), target)
            if state and state["stage"] == "closed":
                links = state.get("links") or [
                    u for u in state.get("all_links", []) if u not in baseline
                ]
                if links:
                    return links[:5]
                if not on_page and post_link(state.get("url", ""), target):
                    return [state["url"]]  # Facebook opened the new post itself.
                if on_page and reveals < 4:
                    point = (await self.state("reveal")).get("hover")
                    if isinstance(point, dict):
                        await self.call(
                            "Input.dispatchMouseEvent", dict(type="mouseMoved", **point)
                        )
                        reveals += 1
                        await asyncio.sleep(0.8)
                        continue
                if on_page and state.get("identity") and scrolls < 4:
                    await self.call(
                        "Runtime.evaluate", {"expression": "window.scrollBy(0,innerHeight*0.75)"}
                    )
                    scrolls += 1
                    await asyncio.sleep(1)
            if not state or state["stage"] == "closed":
                now = asyncio.get_running_loop().time()
                if now >= reload_after:
                    safe = await self.call(
                        "Runtime.evaluate", {"expression": TAB_STATE, "returnByValue": True}
                    )
                    if safe.get("result", {}).get("value", {}).get("safe"):
                        if reloaded:
                            report(
                                Progress(
                                    "social_flow.verify",
                                    state="waiting",
                                    percent=95,
                                    message="openclaw.facebook_verify_waiting",
                                    params=dict(
                                        minutes=int((now - start) // 60),
                                        limit=int(self.verify_wait // 60),
                                    ),
                                )
                            )
                        if on_page:
                            await self.call("Page.reload", {})
                        else:  # e.g. still on /post/create or the home feed after posting
                            await self.call("Page.navigate", {"url": target})
                        reloaded, scrolls, reveals = True, 0, 0
                        reload_after = now + self.reload_every
                        await asyncio.sleep(2)
                        await self.call("Runtime.evaluate", {"expression": "window.scrollTo(0,0)"})
            await asyncio.sleep(0.5)
        return []  # Submitted; Facebook has not shown the link yet.


async def finish_steps(
    runtime, target, name, tab_id, payload, report, cancel, timeout, before_submit, read_only=False
):
    if not read_only and payload.get("privacy") != "public":
        raise WorkflowError("openclaw.facebook_settings_failed")
    caption = payload.get("description") or payload.get("title") or ""
    if len(caption.strip()) < 8:
        raise WorkflowError("openclaw.facebook_caption_mismatch")
    tab = next(
        (
            t
            for t in await runtime._browser_request("GET", "/json/list")
            if t.get("type") == "page" and t.get("id") == tab_id
        ),
        None,
    )
    if not tab:
        raise WorkflowError("openclaw.tabs_changed")
    endpoint = tab.get("webSocketDebuggerUrl", "")
    if not endpoint.startswith(f"ws://127.0.0.1:{runtime.port}/devtools/page/"):
        raise WorkflowError("openclaw.browser_error")
    limit = timeout + 70 + (0 if read_only else FacebookSteps.verify_wait)
    async with (
        asyncio.timeout(limit),
        aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=limit), trust_env=False
        ) as client,
    ):
        async with client.ws_connect(endpoint) as socket:
            flow = FacebookSteps(
                socket, target, name, caption, payload.get("synthetic") is True, cancel
            )
            if read_only:
                return (await flow.state()).get("links", [])
            return await flow.finish(report, timeout, before_submit=before_submit)


def finish_facebook_post(
    runtime, target, name, tab_id, payload, report, cancel, *, timeout=300, before_submit=None
):
    try:
        return asyncio.run(
            finish_steps(
                runtime, target, name, tab_id, payload, report, cancel, timeout, before_submit
            )
        )
    except (aiohttp.ClientError, TimeoutError, OSError, ValueError, KeyError, TypeError):
        raise WorkflowError("openclaw.facebook_steps_failed") from None


def find_facebook_posts(runtime, target, name, tab_id, payload, cancel):
    try:
        return asyncio.run(
            finish_steps(
                runtime,
                target,
                name,
                tab_id,
                payload,
                lambda _: None,
                cancel,
                15,
                None,
                read_only=True,
            )
        )
    except (aiohttp.ClientError, TimeoutError, OSError, ValueError, KeyError, TypeError):
        raise WorkflowError("openclaw.verify_needed") from None


async def expand_result_caption(runtime, url, caption, cancel):
    tab = next(
        (
            t
            for t in await runtime._browser_request("GET", "/json/list")
            if t.get("type") == "page"
            and t.get("url", "").split("?", 1)[0].rstrip("/") == url.split("?", 1)[0].rstrip("/")
        ),
        None,
    )
    if not tab:
        return False
    endpoint = tab.get("webSocketDebuggerUrl", "")
    if not endpoint.startswith(f"ws://127.0.0.1:{runtime.port}/devtools/page/"):
        raise WorkflowError("openclaw.browser_error")
    async with (
        asyncio.timeout(6),
        aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=6), trust_env=False) as client,
    ):
        async with client.ws_connect(endpoint) as socket:
            flow = FacebookSteps(socket, url, "", caption, False, cancel)
            script = r"""(()=>{const caption=CAPTION;const norm=s=>(s||'').normalize('NFKC').trim().replace(/\s+/g,' ');const expected=norm(caption);if(expected.length<8)return false;if(norm(document.body.innerText).includes(expected.slice(0,100)))return true;const buttons=Array.from(document.querySelectorAll('[role=button],button,a')).filter(e=>e.getClientRects().length&&/^(Xem thêm|See more)$/i.test((e.getAttribute('aria-label')||e.innerText||'').trim()));for(const b of buttons){let p=b.parentElement;for(let i=0;i<4&&p;i++,p=p.parentElement){const text=norm(p.innerText);if(text.length<4000&&text.includes(expected.slice(0,16))){b.click();return true;}}}return false;})()""".replace(
                "CAPTION", json.dumps(caption)
            )
            for _ in range(12):
                result = await flow.call(
                    "Runtime.evaluate", {"expression": script, "returnByValue": True}
                )
                if result.get("result", {}).get("value") is True:
                    return True
                await asyncio.sleep(0.3)
    return False


def expand_facebook_caption(runtime, url, caption, cancel):
    try:
        return asyncio.run(expand_result_caption(runtime, url, caption, cancel))
    except (aiohttp.ClientError, TimeoutError, OSError, ValueError, KeyError, TypeError):
        return False  # Verification still requires matching DOM evidence afterwards.
