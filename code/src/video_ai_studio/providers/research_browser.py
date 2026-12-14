"""Read public search result cards in an isolated installed browser; stop on verification."""

import asyncio
from urllib.parse import urlencode, urlsplit

from video_ai_studio.domain.workflow import WorkflowError, check_cancel
from video_ai_studio.providers.guest_browser import browser_session
from video_ai_studio.services.connectivity import network_policy

INSPECT = r"""(() => {
  const blocked = /\/sorry\//.test(location.pathname)
    || /captcha|security verification|unusual traffic|安全验证|验证码/i.test(document.title)
    || /our systems have detected unusual traffic|verify you are human/i.test(document.body.innerText);
  const headings = location.hostname.endsWith('bing.com')
    ? document.querySelectorAll('li.b_algo h2') : document.querySelectorAll('h3');
  return {blocked, rows: [...headings].slice(0, 40).map(h => {
    const a = h.closest('a') || h.querySelector('a');
    let parent = h.closest('li.b_algo');
    if (!parent) {
      parent = h.parentElement;
      for (let i = 0; i < 3 && parent?.parentElement; i++) parent = parent.parentElement;
    }
    return {url: a?.href || '', title: h.innerText,
            description: (parent?.innerText || '').slice(0, 2000)};
  })};
})()"""


async def _rows(port, term, language, cancel, days, country, engine="google"):
    import aiohttp

    endpoint = f"http://127.0.0.1:{port}"
    params = {"q": term, "num": 20, "hl": language}
    if days:
        params["tbs"] = "qdr:w" if days == 7 else "qdr:m"
    if country != "ALL":
        params["gl"] = country.lower()
    source = "https://www.google.com/search?" + urlencode(params)
    if engine == "bing":
        params = {
            "q": term,
            "count": 30,
            "setlang": language,
            "mkt": {"VN": "vi-VN", "CN": "zh-CN", "US": "en-US", "ALL": "en-US"}[country],
        }
        if days:
            params["qft"] = 'interval="7"' if days == 7 else 'interval="9"'
        source = "https://www.bing.com/search?" + urlencode(params)
    async with aiohttp.ClientSession(
        timeout=aiohttp.ClientTimeout(total=8), trust_env=False
    ) as client:
        async with client.put(endpoint + "/json/new?about:blank") as response:
            target = await response.json()
        ws_url = target["webSocketDebuggerUrl"]
        u = urlsplit(ws_url)
        if u.hostname != "127.0.0.1" or u.port != port:
            raise WorkflowError("content.search_failed")
        async with client.ws_connect(ws_url) as socket:
            sequence = 0

            async def rpc(method, params=None):
                nonlocal sequence
                sequence += 1
                identifier = sequence
                await socket.send_json({"id": identifier, "method": method, "params": params or {}})
                while True:
                    check_cancel(cancel)
                    try:
                        message = await socket.receive_json(timeout=0.25)
                    except TimeoutError:
                        continue
                    if message.get("id") == identifier:
                        if "error" in message:
                            raise WorkflowError("content.search_failed")
                        return message.get("result", {})

            await rpc("Page.enable")
            await rpc("Runtime.enable")
            await rpc("Page.navigate", {"url": source})
            for _ in range(12):
                for _ in range(10):
                    check_cancel(cancel)
                    network_policy().require_internet()
                    await asyncio.sleep(0.1)
                result = await rpc(
                    "Runtime.evaluate", {"expression": INSPECT, "returnByValue": True}
                )
                value = result.get("result", {}).get("value", {})
                if value.get("blocked"):
                    raise WorkflowError("content.search_blocked")
                rows = value.get("rows", [])
                if rows:
                    return rows, source
    return [], source


def browser_index_rows(term, language, cancel, days=0, country="ALL"):
    import aiohttp

    check_cancel(cancel)
    network_policy().require_internet()
    result, port = None, None

    async def read_sources(port):
        last_error, last_result = None, ([], "https://www.bing.com/search")
        for engine in ("google", "bing"):
            check_cancel(cancel)
            network_policy().require_internet()
            try:
                rows, source = await asyncio.wait_for(
                    _rows(port, term, language, cancel, days, country, engine), timeout=20
                )
                last_result = rows, source
                if rows:
                    return last_result
                last_error = None
            except WorkflowError as error:
                if error.key.startswith("network.") or error.key == "status.cancelled":
                    raise
                last_error = error
            except (TimeoutError, OSError, ValueError, KeyError, aiohttp.ClientError):
                last_error = WorkflowError("content.search_failed")
        if last_error:
            raise last_error
        return last_result

    try:
        with network_policy().operation(cancel), browser_session(cancel) as port:
            result = asyncio.run(read_sources(port))
    except (TimeoutError, OSError, ValueError, KeyError, aiohttp.ClientError) as exc:
        raise WorkflowError("content.search_failed") from exc
    finally:
        if port is not None:
            from video_ai_studio.providers.platform_search import browser_closed

            if not browser_closed(port):
                raise WorkflowError("content.browser_cleanup_failed")
    return result
