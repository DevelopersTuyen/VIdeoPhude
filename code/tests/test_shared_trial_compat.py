"""New server leases remain compatible with the existing version-1 product client."""

import hashlib
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from video_ai_studio.domain.workflow import WorkflowError
from video_ai_studio.licensing.manager import LicenseManager
from video_ai_studio.licensing.protocol import LicensePolicy, verify_token
from video_ai_studio.licensing.storage import LicenseStore


def test_shared_trial_jwt_is_device_bound_and_expires_offline_with_existing_client(tmp_path):
    if not shutil.which("node"):
        pytest.skip("Node is required for the real Apps Script cross-language fixture")
    root = Path(__file__).resolve().parents[2]
    result = subprocess.run(
        ["node", str(root / "license-server/tests/shared-trial-fixture.cjs")],
        check=True,
        capture_output=True,
        timeout=30,
    )
    fixture = json.loads(result.stdout)
    policy = LicensePolicy.parse(
        {
            "enabled": True,
            "endpoint": "https://script.google.com/macros/s/test/exec",
            "public_keys": {"test-v1": fixture["public_key"]},
        }
    )
    clock = [fixture["now"]]
    managers = []
    for index, grant in enumerate(fixture["grants"]):
        request, token = grant["request"], grant["response"]["token"]
        license_id = hashlib.sha256(request["license_key"].encode()).hexdigest()
        claims = verify_token(
            token, policy, request["device_id"], license_id, request["nonce"], "activate"
        )
        assert claims["status"] == "active" and claims["exp"] == claims["license_exp"]
        wrong_device = "f" * 64
        with pytest.raises(WorkflowError, match="license.bad_response"):
            verify_token(token, policy, wrong_device, license_id)
        store = LicenseStore(
            "video-o-t", tmp_path / f"device-{index}.bin", cipher=lambda data, *_: data
        )
        store.write(
            {
                "license_key": request["license_key"],
                "device_secret": request["device_secret"],
                "token": token,
                "last_seen": fixture["now"],
            }
        )
        manager = LicenseManager(
            policy, store=store, device=request["device_id"], clock=lambda: clock[0]
        )
        assert manager.saved_key == request["license_key"] and manager.status().allowed
        managers.append(manager)
    clock[0] = fixture["grants"][0]["claims"]["license_exp"]
    for manager in managers:
        assert manager.status().kind == "expired" and not manager.status().allowed
