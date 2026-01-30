# CLAUDE.md - PartBuilder Project Guide

## Project Overview

PartBuilder is an MCP (Model Context Protocol) server that enables AI agents to generate 3D models from images using Meta's SAM 3D Objects foundation model. The primary use case is allowing agents to request 3D parts from images and receive Three.js-compatible models.

## Quick Commands

```bash
# Install dependencies
pip install -e .

# Run MCP server
partbuilder
# or: python -m partbuilder.server

# Run inference server (on Linux with GPU)
python scripts/inference_server.py --port 8000

# Run tests
pytest

# Format code
ruff format src/
ruff check --fix src/
```

## Architecture

### Core Components

| File | Purpose |
|------|---------|
| `src/partbuilder/server.py` | MCP server - tool definitions, request handling |
| `src/partbuilder/config.py` | Configuration via pydantic-settings |
| `src/partbuilder/backends/base.py` | Abstract backend interface |
| `src/partbuilder/backends/cloud_gpu.py` | RunPod serverless backend |
| `src/partbuilder/backends/remote_linux.py` | Self-hosted Linux backend |
| `src/partbuilder/utils/conversion.py` | PLY to GLTF conversion |
| `scripts/inference_server.py` | FastAPI server for remote Linux |

### Data Flow

```
Image (base64/path)
    │
    ▼
MCP Server (server.py)
    │
    ├── CloudGPUBackend ──► RunPod API ──► PLY data
    │                                         │
    └── RemoteLinuxBackend ──► inference_server.py ──► PLY data
                                                          │
                                                          ▼
                                              conversion.py (optional)
                                                          │
                                                          ▼
                                              GLTF for Three.js
```

### Backend Selection

Configured via `PARTBUILDER_BACKEND` env var:
- `cloud_gpu`: RunPod serverless (default)
- `remote_linux`: Self-hosted server

Backends are hot-swappable via the `switch_backend` MCP tool.

## Code Patterns

### Adding a New Backend

1. Create `src/partbuilder/backends/new_backend.py`
2. Implement `InferenceBackend` interface:

```python
from partbuilder.backends.base import InferenceBackend, InferenceResult

class NewBackend(InferenceBackend):
    async def initialize(self) -> None:
        # Set up connections
        pass

    async def health_check(self) -> bool:
        # Return True if backend is ready
        pass

    async def generate_3d(
        self,
        image_data: bytes,
        mask_data: Optional[bytes] = None,
        mask_index: int = 0,
        seed: Optional[int] = None,
        output_path: Optional[Path] = None,
    ) -> InferenceResult:
        # Return InferenceResult with ply_data or error
        pass

    async def close(self) -> None:
        # Clean up resources
        pass
```

3. Add to `config.py`:
```python
class BackendType(str, Enum):
    NEW_BACKEND = "new_backend"
```

4. Add to `server.py`:
```python
if _settings.backend == BackendType.NEW_BACKEND:
    _backend = NewBackend(_settings.new_backend)
```

### Configuration Pattern

All config uses pydantic-settings with nested env vars:

```python
# .env
PARTBUILDER_BACKEND=cloud_gpu
PARTBUILDER_CLOUD_GPU__API_KEY=xxx
PARTBUILDER_CLOUD_GPU__TIMEOUT=300
```

Access in code:
```python
from partbuilder.config import load_settings
settings = load_settings()
print(settings.cloud_gpu.api_key)
```

### Error Handling

Always return `InferenceResult` with error field set, never raise:

```python
try:
    # inference logic
    return InferenceResult(ply_data=data, metadata={...})
except SomeError as e:
    return InferenceResult(error=f"Failed: {str(e)}")
```

### Async Patterns

All backend methods are async. Use `httpx.AsyncClient` for HTTP:

```python
async with httpx.AsyncClient() as client:
    response = await client.post(url, json=payload)
```

## Testing

### Unit Tests

```bash
pytest tests/unit/
```

### Integration Tests (requires backend)

```bash
# With cloud backend
PARTBUILDER_BACKEND=cloud_gpu pytest tests/integration/

# With remote backend
PARTBUILDER_BACKEND=remote_linux pytest tests/integration/
```

