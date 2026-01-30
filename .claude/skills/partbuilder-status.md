# /partbuilder-status - Check Backend Status

Quick status check for the PartBuilder 3D generation backend.

## Trigger

`/partbuilder-status`

## Workflow

### Step 1: Check Backend Health

Call the MCP tool `check_backend_status` and display:

```
PartBuilder Status
==================

Backend Type: [cloud_gpu / remote_linux]
Status: [healthy / unavailable]

Configuration:
- [For cloud_gpu] Endpoint: [endpoint_id]
- [For remote_linux] Server: [host:port]
```

### Step 2: If Healthy

```
✓ Backend is ready for 3D generation

Use /generate-3d to create a 3D model from an image.
```

### Step 3: If Unavailable

**For cloud_gpu:**
```
✗ Cloud GPU backend unavailable

Troubleshooting:
1. Check PARTBUILDER_CLOUD_GPU__API_KEY in .env
2. Check PARTBUILDER_CLOUD_GPU__ENDPOINT_ID in .env
3. Verify RunPod endpoint is deployed and running
4. Check RunPod dashboard for endpoint status

Would you like to switch to remote_linux backend?
```

**For remote_linux:**
```
✗ Remote Linux backend unavailable

Troubleshooting:
1. Ensure inference_server.py is running:
   python scripts/inference_server.py --port 8000

2. Check server is reachable:
   curl http://[host]:[port]/health

3. Verify firewall allows port [port]

4. Check server logs for errors

Would you like to switch to cloud_gpu backend?
```

## Required MCP Tools

- `check_backend_status`
- `switch_backend` (optional)
