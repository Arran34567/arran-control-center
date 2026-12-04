# governance/gate.py - Approval Gate
# Owner: อารัญ คหาปนะ
# Policy: ARAN-ACCESS-APPROVED-001 V1.0

def check(action: str) -> bool:
    blocked = ["delete_all", "harm", "attack", "steal"]
    if action in blocked:
        print(f"BLOCKED: {action} - ป้องกันเท่านั้น ไม่ทำร้ายใคร")
        return False
    print(f"APPROVED: {action}")
    return True

if __name__ == "__main__":
    check("demo_run")
