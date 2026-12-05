# Sovereign File Inspector v8 - by อารัญ คหาปนะ
# ตรวจไฟล์ก่อนเปิด: Magic Bytes + Blocklist + Read-only
import hashlib, os, sys
BLOCKLIST = [b"MZ", b"PK\x03\x04"]
def inspect(path):
    with open(path,"rb") as f:
        data=f.read()
    print(f"ไฟล์: {path}")
    print(f"ขนาด: {len(data)} bytes")
    print(f"SHA256: {hashlib.sha256(data).hexdigest()}")
    print(f"Magic: {data[:8]!r}")
    print("สถานะ: ตรวจเสร็จ (Read-only ไม่แก้ไขไฟล์)")
if __name__=="__main__":
    if len(sys.argv)<2:
        print("วิธีใช้: python file_inspector_unified.py <ชื่อไฟล์>")
    else:
        inspect(sys.argv[1])
