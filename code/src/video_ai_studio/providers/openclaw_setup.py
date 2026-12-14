"""Explicit OpenClaw install, model configuration and harmless tool-call checks."""

import asyncio
import json
import os
import re
import shutil
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import httpx

from video_ai_studio.domain.workflow import Progress, WorkflowError, check_cancel
from video_ai_studio.providers.model_manager import manage_ollama
from video_ai_studio.providers.openclaw import OpenClawRuntime, command_output
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.storage.config import parse_settings
from video_ai_studio.storage.openclaw import (
    load_openclaw_model,
    load_openclaw_settings,
    managed_model_path,
    model_environment,
    model_secret,
    openclaw_config_path,
    save_openclaw_model,
    save_openclaw_settings,
)

OPENCLAW_VERSION = "2026.11.1"


class OpenClawSetup:
    def __init__(self, root, *, runner=command_output):
        self.root, self.runner = Path(root), runner

    def inspect(self, report, cancel):
        result = {"node": "", "version": "", "configured": False}
        if node := shutil.which("node.exe" if os.name == "nt" else "node"):
            code, output = self.runner([node, "--version"], cancel)
            if not code and re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+\s*", output):
                result["node"] = output.strip()
        try:
            result.update(
                OpenClawRuntime(self.root, None, runner=self.runner).check(report, cancel)
            )
        except WorkflowError as error:
            if error.key not in {"openclaw.missing", "openclaw.unsupported"}:
                raise
        # Do not return argv or any config contents to the UI.
        return {key: result[key] for key in ("node", "version", "configured")}

    def install(self, report, cancel):
        with network_policy().operation(cancel):
            node = shutil.which("node.exe" if os.name == "nt" else "node")
            if not node:
                raise WorkflowError("ocsetup.node_required")
            code, output = self.runner([node, "--version"], cancel)
            numbers = re.fullmatch(r"v(\d+)\.(\d+)\.(\d+)\s*", output)
            version = tuple(map(int, numbers.groups())) if numbers else (0, 0, 0)
            if code or not ((version[0] == 24 and version >= (24, 16, 0)) or version >= (26, 1, 0)):
                raise WorkflowError("ocsetup.node_required")
            npm = Path(node).parent / "node_modules/npm/bin/npm-cli.js"
            if not npm.is_file():
                raise WorkflowError("ocsetup.node_required")
            code, output = self.runner([node, str(npm), "--version"], cancel)
            match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)\s*", output)
            if code or not match:
                raise WorkflowError("ocsetup.install_failed")
            scripts = (
                ["--allow-scripts=openclaw"]
                if tuple(map(int, match.groups())) >= (11, 16, 0)
                else []
            )
            prefix = self.root / "runtimes/openclaw" / uuid4().hex[:12]
            prefix.mkdir(parents=True)
            report(Progress("openclaw", message="ocsetup.installing"))
            code, _ = self.runner(
                [
                    node,
                    str(npm),
                    "install",
                    "--prefix",
                    str(prefix),
                    "--registry=https://registry.npmjs.org",
                    "--no-audit",
                    "--no-fund",
                    *scripts,
                    "openclaw@" + OPENCLAW_VERSION,
                ],
                cancel,
                timeout=1800,
            )
            check_cancel(cancel)
            entry = prefix / "node_modules/openclaw/openclaw.mjs"
            if code or not entry.is_file():
                raise WorkflowError("ocsetup.install_failed")
            old = load_openclaw_settings(self.root)
            save_openclaw_settings(self.root, replace(old, executable=str(entry.resolve())))
            try:
                result = self.inspect(report, cancel)
                if not result["version"]:
                    raise WorkflowError("ocsetup.install_failed")
                return result
            except BaseException:
                save_openclaw_settings(self.root, old)
                raise

    def configure(self, model, key, clear_key, report, cancel):
        check_cancel(cancel)
        runtime = OpenClawRuntime(self.root, None, runner=self.runner)
        checked = runtime.check(report, cancel)
        previous = load_openclaw_settings(self.root)
        save_openclaw_model(self.root, model, key, clear_key=clear_key)
        try:
            environment = model_environment(self.root)
            environment["OPENCLAW_CONFIG_PATH"] = str(
                openclaw_config_path(load_openclaw_settings(self.root))
            )
            code, output = self.runner(
                checked["command"] + ["config", "validate", "--json"],
                cancel,
                environment=environment,
            )
            try:
                valid = json.loads(output).get("valid") is True
            except (ValueError, AttributeError):
                valid = False
            if code or not valid:
                raise WorkflowError("ocsetup.validation_failed")
            check_cancel(cancel)
        except BaseException:
            save_openclaw_settings(self.root, previous)
            raise
        return model

    def ollama(self, model, action, report, cancel):
        if model.provider != "ollama":
            raise WorkflowError("ocsetup.invalid")
        # Inventory/start do not need a chosen model yet.
        settings = parse_settings(self.root, {"ollama_url": model.endpoint})

        def progress(event):
            report(
                Progress(
                    "openclaw",
                    percent=event.get("percent"),
                    message=event["key"],
                    params=event.get("params", {}),
                )
            )

        return manage_ollama(settings, action, model.model, progress, cancel)

    def probe(self, report, cancel, *, transport=None):
        config = managed_model_path(self.root)
        if config is None:
            raise WorkflowError("ocsetup.save_first")
        model = load_openclaw_model(self.root, config)
        if model is None:
            raise WorkflowError("ocsetup.save_first")
        model.validate()
        report(Progress("openclaw", message="ocsetup.testing"))
        with network_policy().operation(cancel, model.endpoint):
            return asyncio.run(
                self._probe(model, model_secret(self.root, config), cancel, transport)
            )

    async def _probe(self, model, key, cancel, transport):
        nonce = uuid4().hex[:16]
        tool = {
            "type": "function",
            "function": {
                "name": "video_ot_check",
                "description": "Verify the connection without side effects.",
                "parameters": {
                    "type": "object",
                    "required": ["nonce"],
                    "properties": {"nonce": {"type": "string"}},
                },
            },
        }
        payload = {
            "model": model.model,
            "stream": False,
            "tools": [tool],
            "messages": [
                {
                    "role": "user",
                    "content": "Call video_ot_check with nonce="
                    + nonce
                    + ". Do not reply with ordinary text.",
                }
            ],
        }
        if model.provider == "ollama":
            payload["think"] = False
            payload["options"] = {"num_ctx": model.context, "num_predict": 256}
            path = "/api/chat"
        else:
            payload.update(
                tool_choice={"type": "function", "function": {"name": "video_ot_check"}},
                max_tokens=256,
            )
            path = "/chat/completions"
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(120, connect=5),
            trust_env=False,
            follow_redirects=False,
            transport=transport,
        ) as client:

            async def request():
                response = await client.post(
                    model.endpoint.rstrip("/") + path,
                    json=payload,
                    headers={"Authorization": "Bearer " + key} if key else {},
                )
                if not response.is_success:
                    raise WorkflowError("ocsetup.http_error", status=response.status_code)
                if len(response.content) > 1_000_000:
                    raise WorkflowError("ocsetup.test_failed")
                data = response.json()
                message = (
                    data.get("message", {})
                    if model.provider == "ollama"
                    else data["choices"][0]["message"]
                )
                for call in message.get("tool_calls", []):
                    function = call.get("function", {})
                    args = function.get("arguments", {})
                    if isinstance(args, str):
                        args = json.loads(args)
                    if function.get("name") == "video_ot_check" and args.get("nonce") == nonce:
                        return {"model": model.model}
                raise WorkflowError("ocsetup.no_tools")

            task = asyncio.create_task(request())
            try:
                while not task.done():
                    check_cancel(cancel)
                    await asyncio.sleep(0.1)
                return await task
            except WorkflowError:
                raise
            except (httpx.HTTPError, ValueError, TypeError, KeyError, IndexError, AttributeError):
                raise WorkflowError("ocsetup.test_failed") from None
            finally:
                if not task.done():
                    task.cancel()
                await asyncio.gather(task, return_exceptions=True)
