---
purpose: Server management for browser visualizations
load_when: --location browser
---

## Health Check

```bash
curl -s --connect-timeout 2 http://localhost:11824/health
```

## Start Server

```bash
nohup python {PLUGIN_PATH}/skills/run/scripts/server.py --port 11824 > /dev/null 2>&1 &
echo $! > .billboard/server.pid
sleep 2
curl -s --connect-timeout 2 http://localhost:11824/health
```

## Stop Server

```bash
if [ -f .billboard/server.pid ]; then
    kill $(cat .billboard/server.pid) 2>/dev/null
    rm .billboard/server.pid
fi
```

## Browser Workflow

1. Health check
2. If not running: start server, wait 2s, verify health
3. If startup fails: check port conflict with `lsof -i :11824`
4. Run `billboard post <chart_type> <query> --location browser`
5. Tell user: "Visualization at http://localhost:11824"
