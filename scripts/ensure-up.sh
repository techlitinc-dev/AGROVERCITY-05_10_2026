#!/usr/bin/env bash
# Keep the Agrovercity farmer API (port 8000) alive — the superadmin gateway
# proxies to it, so when it dies every superadmin page shows load errors.
if ! ss -ltn | grep -q ':8000 '; then
  cd /root/Agrovercity_project/AGROVERCITY_05_10_2026/backend
  setsid nohup ./.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload --timeout-graceful-shutdown 5 \
    >> /root/Agrovercity_project/AGROVERCITY_05_10_2026/logs/backend.log 2>&1 &
  echo "$(date -Iseconds) restarted farmer API" >> /root/Agrovercity_project/AGROVERCITY_05_10_2026/logs/watchdog.log
fi
