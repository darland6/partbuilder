"""Base interface for inference backends."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional
import base64


@dataclass
class InferenceResult:
    """Result from a SAM 3D Objects inference."""

    ply_path: Optional[Path] = None
    gltf_path: Optional[Path] = None
    ply_data: Optional[bytes] = None
    gltf_data: Optional[bytes] = None
    error: Optional[str] = None
    metadata: dict = field(default_factory=dict)

    @property
    def success(self) -> bool:
        return self.error is None and (self.ply_path is not None or self.ply_data is not None)

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        result = {
            "success": self.success,
            "metadata": self.metadata,
        }
        if self.ply_path:
            result["ply_path"] = str(self.ply_path)
        if self.gltf_path:
            result["gltf_path"] = str(self.gltf_path)
        if self.ply_data:
            result["ply_data_base64"] = base64.b64encode(self.ply_data).decode()
        if self.gltf_data:
            result["gltf_data_base64"] = base64.b64encode(self.gltf_data).decode()
        if self.error:
            result["error"] = self.error
        return result


class InferenceBackend(ABC):
    """Abstract base class for inference backends."""

    @abstractmethod
    async def initialize(self) -> None:
        """Initialize the backend connection."""
        pass

    @abstractmethod
    async def health_check(self) -> bool:
        """Check if the backend is available and healthy."""
        pass

    @abstractmethod
    async def generate_3d(
        self,
        image_data: bytes,
        mask_data: Optional[bytes] = None,
        mask_index: int = 0,
        seed: Optional[int] = None,
        output_path: Optional[Path] = None,
    ) -> InferenceResult:
        """
        Generate a 3D model from an image.

        Args:
            image_data: Raw image bytes (PNG/JPEG)
            mask_data: Optional mask image bytes (if not provided, auto-segment)
            mask_index: Which mask to use if auto-segmenting
            seed: Random seed for reproducibility
            output_path: Where to save the output files

        Returns:
            InferenceResult with paths to generated files or raw data
        """
        pass

    @abstractmethod
    async def close(self) -> None:
        """Clean up backend resources."""
        pass
