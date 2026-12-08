#!/bin/bash
# SETUP CRON SOVEREIGN EMPIRE
# OWNER: อารัญ คหาปนะ

# 03:00 อัปเดต 6 พอร์ต
(crontab -l 2>/dev/null; echo "0 3 * * * /opt/global_update_v6.sh >> /opt/global_update.log 2>&1") | crontab -

# 20:00 รายงานกำไรส่ง LINE OA
(crontab -l 2>/dev/null; echo "0 20 * * * curl -s -X POST http://127.0.0.1:14000/api/digest/send-line >> /opt/digest_line.log 2>&1") | crontab -

crontab -l | grep -E "global_update|send-line"
