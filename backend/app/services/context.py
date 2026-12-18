from dataclasses import dataclass


@dataclass(frozen=True)
class RequestContext:
    ip: str = "unknown"
    user_agent: str = "unknown"
    device_id: str = ""
