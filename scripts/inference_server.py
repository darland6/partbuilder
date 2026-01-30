#!/usr/bin/env python3
"""
Inference server for SAM 3D Objects - runs on Linux with GPU.

This script runs a FastAPI server that accepts images and returns 3D models.
Deploy this on your Linux machine with a capable NVIDIA GPU (32GB+ VRAM).

Usage:
    python inference_server.py --port 8000 --host 0.0.0.0

Requirements:
    - Linux 64-bit
    - NVIDIA GPU with 32GB+ VRAM
    - SAM 3D Objects environment set up (see sam-3d-objects/doc/setup.md)
"""

import argparse
import base64
import io
import os
import sys
import tempfile
import time
from pathlib import Path
from typing import Optional

# Add sam-3d-objects to path
SAM3D_PATH = Path(__file__).parent.parent / "sam-3d-objects"
sys.path.insert(0, str(SAM3D_PATH))
sys.path.insert(0, str(SAM3D_PATH / "notebook"))

import numpy as np
from PIL import Image

# FastAPI imports
try:
    from fastapi import FastAPI, HTTPException, Depends, Security
    from fastapi.security import APIKeyHeader
    from pydantic import BaseModel
    import uvicorn
except ImportError:
    print("Please install: pip install fastapi uvicorn")
    sys.exit(1)


# Pydantic models
class GenerateRequest(BaseModel):
    image: str  # base64 encoded
    mask: Optional[str] = None  # base64 encoded
    mask_index: int = 0
    seed: Optional[int] = None


class GenerateResponse(BaseModel):
    success: bool
    ply_data: Optional[str] = None  # base64 encoded
    error: Optional[str] = None
    inference_time: Optional[float] = None


class HealthResponse(BaseModel):
    status: str
    model_loaded: bool
    gpu_available: bool
    gpu_name: Optional[str] = None
    gpu_memory_gb: Optional[float] = None


# Global model instance
_inference = None
_model_loaded = False


def get_api_key():
    """Get API key from environment."""
    return os.environ.get("PARTBUILDER_API_KEY", "")


# FastAPI app
app = FastAPI(
    title="PartBuilder Inference Server",
    description="SAM 3D Objects inference API for 3D model generation from images",
    version="0.1.0",
)

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def verify_api_key(api_key: str = Security(api_key_header)):
    """Verify API key if configured."""
    expected_key = get_api_key()
    if expected_key and api_key != expected_key:
        raise HTTPException(status_code=401, detail="Invalid API key")
    return api_key


def load_model():
    """Load the SAM 3D Objects model."""
    global _inference, _model_loaded

    if _model_loaded:
        return

    try:
        from inference import Inference

        tag = "hf"
        config_path = SAM3D_PATH / f"checkpoints/{tag}/pipeline.yaml"

        if not config_path.exists():
            raise FileNotFoundError(
                f"Model checkpoints not found at {config_path}. "
                "Please download from HuggingFace (see setup.md)"
            )

        print(f"Loading model from {config_path}...")
        _inference = Inference(str(config_path), compile=False)
        _model_loaded = True
        print("Model loaded successfully!")

    except Exception as e:
        print(f"Failed to load model: {e}")
        raise


def get_gpu_info() -> dict:
    """Get GPU information."""
    try:
        import torch

        if torch.cuda.is_available():
            gpu_name = torch.cuda.get_device_name(0)
            gpu_memory = torch.cuda.get_device_properties(0).total_memory / (1024**3)
            return {
                "available": True,
                "name": gpu_name,
                "memory_gb": round(gpu_memory, 1),
            }
    except Exception:
        pass

    return {"available": False, "name": None, "memory_gb": None}


@app.on_event("startup")
async def startup():
    """Load model on startup."""
    try:
        load_model()
    except Exception as e:
        print(f"Warning: Could not load model on startup: {e}")


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Check server health and model status."""
    gpu_info = get_gpu_info()

    return HealthResponse(
        status="healthy" if _model_loaded else "degraded",
        model_loaded=_model_loaded,
        gpu_available=gpu_info["available"],
        gpu_name=gpu_info["name"],
        gpu_memory_gb=gpu_info["memory_gb"],
    )


@app.post("/generate", response_model=GenerateResponse, dependencies=[Depends(verify_api_key)])
async def generate_3d(request: GenerateRequest):
    """Generate 3D model from image."""
    global _inference

    if not _model_loaded:
        try:
            load_model()
        except Exception as e:
            return GenerateResponse(success=False, error=f"Model not loaded: {str(e)}")

    try:
        start_time = time.time()

        # Decode image
        image_bytes = base64.b64decode(request.image)
        image = Image.open(io.BytesIO(image_bytes))
        image_array = np.array(image)

        # Handle mask
        if request.mask:
            mask_bytes = base64.b64decode(request.mask)
            mask = Image.open(io.BytesIO(mask_bytes))
            mask_array = np.array(mask)
            if mask_array.ndim == 3:
                mask_array = mask_array[..., -1]
            mask_array = mask_array > 0
        else:
            # Load mask from auto-segmentation results
            # This requires pre-computed masks or SAM integration
            from inference import load_single_mask

            # For now, create a full mask (entire image)
            mask_array = np.ones(image_array.shape[:2], dtype=bool)

        # Run inference
        output = _inference(image_array, mask_array, seed=request.seed)

        # Export to PLY
        with tempfile.NamedTemporaryFile(suffix=".ply", delete=False) as f:
            output["gs"].save_ply(f.name)
            ply_data = Path(f.name).read_bytes()
            os.unlink(f.name)

        inference_time = time.time() - start_time

        return GenerateResponse(
            success=True,
            ply_data=base64.b64encode(ply_data).decode("utf-8"),
            inference_time=inference_time,
        )

    except Exception as e:
        import traceback
        traceback.print_exc()
        return GenerateResponse(success=False, error=str(e))


@app.get("/")
async def root():
    """Root endpoint with API info."""
    return {
        "name": "PartBuilder Inference Server",
        "version": "0.1.0",
        "docs": "/docs",
        "health": "/health",
    }


def main():
    parser = argparse.ArgumentParser(description="PartBuilder Inference Server")
    parser.add_argument("--host", default="0.0.0.0", help="Host to bind to")
    parser.add_argument("--port", type=int, default=8000, help="Port to bind to")
    parser.add_argument("--reload", action="store_true", help="Enable auto-reload")

    args = parser.parse_args()

    print(f"Starting PartBuilder Inference Server on {args.host}:{args.port}")
    print(f"SAM 3D Objects path: {SAM3D_PATH}")
    print(f"API docs available at: http://{args.host}:{args.port}/docs")

    uvicorn.run(
        "inference_server:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
    )


if __name__ == "__main__":
    main()
