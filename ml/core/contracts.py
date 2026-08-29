from __future__ import annotations
from dataclasses import dataclass, asdict, field
from typing import Any

@dataclass
class ModelSignal:
    model_key: str
    available: bool
    daily_forecast: list[dict] = field(default_factory=list)
    total_forecast: float | None = None
    confidence: float = 0.0
    quality: float = 0.0
    reason: str | None = None
    algorithm: str | None = None
    metrics: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)
