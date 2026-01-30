"""Backend implementations for SAM 3D Objects inference."""

from partbuilder.backends.base import InferenceBackend, InferenceResult
from partbuilder.backends.cloud_gpu import CloudGPUBackend
from partbuilder.backends.remote_linux import RemoteLinuxBackend

__all__ = [
    "InferenceBackend",
    "InferenceResult",
    "CloudGPUBackend",
    "RemoteLinuxBackend",
]
