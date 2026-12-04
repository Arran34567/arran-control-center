# memory_guard.py - โดย อารัญ คหาปนะ
# กัน Memory Leak - Restart ตัวเองเมื่อ RAM เกิน
import os
import psutil

LIMIT_PERCENT = 85

def check_memory():
    mem = psutil.virtual_memory()
    print(f"RAM: {mem.percent}% ใช้ไปแล้ว")
    if mem.percent > LIMIT_PERCENT:
        print("RAM เกิน 85%! กำลัง Restart ตัวเอง...")
        os._exit(1)
        return True
    return False

if __name__ == "__main__":
    check_memory()
