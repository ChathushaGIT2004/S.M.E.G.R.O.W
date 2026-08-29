from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator


class ChartSpec(BaseModel):
    type: str = "BAR"
    title: str | None = None
    group_by: str | None = None
    metric: str | None = None


class AppearanceSpec(BaseModel):
    show_logo: bool = True
    show_business_details: bool = True
    show_generated_by: bool = True
    show_generated_date: bool = True
    show_summary: bool = True
    show_charts: bool = True
    show_detail_table: bool = True
    page_numbers: bool = True
    orientation: str = "LANDSCAPE"
    footer: str | None = None


class ReportConfiguration(BaseModel):
    report_key: str | None = None
    domain: str = "sales"
    title: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    as_of_date: date | None = None
    comparison: str = "NONE"
    fields: list[str] = Field(default_factory=list)
    filters: dict[str, Any] = Field(default_factory=dict)
    group_by: str | None = None
    metrics: list[str] = Field(default_factory=list)
    charts: list[ChartSpec] = Field(default_factory=list)
    appearance: AppearanceSpec = Field(default_factory=AppearanceSpec)
    detail_level: str = "DETAILED"
    include_ai_insight: bool = False
    max_rows: int = Field(default=500, ge=1, le=5000)

    @field_validator("domain", "comparison", "detail_level", mode="before")
    @classmethod
    def upper_or_lower(cls, value, info):
        if info.field_name == "domain":
            return str(value or "sales").lower().strip()
        return str(value or "").upper().strip()


class ReportPreviewRequest(BaseModel):
    configuration: ReportConfiguration
    template_id: int | None = None


class TemplateCreate(BaseModel):
    name: str = Field(min_length=1, max_length=180)
    description: str | None = Field(default=None, max_length=2000)
    domain: str
    configuration: dict
    is_shared: bool = False


class TemplateUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=180)
    description: str | None = Field(default=None, max_length=2000)
    configuration: dict | None = None
    is_shared: bool | None = None
    status: str | None = None


class TemplateResponse(BaseModel):
    template_id: int
    business_id: int
    created_by: int | None
    name: str
    description: str | None
    domain: str
    configuration: dict
    is_shared: bool
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class RunResponse(BaseModel):
    run_id: int
    business_id: int
    template_id: int | None
    generated_by: int | None
    report_name: str
    report_key: str
    configuration_snapshot: dict
    export_format: str
    status: str
    row_count: int
    error_message: str | None
    generated_at: datetime

    model_config = {"from_attributes": True}
