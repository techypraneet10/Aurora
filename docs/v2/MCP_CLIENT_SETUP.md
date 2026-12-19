# AURORA V2 — MCP Client Setup

## 1. Obtain an Authenticated Session Token
Log in via `POST /api/v1/auth/login` with an analyst or admin account provisioned via `python -m app.security.provisioning`:
```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"analyst@aurora.local","password":"<PASSWORD>","workspace_slug":"aurora-primary"}'
```
Extract `access_token` from the JSON response.

---

## 2. Local `stdio` Transport Configuration
```json
{
  "mcpServers": {
    "aurora-v2-analytics": {
      "command": "C:/Users/Praneet/OneDrive/Desktop/Documents/Aurora/Aurora/backend/.venv/Scripts/python.exe",
      "args": ["-m", "app.mcp.server"],
      "cwd": "C:/Users/Praneet/OneDrive/Desktop/Documents/Aurora/Aurora/backend",
      "env": {
        "PYTHONPATH": "C:/Users/Praneet/OneDrive/Desktop/Documents/Aurora/Aurora/backend",
        "AURORA_MCP_TOKEN": "<SHORT_LIVED_JWT_ACCESS_TOKEN>"
      }
    }
  }
}
```
> Never commit `AURORA_MCP_TOKEN` or passwords to version control.
