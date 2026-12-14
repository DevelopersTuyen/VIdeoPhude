"""Read local Windows CPU/RAM and NVIDIA device memory, without models or network."""

import os
import uuid
from threading import Lock

from video_ai_studio.domain.workflow import check_cancel

_nvapi_lock = Lock()


def nvidia_driver_version(cancel):
    """Read the display driver version, not cuDriverGetVersion's CUDA API level.

    Public NVAPI IDs: NVIDIA/nvapi/nvapi_interface.h. Only load the installed
    System32 library; no SDK download, subprocess, model or driver changes.
    """
    check_cancel(cancel)
    if os.name != "nt":
        return None
    import ctypes

    with _nvapi_lock:
        try:
            driver = ctypes.WinDLL("nvapi64.dll", winmode=0x800)  # LOAD_LIBRARY_SEARCH_SYSTEM32
            query = driver.nvapi_QueryInterface
            query.argtypes, query.restype = [ctypes.c_uint32], ctypes.c_void_p
            pointers = [query(key) for key in (0x0150E828, 0x2926AAAD, 0xD22BDD7E)]
            if not all(pointers):
                return None
            initialize = ctypes.CFUNCTYPE(ctypes.c_int)(pointers[0])
            read = ctypes.CFUNCTYPE(
                ctypes.c_int, ctypes.POINTER(ctypes.c_uint32), ctypes.POINTER(ctypes.c_char)
            )(pointers[1])
            unload = ctypes.CFUNCTYPE(ctypes.c_int)(pointers[2])
            if initialize() != 0:
                return None
            try:
                check_cancel(cancel)
                version, branch = ctypes.c_uint32(), ctypes.create_string_buffer(64)
                if read(ctypes.byref(version), branch) != 0 or not 0 < version.value < 1000000:
                    return None
                check_cancel(cancel)
                return f"{version.value // 100}.{version.value % 100:02d}"
            finally:
                unload()
        except (OSError, AttributeError, ValueError, TypeError):
            return None


def gpu_vendor(name, hardware_ids=""):
    value = (name + " " + hardware_ids).lower()
    for identifier, vendor in (("ven_10de", "nvidia"), ("ven_1002", "amd"), ("ven_8086", "intel")):
        if identifier in value:
            return vendor
    if "nvidia" in value:
        return "nvidia"
    if any(word in value for word in ("amd", "radeon", "advanced micro devices", "ati ")):
        return "amd"
    if "intel" in value:
        return "intel"
    return "unknown"


def gpu_devices(cancel):
    """PnP display devices, including cards still using Microsoft's basic driver."""
    if os.name != "nt":
        return []
    import ctypes
    from ctypes import wintypes

    class Guid(ctypes.Structure):
        _fields_ = [
            ("first", wintypes.DWORD),
            ("second", wintypes.WORD),
            ("third", wintypes.WORD),
            ("last", ctypes.c_ubyte * 8),
        ]

    class Device(ctypes.Structure):
        _fields_ = [
            ("size", wintypes.DWORD),
            ("guid", Guid),
            ("instance", wintypes.DWORD),
            ("reserved", ctypes.c_size_t),
        ]

    setup = ctypes.WinDLL("setupapi", use_last_error=True)
    setup.SetupDiGetClassDevsW.argtypes = [
        ctypes.POINTER(Guid),
        wintypes.LPCWSTR,
        wintypes.HWND,
        wintypes.DWORD,
    ]
    setup.SetupDiGetClassDevsW.restype = wintypes.HANDLE
    setup.SetupDiEnumDeviceInfo.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(Device)]
    setup.SetupDiEnumDeviceInfo.restype = wintypes.BOOL
    setup.SetupDiGetDeviceRegistryPropertyW.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(Device),
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
    ]
    setup.SetupDiGetDeviceRegistryPropertyW.restype = wintypes.BOOL
    setup.SetupDiDestroyDeviceInfoList.argtypes = [wintypes.HANDLE]
    setup.SetupDiDestroyDeviceInfoList.restype = wintypes.BOOL
    manager = ctypes.WinDLL("cfgmgr32", use_last_error=True)
    manager.CM_Get_DevNode_Status.argtypes = [
        ctypes.POINTER(wintypes.DWORD),
        ctypes.POINTER(wintypes.DWORD),
        wintypes.DWORD,
        wintypes.DWORD,
    ]
    manager.CM_Get_DevNode_Status.restype = wintypes.DWORD
    guid = Guid.from_buffer_copy(uuid.UUID("4d36e968-e325-11ce-bfc1-08002be10318").bytes_le)
    handle = setup.SetupDiGetClassDevsW(ctypes.byref(guid), None, None, 2)  # DIGCF_PRESENT
    if handle in (None, ctypes.c_void_p(-1).value):
        return []

    def property_value(device, property_id):
        required = wintypes.DWORD()
        setup.SetupDiGetDeviceRegistryPropertyW(
            handle, ctypes.byref(device), property_id, None, None, 0, ctypes.byref(required)
        )
        if not 0 < required.value <= 65536:
            return ""
        buffer = ctypes.create_string_buffer(required.value)
        if not setup.SetupDiGetDeviceRegistryPropertyW(
            handle, ctypes.byref(device), property_id, None, buffer, len(buffer), None
        ):
            return ""
        return buffer.raw.decode("utf-16-le", errors="replace").rstrip("\x00")

    result = []
    try:
        for index in range(64):
            check_cancel(cancel)
            device = Device()
            device.size = ctypes.sizeof(device)
            if not setup.SetupDiEnumDeviceInfo(handle, index, ctypes.byref(device)):
                break
            name = property_value(device, 12) or property_value(
                device, 0
            )  # friendly name / description
            vendor = gpu_vendor(
                name, property_value(device, 1)
            )  # PCI hardware IDs, not returned/stored.
            flags, problem = wintypes.DWORD(), wintypes.DWORD()
            known = (
                manager.CM_Get_DevNode_Status(
                    ctypes.byref(flags), ctypes.byref(problem), device.instance, 0
                )
                == 0
            )
            status = (
                "missing_driver"
                if known and problem.value == 28
                else "disabled"
                if known and problem.value == 22
                else "problem"
                if known and problem.value
                else "detected"
            )
            result.append({"name": name, "vendor": vendor, "status": status})
    finally:
        setup.SetupDiDestroyDeviceInfoList(handle)
    return result


