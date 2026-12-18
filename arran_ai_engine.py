from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional


@dataclass
class DecisionPlan:
    risk_score: int
    level: str
    prioritized_tasks: List[Dict[str, Any]]
    recommended_actions: List[Dict[str, Any]]
    summary: str


def compute_risk_score(
    alert_logs: int,
    open_tasks: int,
    paused_subsystems: int,
    total_subsystems: int = 16,
) -> tuple[int, str]:
    raw = (alert_logs * 22) + (open_tasks * 8) + (paused_subsystems * 12)
    if total_subsystems > 0 and paused_subsystems == total_subsystems:
        raw += 10
    score = max(0, min(100, raw))
    if score >= 75:
        level = "CRITICAL"
    elif score >= 50:
        level = "HIGH"
    elif score >= 25:
        level = "MEDIUM"
    else:
        level = "LOW"
    return score, level


def prioritize_tasks(tasks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    status_weight = {"in_progress": 50, "todo": 30, "done": 0}
    scored = []
    for t in tasks:
        st = str(t.get("status", "todo")).lower()
        title = str(t.get("title", "")).lower()
        weight = status_weight.get(st, 20)
        if any(k in title for k in ("alert", "backup", "db", "h1", "h2", "h3", "security")):
            weight += 25
        scored.append((weight, dict(t, priority_score=weight)))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [item[1] for item in scored]


class ArranAIEngine:
    def __init__(self, ai_narrator: Optional[Callable[[str], str]] = None) -> None:
        self._ai_narrator = ai_narrator

    def evaluate_and_plan(self, snapshot: Dict[str, Any]) -> DecisionPlan:
        logs = snapshot.get("recent_logs") or []
        tasks = snapshot.get("tasks") or []
        subsystems = snapshot.get("subsystems") or []

        alert_logs = sum(1 for x in logs if str(x.get("status", "")).upper() == "ALERT")
        open_tasks = sum(1 for t in tasks if str(t.get("status", "")).lower() != "done")
        paused_subs = sum(1 for s in subsystems if str(s.get("status", "")).lower() == "paused")

        score, level = compute_risk_score(
            alert_logs=alert_logs,
            open_tasks=open_tasks,
            paused_subsystems=paused_subs,
            total_subsystems=max(1, len(subsystems)),
        )
        ranked_tasks = prioritize_tasks(tasks)

        actions: List[Dict[str, Any]] = []
        if alert_logs >= 2:
            actions.append({
                "action": "task.create",
                "payload": {
                    "subsystem": "GRDS",
                    "title": "[arran-ai] ตรวจสาเหตุสัญญาณ ALERT ซ้ำบน Phuket Grid",
                },
            })
        if level in {"HIGH", "CRITICAL"}:
            actions.append({
                "action": "db.backup",
                "payload": {"reason": f"auto_snapshot_{level.lower()}"},
            })

        base_summary = (
            f"Arran AI Risk={score}/100 ({level}) | "
            f"ALERT={alert_logs}, OpenTasks={open_tasks}, Paused={paused_subs}"
        )
        summary = base_summary
        if self._ai_narrator:
            try:
                narrated = self._ai_narrator(base_summary)
                if narrated:
                    summary = f"{base_summary} — {narrated.strip()}"
            except Exception:
                pass

        return DecisionPlan(
            risk_score=score,
            level=level,
            prioritized_tasks=ranked_tasks,
            recommended_actions=actions,
            summary=summary,
        )
