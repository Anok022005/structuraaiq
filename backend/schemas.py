from pydantic import BaseModel, Field
from typing import Optional, List


# Auth
class LoginRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=100)
    password: str = Field(..., min_length=1)


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100)
    username: str = Field(..., min_length=3, max_length=50)
    email: str = Field(..., min_length=5, max_length=120)
    password: str = Field(..., min_length=6, max_length=128)
    role: str = "project_manager"


class SendOtpRequest(BaseModel):
    email: str
    purpose: str = "signup"


class VerifyOtpRequest(BaseModel):
    email: str
    otp_code: str
    purpose: str = "signup"


class RegisterWithOtpRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100)
    username: str = Field(..., min_length=3, max_length=50)
    email: str = Field(..., min_length=5, max_length=120)
    password: str = Field(..., min_length=6, max_length=128)
    role: str = "project_manager"
    otp_code: str = Field(..., min_length=4, max_length=10)


class LoginWithOtpRequest(BaseModel):
    email: str
    otp_code: str


class RoleUpdateRequest(BaseModel):
    role: str
    is_active: Optional[int] = None


class UserResponse(BaseModel):
    id: int
    username: str
    full_name: str
    role: str
    email: Optional[str] = None


# Project
class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    code: str = Field(..., min_length=2, max_length=50)
    description: Optional[str] = None
    location: str = Field(..., min_length=2, max_length=150)
    client_name: Optional[str] = ""
    client_email: Optional[str] = ""
    project_manager: Optional[str] = ""
    planned_start_date: str
    planned_end_date: str
    budget: float = Field(default=0.0, ge=0.0)
    status: str = "Planning"


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    location: Optional[str] = None
    client_name: Optional[str] = None
    client_email: Optional[str] = None
    project_manager: Optional[str] = None
    planned_start_date: Optional[str] = None
    planned_end_date: Optional[str] = None
    actual_start_date: Optional[str] = None
    actual_end_date: Optional[str] = None
    budget: Optional[float] = Field(default=None, ge=0.0)
    status: Optional[str] = None
    is_archived: Optional[int] = None


class ProjectMemberAdd(BaseModel):
    user_id: int
    project_role: str = "site_engineer"


# Task
class TaskCreate(BaseModel):
    project_id: int
    phase_id: Optional[int] = None
    title: str = Field(..., min_length=2, max_length=150)
    description: Optional[str] = None
    planned_start: str
    planned_end: str
    planned_duration_days: int = Field(default=1, ge=1)
    planned_cost: float = Field(default=0.0, ge=0.0)
    priority: str = "Medium"
    assigned_to_role: str = "site_engineer"
    assigned_team: Optional[str] = None
    is_milestone: int = 0
    is_critical_path: int = 0
    dependency_ids: List[int] = []


class TaskUpdate(BaseModel):
    phase_id: Optional[int] = None
    title: Optional[str] = None
    description: Optional[str] = None
    planned_start: Optional[str] = None
    planned_end: Optional[str] = None
    actual_start: Optional[str] = None
    actual_end: Optional[str] = None
    planned_duration_days: Optional[int] = Field(default=None, ge=1)
    planned_cost: Optional[float] = Field(default=None, ge=0.0)
    actual_cost: Optional[float] = Field(default=None, ge=0.0)
    progress_percent: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    status: Optional[str] = None
    priority: Optional[str] = None
    assigned_team: Optional[str] = None
    is_milestone: Optional[int] = None
    is_critical_path: Optional[int] = None
    dependency_ids: Optional[List[int]] = None


class ProgressLogCreate(BaseModel):
    task_id: Optional[int] = None
    log_date: str
    reported_progress: float = Field(..., ge=0.0, le=100.0)
    daily_notes: Optional[str] = None
    weather_delay_hours: float = Field(default=0.0, ge=0.0)
    manpower_shortage: int = 0
    material_delayed: int = 0
    reported_by: Optional[str] = None


class MaterialCreate(BaseModel):
    project_id: int
    task_id: Optional[int] = None
    material_name: str = Field(..., min_length=2, max_length=150)
    supplier: Optional[str] = None
    quantity: float = Field(default=1.0, ge=0.0)
    unit: str = "units"
    unit_cost: float = Field(default=0.0, ge=0.0)
    required_date: str
    expected_delivery_date: str
    actual_delivery_date: Optional[str] = None
    status: str = "Ordered"
    delay_days: int = Field(default=0, ge=0)
    impact_level: str = "Medium"


class MaterialUpdate(BaseModel):
    material_name: Optional[str] = None
    supplier: Optional[str] = None
    status: Optional[str] = None
    delay_days: Optional[int] = Field(default=None, ge=0)
    expected_delivery_date: Optional[str] = None
    actual_delivery_date: Optional[str] = None
    quantity: Optional[float] = Field(default=None, ge=0.0)
    unit_cost: Optional[float] = Field(default=None, ge=0.0)
    impact_level: Optional[str] = None


class ResourceCreate(BaseModel):
    project_id: int
    task_id: Optional[int] = None
    resource_name: str = Field(..., min_length=2, max_length=150)
    resource_type: str = "Labor"
    allocated_qty: int = Field(default=1, ge=0)
    required_qty: int = Field(default=1, ge=1)
    unit: str = "workers"
    status: str = "Adequate"
    cost_per_day: float = Field(default=0.0, ge=0.0)


class ExpenseCreate(BaseModel):
    project_id: int
    task_id: Optional[int] = None
    category: str
    description: str = Field(..., min_length=2, max_length=250)
    vendor_name: Optional[str] = ""
    payment_status: str = "Paid"
    planned_amount: float = Field(default=0.0, ge=0.0)
    actual_amount: float = Field(default=0.0, ge=0.0)
    date_incurred: Optional[str] = None
    invoice_ref: Optional[str] = None


class ExpenseUpdate(BaseModel):
    category: Optional[str] = None
    description: Optional[str] = None
    vendor_name: Optional[str] = None
    payment_status: Optional[str] = None
    planned_amount: Optional[float] = Field(default=None, ge=0.0)
    actual_amount: Optional[float] = Field(default=None, ge=0.0)
    date_incurred: Optional[str] = None
    invoice_ref: Optional[str] = None


class WhatIfRequest(BaseModel):
    project_id: int
    task_id: int
    additional_delay_days: int = Field(default=5, ge=1, le=180)