def system_memory():
    if os.name != "nt":
        return {}
    import ctypes
    from ctypes import wintypes

    class MemoryStatus(ctypes.Structure):
        _fields_ = [("length", wintypes.DWORD), ("load", wintypes.DWORD)] + [
            (name, ctypes.c_ulonglong)
            for name in (
                "total",
                "available",
                "page_total",
                "page_available",
                "virtual_total",
                "virtual_available",
                "extended_available",
            )
        ]

    status = MemoryStatus()
    status.length = ctypes.sizeof(status)
    api = ctypes.WinDLL("kernel32", use_last_error=True).GlobalMemoryStatusEx
    api.argtypes = [ctypes.POINTER(MemoryStatus)]
    api.restype = wintypes.BOOL
    if not api(ctypes.byref(status)):
        return {}
    return {"ram_total": status.total, "ram_available": status.available}


def cpu_name():
    if os.name == "nt":
        import winreg

        try:
            with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
            ) as key:
                value, _ = winreg.QueryValueEx(key, "ProcessorNameString")
                return value.strip() if isinstance(value, str) else ""
        except OSError:
            pass
    return os.environ.get("PROCESSOR_IDENTIFIER", "")


def nvidia_devices(cancel):
    if os.name != "nt":
        return []
    import ctypes

    # Driver API queries do not create a CUDA context or load cuBLAS/cuDNN/models.
    try:
        driver = ctypes.WinDLL("nvcuda.dll")
        driver.cuInit.argtypes = [ctypes.c_uint]
        driver.cuInit.restype = ctypes.c_int
        if driver.cuInit(0):
            return []
        driver.cuDeviceGetCount.argtypes = [ctypes.POINTER(ctypes.c_int)]
        driver.cuDeviceGetCount.restype = ctypes.c_int
        driver.cuDeviceGet.argtypes = [ctypes.POINTER(ctypes.c_int), ctypes.c_int]
        driver.cuDeviceGet.restype = ctypes.c_int
        driver.cuDeviceGetName.argtypes = [
            ctypes.POINTER(ctypes.c_char),
            ctypes.c_int,
            ctypes.c_int,
        ]
        driver.cuDeviceGetName.restype = ctypes.c_int
        driver.cuDeviceTotalMem_v2.argtypes = [ctypes.POINTER(ctypes.c_size_t), ctypes.c_int]
        driver.cuDeviceTotalMem_v2.restype = ctypes.c_int
        count = ctypes.c_int()
        if driver.cuDeviceGetCount(ctypes.byref(count)):
            return []
        devices = []
        for index in range(min(count.value, 32)):
            check_cancel(cancel)
            device, memory = ctypes.c_int(), ctypes.c_size_t()
            name = ctypes.create_string_buffer(256)
            if driver.cuDeviceGet(ctypes.byref(device), index):
                continue
            if driver.cuDeviceGetName(name, len(name), device):
                continue
            memory_ok = driver.cuDeviceTotalMem_v2(ctypes.byref(memory), device) == 0
            devices.append(
                {
                    "name": name.value.decode("utf8", errors="replace"),
                    "memory_total": memory.value if memory_ok else None,
                }
            )
            if hasattr(driver, "cuDeviceGetAttribute"):
                attribute = driver.cuDeviceGetAttribute
                attribute.argtypes = [ctypes.POINTER(ctypes.c_int), ctypes.c_int, ctypes.c_int]
                attribute.restype = ctypes.c_int
                major, minor = ctypes.c_int(), ctypes.c_int()
                if (
                    attribute(ctypes.byref(major), 75, device) == 0
                    and attribute(ctypes.byref(minor), 76, device) == 0
                ):
                    devices[-1].update(compute_major=major.value, compute_minor=minor.value)
        return devices
    except (OSError, AttributeError):
        return []


def computer_info(cancel):
    check_cancel(cancel)
    result = {
        "cpu_name": cpu_name(),
        "cpu_threads": os.cpu_count(),
        "ram_total": None,
        "ram_available": None,
        "nvidia_devices": [],
        "gpu_devices": [],
        "nvidia_driver": None,
    }
    try:
        result.update(system_memory())
    except OSError:
        pass
    check_cancel(cancel)
    result["nvidia_devices"] = nvidia_devices(cancel)
    try:
        result["gpu_devices"] = gpu_devices(cancel)
    except OSError:
        pass
    check_cancel(cancel)
    if result["nvidia_devices"] or any(
        item["vendor"] == "nvidia" for item in result["gpu_devices"]
    ):
        result["nvidia_driver"] = nvidia_driver_version(cancel)
    check_cancel(cancel)
    return result
