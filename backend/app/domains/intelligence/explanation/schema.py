from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


Severity = Literal["INFO", "LOW", "MEDIUM", "HIGH"]
VisualizationType = Literal["bar", "line", "flow"]


class InsightMetric(BaseModel):
    label: str
    value: Any
    unit: str | None = None
    note: str | None = None


class InsightTable(BaseModel):
    title: str
    columns: list[str] = Field(default_factory=list)
    rows: list[list[Any]] = Field(default_factory=list)


class InsightVisualization(BaseModel):
    type: VisualizationType
    title: str
    labels: list[str] = Field(default_factory=list)
    values: list[float] = Field(default_factory=list)
    nodes: list[str] = Field(default_factory=list)
    note: str | None = None


class AIExplanationRead(BaseModel):
    domain: str
    title: str
    severity: Severity = "INFO"
    metrics: list[InsightMetric] = Field(default_factory=list)
    explanation: str
    recommendations: list[str] = Field(default_factory=list)
    tables: list[InsightTable] = Field(default_factory=list)
    visualizations: list[InsightVisualization] = Field(default_factory=list)
    models_used: list[str] = Field(default_factory=list)
    sources_used: list[str] = Field(default_factory=list)
    provider: str = "FALLBACK"
    raw_context: dict[str, Any] = Field(default_factory=dict)
