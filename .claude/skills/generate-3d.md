# /generate-3d - Image to 3D Model Workflow

Generate a 3D model from an image using SAM 3D Objects. This skill guides you through the complete workflow from input image to Three.js-ready output.

## Trigger

Invoke with `/generate-3d` followed by an image path, or just `/generate-3d` to be prompted.

## Guided Workflow

Follow these steps exactly in order:

### Step 1: Gather Input Image

**If image path was provided as argument:**
- Validate the file exists
- Check it's a supported format (PNG, JPEG, WebP, BMP)
- Display the image to confirm it's correct

**If no image path provided, ask:**
```
What image would you like to convert to 3D?

Please provide:
- A file path to a local image, OR
- Drag and drop an image here
```

### Step 2: Analyze the Image

Read and display the image, then analyze:

1. **Check image dimensions** - Report width x height
2. **Identify main subjects** - Describe what objects are visible
3. **Assess suitability** - Note if the image has:
   - Clear subject matter (good)
   - Multiple objects (may need masking)
   - Complex background (may need masking)
   - Low resolution (warn user)

**Ask the user:**
```
I can see [describe contents].

Options:
1. Generate 3D of the entire image
2. Generate 3D of a specific object (I'll help create a mask)
3. You provide a mask image

Which approach would you like?
```

### Step 3: Check Backend Status

Run the MCP tool `check_backend_status` and report:

```
Backend Status:
- Type: [cloud_gpu / remote_linux]
- Status: [healthy / unavailable]
```

**If unavailable:**
- Explain the issue
- Offer to switch backends if both are configured
- Provide troubleshooting steps:
  - For cloud_gpu: Check PARTBUILDER_CLOUD_GPU__API_KEY and ENDPOINT_ID
  - For remote_linux: Ensure inference_server.py is running

**Ask to proceed** only if backend is healthy.

### Step 4: Configure Generation

Ask the user about output preferences:

```
Output Configuration:

1. Format:
   - PLY (Gaussian Splat) - Best quality, needs special viewer
   - GLTF (Mesh) - Universal Three.js support
   - Both (Recommended)

2. Output name: [suggest based on input filename]

3. Seed (optional): For reproducible results
```

Use the `AskUserQuestion` tool with these options.

### Step 5: Generate 3D Model

**Inform the user:**
```
Starting 3D generation...

This typically takes:
- Cloud GPU: 30-60 seconds (may have cold start)
- Remote Linux: 10-30 seconds (if model is loaded)

Please wait...
```

**Call the MCP tool `generate_3d_from_image`** with:
```json
{
  "image_base64": "<base64 encoded image>",
  "mask_base64": "<if mask was created/provided>",
  "mask_index": 0,
  "seed": <if provided>,
  "output_format": "<user's choice>",
  "output_name": "<user's choice or auto>"
}
```

### Step 6: Report Results

**On success, display:**

```
✓ 3D Model Generated Successfully!

Output Files:
- PLY (Gaussian Splat): /path/to/output/model.ply
- GLTF (Three.js Mesh): /path/to/output/model.glb

Metadata:
- Backend: [cloud_gpu / remote_linux]
- Inference time: [X.XX seconds]
- Seed used: [if applicable]
```

### Step 7: Provide Usage Instructions

**For GLTF output:**

```javascript
// Three.js - GLTF Loader
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader';

const scene = new THREE.Scene();
const loader = new GLTFLoader();

loader.load('/path/to/model.glb', (gltf) => {
  scene.add(gltf.scene);

  // Center the model
  const box = new THREE.Box3().setFromObject(gltf.scene);
  const center = box.getCenter(new THREE.Vector3());
  gltf.scene.position.sub(center);
});
```

**For PLY Gaussian Splat output:**

```javascript
// Three.js - Gaussian Splat Viewer
// npm install @mkkellogg/gaussian-splats-3d

import * as GaussianSplats3D from '@mkkellogg/gaussian-splats-3d';

const viewer = new GaussianSplats3D.Viewer({
  cameraUp: [0, 1, 0],
  initialCameraPosition: [0, 0, 5],
  initialCameraLookAt: [0, 0, 0]
});

viewer.addSplatScene('/path/to/model.ply')
  .then(() => viewer.start());
```

### Step 8: Offer Next Actions

```
What would you like to do next?

1. Generate another model from a different image
2. Regenerate with different settings (mask, seed, format)
3. View the model (if viewer available)
4. Copy the Three.js code to clipboard
5. Done
```

## Error Handling

**Image not found:**
```
The image file was not found at: [path]

Please check:
- The file path is correct
- The file exists
- You have read permissions
```

**Backend unavailable:**
```
The [backend_type] backend is not available.

Current configuration:
- Backend: [backend_type]
- [Show relevant env vars without secrets]

Troubleshooting:
1. Check your .env file
2. [Backend-specific steps]

Would you like to switch to [other_backend]?
```

**Generation failed:**
```
3D generation failed: [error message]

Possible causes:
- Image too complex or low quality
- GPU out of memory (try smaller image)
- Network timeout (try again)

Suggestions:
1. Try with a simpler image
2. Provide a mask to isolate the subject
3. Check server logs for details
```

## Required MCP Tools

This skill requires the PartBuilder MCP server with these tools:
- `check_backend_status` - Verify backend health
- `generate_3d_from_image` - Run 3D generation
- `switch_backend` - Change backends (optional)

## Prerequisites

1. PartBuilder MCP server must be running
2. At least one backend must be configured:
   - Cloud GPU: RunPod API key + endpoint
   - Remote Linux: inference_server.py running on GPU machine
