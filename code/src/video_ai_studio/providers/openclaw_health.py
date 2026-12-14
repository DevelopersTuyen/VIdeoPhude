"""Check the configured local model service before opening an agent turn."""

import asyncio

import httpx

from video_ai_studio.domain.workflow import Progress, WorkflowError, check_cancel
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.storage.openclaw import load_openclaw_model


def check_model_service(root, config, report, cancel, *, transport=None):
    model = load_openclaw_model(root, config)
    if model is None or model.provider != "ollama":
        return
    report(
        Progress("social", message="openclaw.checking_model", params={"endpoint": model.endpoint})
    )
    with network_policy().operation(cancel, model.endpoint):
        asyncio.run(_check(model, cancel, transport))
    return model


async def _check(model, cancel, transport):
    model.validate()
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(5, connect=2),
        trust_env=False,
        follow_redirects=False,
        transport=transport,
    ) as client:

        async def request():
            response = await client.get(model.endpoint.rstrip("/") + "/api/tags")
            response.raise_for_status()
            data = response.json()
            names = [
                row["name"].removesuffix(":latest")
                for row in data["models"]
                if isinstance(row.get("name"), str)
                and not row.get("remote_host")
                and "cloud" not in row["name"].lower()
            ]
            if model.model.removesuffix(":latest") not in names:
                raise WorkflowError("ai.not_installed", model=model.model)
            # Metadata only: never load/generate a model or download anything here.
            response = await client.post(
                model.endpoint.rstrip("/") + "/api/show", json={"model": model.model}
            )
            response.raise_for_status()
            capabilities = response.json().get("capabilities")
            if isinstance(capabilities, list) and "tools" not in capabilities:
                raise WorkflowError("ocsetup.no_tools")

        task = asyncio.create_task(request())
        try:
            while not task.done():
                check_cancel(cancel)
                await asyncio.sleep(0.1)
            return await task
        except WorkflowError:
            raise
        except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError):
            raise WorkflowError(
                "openclaw.model_service_unavailable", endpoint=model.endpoint
            ) from None
        finally:
            if not task.done():
                task.cancel()
            await asyncio.gather(task, return_exceptions=True)
