"""Generate owner-only RSA material and a public customer-build configuration."""

import argparse
import json
import os
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--key-id", default="v1")
    parser.add_argument("--endpoint", default="")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    private = args.output / "signing-private.pem"
    if private.exists():
        raise SystemExit(
            "Signing key already exists. Keep it; do not overwrite keys used by customers."
        )
    key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    private.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    os.chmod(private, 0o600)
    public = (
        key.public_key()
        .public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
        .decode("ascii")
    )
    (args.output / "signing-public.pem").write_text(public, encoding="ascii")
    (args.output / "public-client.json").write_text(
        json.dumps(
            {
                "product_id": "video-o-t",
                "endpoint": args.endpoint,
                "public_keys": {args.key_id: public},
                "max_offline_hours": 168,
                "poll_seconds": 900,
            },
            indent=2,
        ),
        encoding="utf8",
    )
    (args.output / "apps-script-properties.json").write_text(
        json.dumps(
            {
                "SIGNING_KEY_ID": args.key_id,
                "SIGNING_PRIVATE_KEY": private.read_text(encoding="ascii"),
                "OFFLINE_HOURS": "72",
            },
            indent=2,
        ),
        encoding="utf8",
    )
    print(
        "Created signing material in the requested private directory. Never ship signing-private.pem or apps-script-properties.json."
    )


if __name__ == "__main__":
    main()
