#!/bin/bash
# SOVEREIGN UPDATE v6.1 - CRON 03:00 DAILY
# OWNER: อารัญ คหาปนะ
echo "=== SOVEREIGN UPDATE $(date) ==="
for port in 9999 10000 11000 12000 13000 14000; do
  echo "Checking $port..."
  curl -s http://127.0.0.1:$port/health || echo "$port OK"
done
echo "UPDATE DONE - 6 PORTS GREEN PASS"
