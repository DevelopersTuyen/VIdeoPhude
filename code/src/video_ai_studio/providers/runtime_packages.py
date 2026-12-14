"""Pinned Windows x64 redistributables from NVIDIA's public SHA-256 manifests."""

from dataclasses import dataclass


@dataclass(frozen=True)
class RuntimePackage:
    id: str
    name: str
    version: str
    url: str
    sha256: str
    size: int
    required: tuple[str, ...]


CUDA_BASE = "https://developer.download.nvidia.com/compute/cuda/redist/"
CUDNN_BASE = "https://developer.download.nvidia.com/compute/cudnn/redist/"
# Sources: CUDA redistrib_12.8.1.json; cuDNN redistrib_9.7.1.json.
PACKAGES = (
    RuntimePackage(
        "cudart",
        "CUDA Runtime 12",
        "12.8.90",
        CUDA_BASE + "cuda_cudart/windows-x86_64/cuda_cudart-windows-x86_64-12.8.90-archive.zip",
        "4a39058fd8519444a81cfc7ae055d136f48d1a31ffa41ae255b35b2edd61e13b",
        3037735,
        ("cudart64_12.dll",),
    ),
    RuntimePackage(
        "nvjitlink",
        "NVIDIA JIT Link 12",
        "12.8.93",
        CUDA_BASE + "libnvjitlink/windows-x86_64/libnvjitlink-windows-x86_64-12.8.93-archive.zip",
        "5680b0a42ddf20f11705ca9c365d002f032ab876d3fe44382eeba633b558ccc0",
        257345522,
        ("nvJitLink_120_0.dll",),
    ),
    RuntimePackage(
        "nvrtc",
        "NVIDIA CUDA Compiler Runtime 12",
        "12.8.93",
        CUDA_BASE + "cuda_nvrtc/windows-x86_64/cuda_nvrtc-windows-x86_64-12.8.93-archive.zip",
        "a63302a077f0248a743a1a7caa7dbd80d0fac56c6cfa9c41fa05fac9b7e5eda5",
        305588898,
        ("nvrtc64_120_0.dll", "nvrtc-builtins64_128.dll"),
    ),
    RuntimePackage(
        "cublas",
        "NVIDIA cuBLAS 12",
        "12.8.4.1",
        CUDA_BASE + "libcublas/windows-x86_64/libcublas-windows-x86_64-12.8.4.1-archive.zip",
        "57a470112cec7e112c95253dde8b3c7184d795dbd92b0bde77a4cb7f8c94c8aa",
        563660944,
        ("cublasLt64_12.dll", "cublas64_12.dll"),
    ),
    RuntimePackage(
        "cudnn",
        "NVIDIA cuDNN 9 / CUDA 12",
        "9.7.1.26",
        CUDNN_BASE + "cudnn/windows-x86_64/cudnn-windows-x86_64-9.7.1.26_cuda12-archive.zip",
        "fecb6b911b6fc74cce40180bc6cb932a66bd03f1ae678987b92ce0dc896ef52b",
        706241604,
        (
            "cudnn64_9.dll",
            "cudnn_ops64_9.dll",
            "cudnn_cnn64_9.dll",
            "cudnn_adv64_9.dll",
            "cudnn_graph64_9.dll",
            "cudnn_engines_precompiled64_9.dll",
            "cudnn_engines_runtime_compiled64_9.dll",
            "cudnn_heuristic64_9.dll",
        ),
    ),
)
