"""Configuration management for PartBuilder."""

from enum import Enum
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings


class BackendType(str, Enum):
    """Available inference backends."""

    CLOUD_GPU = "cloud_gpu"  # RunPod serverless
    REMOTE_LINUX = "remote_linux"  # Self-hosted Linux box


class CloudGPUConfig(BaseModel):
    """Configuration for cloud GPU backend (RunPod)."""

    api_key: str = Field(default="", description="RunPod API key")
    endpoint_id: str = Field(default="", description="RunPod serverless endpoint ID")
    timeout: int = Field(default=300, description="Request timeout in seconds")


class RemoteLinuxConfig(BaseModel):
    """Configuration for remote Linux backend."""

    host: str = Field(default="localhost", description="Remote host address")
    port: int = Field(default=8000, description="Remote server port")
    api_key: str = Field(default="", description="API key for authentication")
    use_ssl: bool = Field(default=False, description="Use HTTPS")
    timeout: int = Field(default=300, description="Request timeout in seconds")

    @property
    def base_url(self) -> str:
        protocol = "https" if self.use_ssl else "http"
        return f"{protocol}://{self.host}:{self.port}"


class OutputConfig(BaseModel):
    """Configuration for output handling."""

    output_dir: Path = Field(default=Path("./output"), description="Output directory")
    convert_to_gltf: bool = Field(default=True, description="Convert PLY to GLTF for Three.js")
    keep_original_ply: bool = Field(default=True, description="Keep original PLY file")


class Settings(BaseSettings):
    """Main settings for PartBuilder."""

    backend: BackendType = Field(
        default=BackendType.CLOUD_GPU,
        description="Which backend to use for inference"
    )
    cloud_gpu: CloudGPUConfig = Field(default_factory=CloudGPUConfig)
    remote_linux: RemoteLinuxConfig = Field(default_factory=RemoteLinuxConfig)
    output: OutputConfig = Field(default_factory=OutputConfig)

    model_config = {
        "env_prefix": "PARTBUILDER_",
        "env_nested_delimiter": "__",
        "env_file": ".env",
        "env_file_encoding": "utf-8",
    }


def load_settings() -> Settings:
    """Load settings from environment variables and .env file."""
    return Settings()
