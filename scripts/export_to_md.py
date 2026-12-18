import json
import sys
from pathlib import Path


def build_markdown(data: dict) -> str:
    owner = data.get("owner", "Arran Kahapana (Arran)")
    exported_at = data.get("exported_at", "")
    summary = data.get("summary", {})
    pillars = data.get("pillars", [])
    tasks = data.get("tasks", [])
    logs = data.get("logs", [])

    lines = [
        f"# Master Blueprint Daily Summary — {owner}",
        "",
        f"- **Exported At:** `{exported_at}`",
        f"- **Pillars:** {summary.get('pillars', len(pillars))}",
        f"- **Subsystems:** {summary.get('active_subsystems', 0)} / {summary.get('subsystems', 0)} active",
        f"- **Tasks:** {summary.get('done_tasks', 0)} / {summary.get('tasks', len(tasks))} done",
        f"- **Logs:** {summary.get('logs', len(logs))}",
        "",
        "## Pillars Overview",
        "",
        "| Pillar | Name | Active Subsystems | Done / Total Tasks |",
        "|---|---|---:|---:|",
    ]

    for p in pillars:
        order = p.get("pillar_order", "")
        name_en = p.get("name_en", "")
        name_th = p.get("name_th", "")
        active_s = p.get("active_subsystems", 0)
        total_s = p.get("total_subsystems", 0)
        done_t = p.get("done_tasks", 0)
        total_t = p.get("total_tasks", 0)
        lines.append(
            f"| P{order} | {name_en} ({name_th}) | {active_s}/{total_s} | {done_t}/{total_t} |"
        )

    lines.extend(["", "## Tasks", ""])
    if tasks:
        for t in tasks:
            lines.append(
                f"- `[#{t.get('id')}]` **{t.get('subsystem_code')}** ({t.get('phase')}) "
                f"— `{t.get('status')}`: {t.get('title')}"
            )
    else:
        lines.append("- ยังไม่มีรายการงาน")

    lines.extend(["", "## Recent Logs", ""])
    if logs:
        for l in logs:
            lines.append(
                f"- `[#{l.get('id')}]` `{l.get('created_at')}` **{l.get('subsystem_code')}** "
                f"({l.get('grid_node') or 'grid'}) `{l.get('log_type')}`: {l.get('message')}"
            )
    else:
        lines.append("- ยังไม่มีบันทึกสัญญาณ")

    return "\n".join(lines) + "\n"


def main() -> None:
    if len(sys.argv) < 3:
        print("Usage: python scripts/export_to_md.py <input.json> <output.md>")
        sys.exit(1)

    src = Path(sys.argv[1])
    dst = Path(sys.argv[2])
    data = json.loads(src.read_text(encoding="utf-8"))
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(build_markdown(data), encoding="utf-8")
    print(f"Wrote {dst}")


if __name__ == "__main__":
    main()
