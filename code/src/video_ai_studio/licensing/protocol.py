"""Strict RS256 verification; signing secrets never belong in the desktop application."""

import base64
import json
import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from video_ai_studio.domain.workflow import WorkflowError

ISSUER = "video-o-t-license-v1"
STATUSES = {
    "active",
    "blocked",
    "revoked",
    "expired",
    "inactive",
    "not_started",
    "incomplete",
    "invalid_key",
    "wrong_product",
    "device_mismatch",
    "activation_required",
    "deactivated",
    "transfer_pending",
    "rate_limited",
}


@dataclass(frozen=True)
class LicensePolicy:
    enabled: bool = False
    product_id: str = "video-o-t"
    endpoint: str = ""
    public_keys: dict[str, str] = field(default_factory=dict)
    max_offline_hours: int = 168
    poll_seconds: int = 900

    @classmethod
    def parse(cls, data: dict):
        try:
            if not isinstance(data, dict) or type(data.get("enabled", False)) is not bool:
                raise ValueError("enabled must be a boolean")
            policy = cls(**data)
            if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,63}", policy.product_id):
                raise ValueError("Invalid product id")
            if (
                type(policy.max_offline_hours) is not int
                or not 1 <= policy.max_offline_hours <= 168
            ):
                raise ValueError("Invalid offline limit")
            if type(policy.poll_seconds) is not int or not 300 <= policy.poll_seconds <= 86400:
                raise ValueError("Invalid polling interval")
            if policy.enabled:
                endpoint = urlsplit(policy.endpoint)
                if (
                    endpoint.scheme != "https"
                    or endpoint.hostname != "script.google.com"
                    or endpoint.port not in {None, 443}
                    or endpoint.username
                    or endpoint.password
                    or endpoint.query
                    or endpoint.fragment
                    or not re.fullmatch(r"/macros/s/[A-Za-z0-9_-]+/exec", endpoint.path)
                ):
                    raise ValueError("Use a deployed Google Apps Script /exec HTTPS URL")
                if not isinstance(policy.public_keys, dict) or not policy.public_keys:
                    raise ValueError("At least one public RSA key is required")
                for kid, pem in policy.public_keys.items():
                    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", kid):
                        raise ValueError("Invalid signing key id")
                    key = serialization.load_pem_public_key(pem.encode("ascii"))
                    if not isinstance(key, rsa.RSAPublicKey) or key.key_size < 2048:
                        raise ValueError("RSA public key must be at least 2048 bits")
            return policy
        except (ValueError, TypeError, KeyError, AttributeError) as exc:
            raise WorkflowError("license.configuration", detail=str(exc)) from exc


def verify_token(
    token: str,
    policy: LicensePolicy,
    device: str,
    license_id: str,
    nonce: str | None = None,
    action: str | None = None,
) -> dict:
    try:
        if not isinstance(token, str) or len(token) > 12000:
            raise ValueError("Invalid token")
        head, body, signature = token.split(".")

        def decode(value):
            if not re.fullmatch(r"[A-Za-z0-9_-]+", value):
                raise ValueError("Invalid token encoding")
            return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))

        header = json.loads(decode(head))
        if header.get("alg") != "RS256" or header.get("typ") != "JWT":
            raise ValueError("Unexpected token algorithm")
        pem = policy.public_keys[header["kid"]]
        key = serialization.load_pem_public_key(pem.encode("ascii"))
        if not isinstance(key, rsa.RSAPublicKey):
            raise ValueError("Not an RSA key")
        key.verify(
            decode(signature),
            (head + "." + body).encode("ascii"),
            padding.PKCS1v15(),
            hashes.SHA256(),
        )
        claims = json.loads(decode(body))
        if (
            claims.get("version") != 1
            or claims.get("iss") != ISSUER
            or claims.get("aud") != policy.product_id
            or claims.get("sub") != device
            or claims.get("license_id") != license_id
            or claims.get("status") not in STATUSES
        ):
            raise ValueError("Token subject or product mismatch")
        if nonce is not None and claims.get("nonce") != nonce:
            raise ValueError("Response nonce mismatch")
        if action is not None and claims.get("action") != action:
            raise ValueError("Response action mismatch")
        for name in ("iat", "exp"):
            if type(claims.get(name)) is not int or claims[name] < 0:
                raise ValueError("Invalid token time")
        if not 0 < claims["exp"] - claims["iat"] <= policy.max_offline_hours * 3600 + 1:
            raise ValueError("Offline lease exceeds policy")
        if claims["status"] == "active":
            for name in ("valid_from", "refresh_after"):
                if type(claims.get(name)) is not int:
                    raise ValueError("Missing lease time")
            end = claims.get("license_exp")
            if end is not None and (type(end) is not int or claims["exp"] > end):
                raise ValueError("Lease exceeds license ending date")
            if not claims["valid_from"] <= claims["iat"] < claims["exp"]:
                raise ValueError("License has not started")
        return claims
    except (InvalidSignature, ValueError, TypeError, KeyError, AttributeError, UnicodeError) as exc:
        raise WorkflowError("license.bad_response") from exc
