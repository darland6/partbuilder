"""MCP Server for PartBuilder - 3D part generation from images."""

import base64
import uuid
from pathlib import Path
from typing import Optional

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent

from partbuilder.config import BackendType, load_settings
from partbuilder.backends import CloudGPUBackend, RemoteLinuxBackend, InferenceBackend
from partbuilder.utils.conversion import ply_to_gltf


# Initialize server
server = Server("partbuilder")

# Global backend instance
_backend: Optional[InferenceBackend] = None
_settings = None


async def get_backend() -> InferenceBackend:
    """Get or initialize the inference backend."""
    global _backend, _settings

    if _backend is None:
        _settings = load_settings()

        if _settings.backend == BackendType.CLOUD_GPU:
            _backend = CloudGPUBackend(_settings.cloud_gpu)
        else:
            _backend = RemoteLinuxBackend(_settings.remote_linux)

        await _backend.initialize()

    return _backend


@server.list_tools()
async def list_tools() -> list[Tool]:
    """List available MCP tools."""
    return [
        Tool(
            name="generate_3d_from_image",
            description="""Generate a 3D model from an image using SAM 3D Objects.

Takes an image and optionally a mask, returns a 3D model in PLY (Gaussian Splat)
and/or GLTF format for use in Three.js.

The model reconstructs full 3D geometry and texture from a single image.""",
            inputSchema={
                "type": "object",
                "properties": {
                    "image_base64": {
                        "type": "string",
                        "description": "Base64 encoded image (PNG or JPEG)",
                    },
                    "image_path": {
                        "type": "string",
                        "description": "Path to image file (alternative to base64)",
                    },
                    "mask_base64": {
                        "type": "string",
                        "description": "Optional base64 encoded mask image",
                    },
                    "mask_index": {
                        "type": "integer",
                        "description": "Which auto-detected mask to use (default: 0)",
                        "default": 0,
                    },
                    "seed": {
                        "type": "integer",
                        "description": "Random seed for reproducibility",
                    },
                    "output_format": {
                        "type": "string",
                        "enum": ["ply", "gltf", "both"],
                        "description": "Output format: ply (Gaussian Splat), gltf (Three.js compatible), or both",
                        "default": "both",
                    },
                    "output_name": {
                        "type": "string",
                        "description": "Base name for output files (without extension)",
                    },
                },
                "oneOf": [
                    {"required": ["image_base64"]},
                    {"required": ["image_path"]},
                ],
            },
        ),
        Tool(
            name="check_backend_status",
            description="Check if the 3D generation backend is available and healthy.",
            inputSchema={
                "type": "object",
                "properties": {},
            },
        ),
        Tool(
            name="switch_backend",
            description="Switch between cloud GPU and remote Linux backends.",
            inputSchema={
                "type": "object",
                "properties": {
                    "backend": {
                        "type": "string",
                        "enum": ["cloud_gpu", "remote_linux"],
                        "description": "Which backend to use",
                    },
                },
                "required": ["backend"],
            },
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    """Handle tool calls."""
    global _backend, _settings

    if name == "generate_3d_from_image":
        return await _handle_generate_3d(arguments)
    elif name == "check_backend_status":
        return await _handle_check_status()
    elif name == "switch_backend":
        return await _handle_switch_backend(arguments)
    else:
        return [TextContent(type="text", text=f"Unknown tool: {name}")]


async def _handle_generate_3d(arguments: dict) -> list[TextContent]:
    """Handle 3D generation request."""
    try:
        backend = await get_backend()

        # Get image data
        if "image_base64" in arguments:
            image_data = base64.b64decode(arguments["image_base64"])
        elif "image_path" in arguments:
            image_path = Path(arguments["image_path"])
            if not image_path.exists():
                return [TextContent(type="text", text=f"Image file not found: {image_path}")]
            image_data = image_path.read_bytes()
        else:
            return [TextContent(type="text", text="Either image_base64 or image_path required")]

        # Get optional mask
        mask_data = None
        if "mask_base64" in arguments:
            mask_data = base64.b64decode(arguments["mask_base64"])

        # Determine output path
        output_name = arguments.get("output_name", f"model_{uuid.uuid4().hex[:8]}")
        output_dir = _settings.output.output_dir
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / output_name

        # Generate 3D model
        result = await backend.generate_3d(
            image_data=image_data,
            mask_data=mask_data,
            mask_index=arguments.get("mask_index", 0),
            seed=arguments.get("seed"),
            output_path=output_path,
        )

        if not result.success:
            return [TextContent(type="text", text=f"Generation failed: {result.error}")]

        # Handle format conversion
        output_format = arguments.get("output_format", "both")
        response_parts = []

        if result.ply_path and output_format in ("ply", "both"):
            response_parts.append(f"PLY file: {result.ply_path}")

        if output_format in ("gltf", "both"):
            if result.ply_path:
                gltf_path = ply_to_gltf(result.ply_path)
                response_parts.append(f"GLTF file: {gltf_path}")
            elif result.ply_data:
                gltf_path = output_path.with_suffix(".glb")
                ply_to_gltf(result.ply_data, gltf_path)
                response_parts.append(f"GLTF file: {gltf_path}")

        response_parts.append(f"Metadata: {result.metadata}")

        return [TextContent(type="text", text="\n".join(response_parts))]

    except Exception as e:
        return [TextContent(type="text", text=f"Error: {str(e)}")]


async def _handle_check_status() -> list[TextContent]:
    """Check backend status."""
    try:
        backend = await get_backend()
        is_healthy = await backend.health_check()

        status = "healthy" if is_healthy else "unavailable"
        backend_type = _settings.backend.value

        return [TextContent(
            type="text",
            text=f"Backend: {backend_type}\nStatus: {status}"
        )]
    except Exception as e:
        return [TextContent(type="text", text=f"Error checking status: {str(e)}")]


async def _handle_switch_backend(arguments: dict) -> list[TextContent]:
    """Switch to a different backend."""
    global _backend, _settings

    try:
        new_backend = arguments["backend"]

        # Close existing backend
        if _backend:
            await _backend.close()
            _backend = None

        # Update settings (in memory only)
        _settings = load_settings()
        _settings.backend = BackendType(new_backend)

        # Initialize new backend
        await get_backend()

        return [TextContent(type="text", text=f"Switched to {new_backend} backend")]
    except Exception as e:
        return [TextContent(type="text", text=f"Error switching backend: {str(e)}")]


async def main():
    """Run the MCP server."""
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options(),
        )


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
