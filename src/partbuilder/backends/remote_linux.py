"""Remote Linux backend for self-hosted SAM 3D Objects inference."""

import base64
from pathlib import Path
from typing import Optional
import asyncio

import httpx

from partbuilder.backends.base import InferenceBackend, InferenceResult
from partbuilder.config import RemoteLinuxConfig


class RemoteLinuxBackend(InferenceBackend):
    """
    Remote Linux backend for self-hosted SAM 3D Objects inference.

    This backend connects to a self-hosted inference server running
    on a Linux machine with a capable GPU.
    """

    def __init__(self, config: RemoteLinuxConfig):
        self.config = config
        self._client: Optional[httpx.AsyncClient] = None

    async def initialize(self) -> None:
        """Initialize the HTTP client."""
        headers = {}
        if self.config.api_key:
            headers["X-API-Key"] = self.config.api_key

        self._client = httpx.AsyncClient(
            base_url=self.config.base_url,
            timeout=httpx.Timeout(self.config.timeout),
            headers=headers,
        )

    async def health_check(self) -> bool:
        """Check if the remote server is available."""
        if not self._client:
            return False
        try:
            response = await self._client.get("/health")
            data = response.json()
            return data.get("status") == "healthy" and data.get("model_loaded", False)
        except Exception:
            return False

    async def generate_3d(
        self,
        image_data: bytes,
        mask_data: Optional[bytes] = None,
        mask_index: int = 0,
        seed: Optional[int] = None,
        output_path: Optional[Path] = None,
    ) -> InferenceResult:
        """Send image to remote server and receive 3D model."""
        if not self._client:
            return InferenceResult(error="Backend not initialized")

        # Prepare request payload
        payload = {
            "image": base64.b64encode(image_data).decode("utf-8"),
            "mask_index": mask_index,
        }
        if mask_data:
            payload["mask"] = base64.b64encode(mask_data).decode("utf-8")
        if seed is not None:
            payload["seed"] = seed

        try:
            response = await self._client.post("/generate", json=payload)
            response.raise_for_status()
            result = response.json()

            if not result.get("success"):
                return InferenceResult(error=result.get("error", "Unknown error"))

            ply_b64 = result.get("ply_data")
            if not ply_b64:
                return InferenceResult(error="No PLY data in response")

            ply_data = base64.b64decode(ply_b64)

            # Save to file if path provided
            ply_path = None
            if output_path:
                output_path.parent.mkdir(parents=True, exist_ok=True)
                ply_path = output_path.with_suffix(".ply")
                ply_path.write_bytes(ply_data)

            return InferenceResult(
                ply_data=ply_data,
                ply_path=ply_path,
                metadata={
                    "backend": "remote_linux",
                    "host": self.config.host,
                    "inference_time": result.get("inference_time"),
                },
            )

        except httpx.HTTPStatusError as e:
            return InferenceResult(error=f"HTTP error: {e.response.status_code}")
        except httpx.ConnectError:
            return InferenceResult(error=f"Cannot connect to {self.config.base_url}")
        except Exception as e:
            return InferenceResult(error=f"Request failed: {str(e)}")

    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None
