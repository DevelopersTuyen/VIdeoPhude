"""User/machine-protected state and a hardware-derived hash; no raw hardware IDs are sent."""

import ctypes
import hashlib
import json
import os
import platform
import uuid
from pathlib import Path

from video_ai_studio.domain.workflow import WorkflowError


def device_id() -> str:
    if os.name == "nt":
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Microsoft\Cryptography",
            0,
            winreg.KEY_READ | winreg.KEY_WOW64_64KEY,
        ) as key:
            machine = str(winreg.QueryValueEx(key, "MachineGuid")[0])
        volume = ctypes.c_ulong()
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.GetVolumeInformationW.argtypes = [
            ctypes.c_wchar_p,
            ctypes.c_wchar_p,
            ctypes.c_ulong,
            ctypes.POINTER(ctypes.c_ulong),
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_wchar_p,
            ctypes.c_ulong,
        ]
        root = os.environ.get("SystemDrive", "C:") + "\\"
        if not kernel.GetVolumeInformationW(
            root, None, 0, ctypes.byref(volume), None, None, None, 0
        ):
            raise WorkflowError("license.device")
        raw = f"windows:{machine.lower()}:{volume.value}"
    else:
        # Source development only; Windows distribution uses MachineGuid + system volume.
        raw = f"{platform.system()}:{platform.node()}:{uuid.getnode()}"
    return hashlib.sha256(("Video.O.T-device-v1:" + raw).encode("utf8")).hexdigest()


def dpapi(data: bytes, entropy: bytes, decrypt: bool = False) -> bytes:
    if os.name != "nt":
        raise WorkflowError("license.storage")
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_ubyte))]

    def blob(value):
        buffer = (ctypes.c_ubyte * len(value)).from_buffer_copy(value)
        return Blob(len(value), buffer), buffer

    source, source_buffer = blob(data)
    extra, extra_buffer = blob(entropy)
    output = Blob()
    crypt = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    kernel.LocalFree.restype = ctypes.c_void_p
    if decrypt:
        call = crypt.CryptUnprotectData
        call.argtypes = [
            ctypes.POINTER(Blob),
            ctypes.c_void_p,
            ctypes.POINTER(Blob),
            ctypes.c_void_p,
            ctypes.c_void_p,
            wintypes.DWORD,
            ctypes.POINTER(Blob),
        ]
    else:
        call = crypt.CryptProtectData
        call.argtypes = [
            ctypes.POINTER(Blob),
            ctypes.c_wchar_p,
            ctypes.POINTER(Blob),
            ctypes.c_void_p,
            ctypes.c_void_p,
            wintypes.DWORD,
            ctypes.POINTER(Blob),
        ]
    call.restype = wintypes.BOOL
    if not call(
        ctypes.byref(source), None, ctypes.byref(extra), None, None, 1, ctypes.byref(output)
    ):
        raise WorkflowError("license.storage")
    try:
        return ctypes.string_at(output.data, output.size)
    finally:
        kernel.LocalFree(output.data)


class LicenseStore:
    def __init__(self, product: str, path: Path | None = None, cipher=dpapi):
        self.path = (
            path
            or Path(os.environ.get("LOCALAPPDATA", Path.home()))
            / "Video.O.T"
            / "licensing"
            / f"{product}.bin"
        )
        self.entropy = ("Video.O.T-license-v1:" + product).encode("ascii")
        self.cipher = cipher

    def read(self) -> dict:
        if not self.path.is_file():
            return {}
        try:
            data = self.path.read_bytes()
            if len(data) > 64000:
                raise ValueError("State too large")
            value = json.loads(self.cipher(data, self.entropy, True))
            if not isinstance(value, dict):
                raise ValueError("Invalid state")
            return value
        except (OSError, ValueError, TypeError, WorkflowError):
            raise WorkflowError("license.storage") from None

    def write(self, state: dict) -> None:
        from uuid import uuid4

        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_name("." + self.path.name + "." + uuid4().hex + ".tmp")
        try:
            temporary.write_bytes(
                self.cipher(
                    json.dumps(state, ensure_ascii=False).encode("utf8"), self.entropy, False
                )
            )
            temporary.replace(self.path)
        except OSError as exc:
            raise WorkflowError("license.storage") from exc
        finally:
            temporary.unlink(missing_ok=True)
