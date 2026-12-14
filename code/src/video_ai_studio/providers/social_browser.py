"""Open a visible Facebook composer in the app-owned tab; never upload or submit."""

import asyncio

import aiohttp

from video_ai_studio.domain.workflow import WorkflowError, check_cancel


async def open_facebook_composer(runtime, target, cancel):
    check_cancel(cancel)
    tabs = await runtime._browser_request("GET", "/json/list")
    tab = next(
        (
            t
            for t in tabs
            if t.get("type") == "page" and t.get("url", "").rstrip("/") == target.rstrip("/")
        ),
        None,
    )
    if not tab:
        return False
    endpoint = tab.get("webSocketDebuggerUrl", "")
    if not endpoint.startswith(f"ws://127.0.0.1:{runtime.port}/devtools/page/"):
        raise WorkflowError("openclaw.browser_error")
    async with (
        asyncio.timeout(8),
        aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=8), trust_env=False) as client,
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
                        result = await asyncio.wait_for(socket.receive_json(), timeout=0.2)
                    except TimeoutError:
                        continue
                    if result.get("id") == counter:
                        return result

            expression = """(async()=>{
              const visible=e=>{const r=e.getBoundingClientRect();const s=getComputedStyle(e);
                return r.width>0&&r.height>0&&s.display!=='none'&&s.visibility!=='hidden'&&Number(s.opacity)>0&&
                  s.pointerEvents!=='none'&&!e.closest('[aria-hidden=true],[inert]')&&e.getAttribute('aria-disabled')!=='true'&&!e.disabled;};
              const dialogs=Array.from(document.querySelectorAll('[role=dialog]')).filter(visible);
              if(dialogs.length)return {open:dialogs.some(e=>/Tạo bài viết|Create post/i.test(e.innerText)&&e.querySelector('[contenteditable=true],[role=textbox],textarea'))};
              const candidates=Array.from(document.querySelectorAll('[role=button]')).filter(e=>
                /^(Bạn đang nghĩ gì|What's on your mind)/i.test((e.getAttribute('aria-label')||e.innerText||'').trim())&&visible(e));
              for(const e of candidates){
                e.scrollIntoView({block:'center',behavior:'instant'});
                // requestAnimationFrame may stop entirely when Chrome is occluded.
                await new Promise(r=>setTimeout(r,50));
                const b=e.getBoundingClientRect(),x=b.x+b.width/2,y=b.y+b.height/2;
                const hit=document.elementFromPoint(x,y);
                if(x>=0&&y>=0&&x<innerWidth&&y<innerHeight&&hit&&(hit===e||e.contains(hit))){
                  e.click();return {clicked:true};
                }
              }
              return {open:false};
            })()"""
            deadline = asyncio.get_running_loop().time() + 5
            while True:
                result = await call(
                    "Runtime.evaluate",
                    {
                        "expression": expression,
                        "returnByValue": True,
                        "awaitPromise": True,
                        "userGesture": True,
                    },
                )
                point = result.get("result", {}).get("result", {}).get("value", {})
                if point.get("open"):
                    return True
                if point.get("clicked"):
                    break
                if asyncio.get_running_loop().time() >= deadline:
                    return False
                await asyncio.sleep(0.2)
            for _ in range(15):
                result = await call(
                    "Runtime.evaluate",
                    {
                        "expression": "Array.from(document.querySelectorAll('[role=dialog]')).some(e=>e.getClientRects().length&&/Tạo bài viết|Create post/i.test(e.innerText)&&e.querySelector('[contenteditable=true],[role=textbox],textarea'))",
                        "returnByValue": True,
                    },
                )
                if result.get("result", {}).get("result", {}).get("value") is True:
                    return True
                await asyncio.sleep(0.1)
            return False


def prepare_facebook_composer(runtime, target, cancel):
    try:
        return asyncio.run(open_facebook_composer(runtime, target, cancel))
    except (aiohttp.ClientError, OSError, TimeoutError, KeyError, TypeError):
        # The agent can inspect the page if the optional UI hint is unavailable.
        return False