### Manual Testing

```python
# Test MCP server locally
from partbuilder.server import call_tool

result = await call_tool("check_backend_status", {})
print(result)
```

## Key Dependencies

| Package | Purpose |
|---------|---------|
| `mcp` | MCP server framework |
| `httpx` | Async HTTP client |
| `pydantic` | Data validation |
| `pydantic-settings` | Environment config |
| `trimesh` | 3D mesh manipulation |
| `pygltflib` | GLTF export |
| `pillow` | Image processing |
| `numpy` | Array operations |

### SAM 3D Objects Dependencies (server-side only)

| Package | Purpose |
|---------|---------|
| `torch` | PyTorch with CUDA |
| `pytorch3d` | 3D deep learning |
| `kaolin` | NVIDIA 3D library |
| `hydra-core` | Config management |

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `PARTBUILDER_BACKEND` | `cloud_gpu` | Active backend |
| `PARTBUILDER_CLOUD_GPU__API_KEY` | - | RunPod API key |
| `PARTBUILDER_CLOUD_GPU__ENDPOINT_ID` | - | RunPod endpoint |
| `PARTBUILDER_CLOUD_GPU__TIMEOUT` | `300` | Request timeout (s) |
| `PARTBUILDER_REMOTE_LINUX__HOST` | `localhost` | Server hostname |
| `PARTBUILDER_REMOTE_LINUX__PORT` | `8000` | Server port |
| `PARTBUILDER_REMOTE_LINUX__API_KEY` | - | Optional auth key |
| `PARTBUILDER_REMOTE_LINUX__USE_SSL` | `false` | Use HTTPS |
| `PARTBUILDER_OUTPUT__OUTPUT_DIR` | `./output` | Where to save models |
| `PARTBUILDER_OUTPUT__CONVERT_TO_GLTF` | `true` | Auto-convert to GLTF |

## Common Tasks

### Deploy to RunPod

1. Create Dockerfile with SAM 3D Objects
2. Deploy as serverless endpoint
3. Update `PARTBUILDER_CLOUD_GPU__ENDPOINT_ID`

### Set Up Remote Linux Server

```bash
# On Linux server with GPU
cd sam-3d-objects
mamba env create -f environments/default.yml
mamba activate sam3d-objects
# ... install deps (see README)

# Start server
python ../scripts/inference_server.py --port 8000
```

### Add New MCP Tool

1. Add to `list_tools()` in `server.py`
2. Add handler in `call_tool()`
3. Document in README

## Debugging

### MCP Server Issues

```bash
# Run with verbose logging
PYTHONUNBUFFERED=1 partbuilder 2>&1 | tee mcp.log
```

### Backend Connection Issues

```python
# Test backend directly
from partbuilder.backends.remote_linux import RemoteLinuxBackend
from partbuilder.config import RemoteLinuxConfig

config = RemoteLinuxConfig(host="your-server", port=8000)
backend = RemoteLinuxBackend(config)
await backend.initialize()
print(await backend.health_check())
```

### Conversion Issues

```python
# Test PLY to GLTF
from partbuilder.utils.conversion import ply_to_gltf
from pathlib import Path

ply_to_gltf(Path("model.ply"), Path("model.glb"))
```

## Performance Notes

- First inference on remote server takes ~30s (model loading)
- Subsequent inferences take ~10-20s depending on GPU
- GLTF conversion adds ~1-5s for typical models
- Cloud GPU has cold start latency (~30-60s if scaled to zero)

## Security Considerations

- API keys in `.env` only, never in code
- Remote server API key is optional but recommended
- No user input is executed; base64 images only
- SAM 3D Objects has safety filters (see their repo)

## Related Projects

- [SAM 3D Objects](https://github.com/facebookresearch/sam-3d-objects) - The underlying model
- [MCP Protocol](https://modelcontextprotocol.io) - Model Context Protocol spec
- [Gaussian Splats 3D](https://github.com/mkkellogg/GaussianSplats3D) - Three.js Gaussian Splat viewer
