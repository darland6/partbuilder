# /switch-backend - Change PartBuilder Backend

Switch between cloud_gpu (RunPod) and remote_linux (self-hosted) backends.

## Trigger

`/switch-backend [cloud_gpu|remote_linux]`

Or just `/switch-backend` to see options.

## Workflow

### Step 1: Show Current Status

```
Current Backend: [cloud_gpu / remote_linux]
Status: [healthy / unavailable]
```

### Step 2: If No Argument Provided

Ask the user:

```
Available Backends:

1. cloud_gpu (RunPod Serverless)
   - No local GPU required
   - Pay-per-use pricing
   - May have cold start latency
   - Requires: PARTBUILDER_CLOUD_GPU__API_KEY, ENDPOINT_ID

2. remote_linux (Self-Hosted)
   - Full control over hardware
   - No per-request costs
   - Requires Linux + NVIDIA GPU (32GB+ VRAM)
   - Requires: inference_server.py running

Which backend would you like to use?
```

### Step 3: Switch Backend

Call the MCP tool `switch_backend` with the selected backend:

```json
{
  "backend": "cloud_gpu"  // or "remote_linux"
}
```

### Step 4: Verify New Backend

Call `check_backend_status` and report:

```
✓ Switched to [backend_type]

Status: [healthy / unavailable]

[If unavailable, show configuration help]
```

### Step 5: Offer Next Steps

```
Backend switched successfully.

Next:
- /generate-3d to create a 3D model
- /partbuilder-status to check detailed status
```

## Required MCP Tools

- `switch_backend`
- `check_backend_status`
