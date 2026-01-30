"""Conversion utilities for 3D model formats."""

from pathlib import Path
from typing import Optional, Union
import io

import numpy as np
import trimesh
from pygltflib import GLTF2


def gaussian_splat_to_mesh(
    ply_data: Union[bytes, Path],
    output_path: Optional[Path] = None,
    resolution: int = 128,
) -> Union[bytes, Path]:
    """
    Convert a Gaussian Splat PLY to a mesh.

    Note: This is a simplified conversion that creates a point cloud
    visualization mesh. For true Gaussian Splat rendering in Three.js,
    use a specialized viewer like @mkkellogg/gaussian-splats-3d.

    Args:
        ply_data: PLY file bytes or path
        output_path: Where to save the GLTF (if None, returns bytes)
        resolution: Resolution for marching cubes if densifying

    Returns:
        GLTF bytes or path to saved file
    """
    # Load PLY
    if isinstance(ply_data, Path):
        ply_data = ply_data.read_bytes()

    # Parse PLY with trimesh
    ply_file = io.BytesIO(ply_data)
    cloud = trimesh.load(ply_file, file_type="ply")

    # For Gaussian Splats, we extract point positions and colors
    # and create a simple mesh representation
    if hasattr(cloud, "vertices"):
        vertices = np.array(cloud.vertices)
        colors = None
        if hasattr(cloud, "colors"):
            colors = np.array(cloud.colors)
        elif hasattr(cloud, "visual") and hasattr(cloud.visual, "vertex_colors"):
            colors = np.array(cloud.visual.vertex_colors)

        # Create point cloud mesh (small spheres at each point)
        mesh = _create_point_cloud_mesh(vertices, colors)
    else:
        # Already a mesh
        mesh = cloud

    # Export to GLTF
    gltf_data = mesh.export(file_type="glb")

    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(gltf_data)
        return output_path

    return gltf_data


def _create_point_cloud_mesh(
    vertices: np.ndarray,
    colors: Optional[np.ndarray] = None,
    point_size: float = 0.01,
) -> trimesh.Trimesh:
    """Create a mesh from point cloud using small icospheres."""
    # For large point clouds, subsample
    max_points = 10000
    if len(vertices) > max_points:
        indices = np.random.choice(len(vertices), max_points, replace=False)
        vertices = vertices[indices]
        if colors is not None:
            colors = colors[indices]

    # Create icosphere template
    sphere = trimesh.creation.icosphere(subdivisions=1, radius=point_size)

    meshes = []
    for i, vertex in enumerate(vertices):
        s = sphere.copy()
        s.apply_translation(vertex)
        if colors is not None and i < len(colors):
            s.visual.vertex_colors = np.tile(colors[i], (len(s.vertices), 1))
        meshes.append(s)

    # Concatenate all meshes
    combined = trimesh.util.concatenate(meshes)
    return combined


def ply_to_gltf(
    ply_path: Path,
    gltf_path: Optional[Path] = None,
) -> Path:
    """
    Convert PLY file to GLTF format.

    Args:
        ply_path: Path to input PLY file
        gltf_path: Path to output GLTF file (defaults to same name with .glb extension)

    Returns:
        Path to the created GLTF file
    """
    if gltf_path is None:
        gltf_path = ply_path.with_suffix(".glb")

    gaussian_splat_to_mesh(ply_path, gltf_path)
    return gltf_path
