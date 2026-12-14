"""Isolated CPU preset synthesis worker; no HTTP server, Qt, torch or online fallback."""

import contextlib
import json
import os
import socket
import sys
from pathlib import Path


def deny_network(*args, **kwargs):
    raise OSError("VieNeu offline worker does not allow network access")


def emit(data):
    sys.stdout.write(json.dumps(data, ensure_ascii=True) + "\n")
    sys.stdout.flush()


def main():
    root = Path(sys.argv[1]).resolve()
    os.environ.update(
        {
            "HF_HUB_OFFLINE": "1",
            "HF_HUB_DISABLE_TELEMETRY": "1",
            "HF_HUB_CACHE": str(root / "hf-cache"),
            "DO_NOT_TRACK": "1",
        }
    )
    socket.socket.connect = deny_network
    socket.socket.connect_ex = deny_network
    socket.create_connection = deny_network
    try:
        with contextlib.redirect_stdout(sys.stderr):
            from vieneu import Vieneu

            engine = Vieneu(
                backbone_repo=str(root / "model"),
                onnx_dir=str(root / "model/onnx"),
                device="cpu",
                backend="onnx",
                precision="fp32",
            )
            voices = [identifier for _, identifier in engine.list_preset_voices()]
        emit({"type": "ready", "voices": voices})
        if "--probe" in sys.argv:
            return
        for line in sys.stdin:
            request = json.loads(line)
            if request.get("action") == "close":
                return
            if request.get("action") != "speak" or request.get("voice") not in voices:
                raise ValueError("Unknown preset or request")
            if not isinstance(request.get("text"), str) or not 0 < len(request["text"]) <= 20000:
                raise ValueError("Invalid text length")
            output = Path(request["output"])
            if not output.is_absolute() or output.suffix.lower() != ".wav":
                raise ValueError("Invalid output file")
            with contextlib.redirect_stdout(sys.stderr):
                audio = engine.infer(request["text"], voice=request["voice"], apply_watermark=False)
                engine.save(audio, str(output))
            emit({"type": "done", "output": str(output)})
    except Exception as error:
        emit({"type": "error", "detail": str(error)[:1200]})
        raise SystemExit(1) from error


if __name__ == "__main__":
    main()
