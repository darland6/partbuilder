"""Cloud GPU backend using RunPod serverless."""

import base64
from pathlib import Path
from typing import Optional
import asyncio

import httpx

from partbuilder.backends.base import InferenceBackend, InferenceResult
from partbuilder.config import CloudGPUConfig


class CloudGPUBackend(InferenceBackend):
    """
    RunPod serverless backend for SAM 3D Objects inference.

    This backend sends images to a RunPod serverless endpoint running
    the SAM 3D Objects model, receiving back PLY gaussian splat data.
    """

    RUNPOD_API_BASE = "https://api.runpod.ai/v2"

    def __init__(self, config: CloudGPUConfig):
        self.config = config
        self._client: Optional[httpx.AsyncClient] = None

    async def initialize(self) -> None:
        """Initialize the HTTP client."""
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(self.config.timeout),
            headers={"Authorization": f"Bearer {self.config.api_key}"},
        )

    async def health_check(self) -> bool:
        """Check if the RunPod endpoint is available."""
        if not self._client:
            return False
        try:
            url = f"{self.RUNPOD_API_BASE}/{self.config.endpoint_id}/health"
            response = await self._client.get(url)
            return response.status_code == 200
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
        """Send image to RunPod and receive 3D model."""
        if not self._client:
            return InferenceResult(error="Backend not initialized")

        # Prepare request payload
        payload = {
            "input": {
                "image": base64.b64encode(image_data).decode("utf-8"),
                "mask_index": mask_index,
            }
        }
        if mask_data:
            payload["input"]["mask"] = base64.b64encode(mask_data).decode("utf-8")
        if seed is not None:
            payload["input"]["seed"] = seed

        try:
            # Submit job
            url = f"{self.RUNPOD_API_BASE}/{self.config.endpoint_id}/runsync"
            response = await self._client.post(url, json=payload)
            response.raise_for_status()
            result = response.json()

            if result.get("status") == "FAILED":
                return InferenceResult(error=result.get("error", "Unknown error"))

            # Handle async jobs
            if result.get("status") == "IN_QUEUE" or result.get("status") == "IN_PROGRESS":
                job_id = result["id"]
                result = await self._poll_job(job_id)

            # Extract output
            output = result.get("output", {})
            if "error" in output:
                return InferenceResult(error=output["error"])

            ply_b64 = output.get("ply_data")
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
                    "backend": "cloud_gpu",
                    "job_id": result.get("id"),
                    "execution_time": result.get("executionTime"),
                },
            )

        except httpx.HTTPStatusError as e:
            return InferenceResult(error=f"HTTP error: {e.response.status_code}")
        except Exception as e:
            return InferenceResult(error=f"Request failed: {str(e)}")

    async def _poll_job(self, job_id: str, max_attempts: int = 120) -> dict:
        """Poll for job completion."""
        url = f"{self.RUNPOD_API_BASE}/{self.config.endpoint_id}/status/{job_id}"

        for _ in range(max_attempts):
            response = await self._client.get(url)
            response.raise_for_status()
            result = response.json()

            status = result.get("status")
            if status == "COMPLETED":
                return result
            if status == "FAILED":
                return result

            await asyncio.sleep(2)

        return {"status": "FAILED", "error": "Job timed out"}

    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None
