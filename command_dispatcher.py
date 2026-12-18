from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional


@dataclass
class CommandResult:
    ok: bool
    action: str
    message: str
    data: Optional[Dict[str, Any]] = None


class CommandDispatcher:
    def __init__(self) -> None:
        self._handlers: Dict[str, Callable[[Dict[str, Any]], CommandResult]] = {}

    def register(self, action: str, handler: Callable[[Dict[str, Any]], CommandResult]) -> None:
        self._handlers[action.strip()] = handler

    def supported_actions(self) -> list[str]:
        return sorted(self._handlers.keys())

    def dispatch(self, action: str, payload: Optional[Dict[str, Any]] = None) -> CommandResult:
        key = (action or "").strip()
        handler = self._handlers.get(key)
        if not handler:
            return CommandResult(ok=False, action=key, message=f"ไม่รองรับคำสั่ง: {key}")
        try:
            return handler(payload or {})
        except Exception as exc:
            return CommandResult(ok=False, action=key, message=f"สั่งงานล้มเหลว: {exc}")
