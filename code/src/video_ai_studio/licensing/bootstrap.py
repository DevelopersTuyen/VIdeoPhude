"""Normal application startup always requires an enabled, trusted licensing policy."""

import json
import sys
from pathlib import Path

from video_ai_studio.domain.workflow import WorkflowError
from video_ai_studio.licensing.manager import LicenseManager
from video_ai_studio.licensing.protocol import LicensePolicy

PUBLIC_FIELDS = {
    "enabled",
    "product_id",
    "endpoint",
    "public_keys",
    "max_offline_hours",
    "poll_seconds",
}


def public_policy(data: dict) -> LicensePolicy:
    if not isinstance(data, dict) or set(data) - PUBLIC_FIELDS:
        raise WorkflowError(
            "license.configuration", detail="Only public license settings are allowed."
        )
    return LicensePolicy.parse(data | {"enabled": True})


def startup_policy(root: Path, compiled: dict, frozen: bool) -> LicensePolicy:
    if compiled.get("enabled") is True:
        return public_policy(compiled)
    if frozen:
        raise WorkflowError(
            "license.configuration", detail="This build has no enabled license policy."
        )
    try:
        data = json.loads(
            (root / ".private/licensing/public-client.json").read_text(encoding="utf-8-sig")
        )
    except (OSError, ValueError):
        raise WorkflowError(
            "license.configuration", detail="Missing .private/licensing/public-client.json."
        ) from None
    return public_policy(data)


def application_manager(root: Path) -> LicenseManager:
    from video_ai_studio.licensing import manager
    from video_ai_studio.licensing._build_policy import POLICY

    policy = startup_policy(root, POLICY, bool(getattr(sys, "frozen", False)))
    try:
        instance = LicenseManager(policy)
    except OSError:
        raise WorkflowError("license.device") from None
    manager._default_manager = instance
    return instance
