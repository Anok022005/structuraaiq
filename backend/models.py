from datetime import datetime, date
from sqlalchemy import (
    Column, Integer, String, Float, Boolean, Date, DateTime, Text, ForeignKey, create_engine
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker
from backend.config import DATABASE_PATH

Base = declarative_base()

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    full_name = Column(String(100), nullable=False)
    role = Column(String(30), nullable=False) # project_manager, site_supervisor, contractor, admin
    email = Column(String(100), nullable=True)
    phone = Column(String(30), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

class Project(Base):
    __tablename__ = "projects"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=False)
    code = Column(String(50), unique=True, nullable=False, index=True)
    description = Column(Text, nullable=True)
    location = Column(String(150), nullable=False)
    client = Column(String(100), default="State Infrastructure Board")
    planned_start_date = Column(Date, nullable=False)
    planned_end_date = Column(Date, nullable=False)
    actual_start_date = Column(Date, nullable=True)
    actual_end_date = Column(Date, nullable=True)
    budget = Column(Float, default=0.0)
    status = Column(String(30), default="In Progress") # Planning, In Progress, Delayed, On Hold, Completed
    manager_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    phases = relationship("Phase", back_populates="project", cascade="all, delete-orphan")
    tasks = relationship("Task", back_populates="project", cascade="all, delete-orphan")
    materials = relationship("Material", back_populates="project", cascade="all, delete-orphan")
    expenses = relationship("Expense", back_populates="project", cascade="all, delete-orphan")

class Phase(Base):
    __tablename__ = "phases"
    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    name = Column(String(100), nullable=False)
    order_index = Column(Integer, default=1)

    project = relationship("Project", back_populates="phases")
    tasks = relationship("Task", back_populates="phase")

class Task(Base):
    __tablename__ = "tasks"
    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    phase_id = Column(Integer, ForeignKey("phases.id"), nullable=True)
    title = Column(String(150), nullable=False)
    description = Column(Text, nullable=True)
    planned_start = Column(Date, nullable=False)
    planned_end = Column(Date, nullable=False)
    actual_start = Column(Date, nullable=True)
    actual_end = Column(Date, nullable=True)
    planned_duration_days = Column(Integer, default=1)
    actual_duration_days = Column(Integer, default=0)
    planned_cost = Column(Float, default=0.0)
    actual_cost = Column(Float, default=0.0)
    progress_percent = Column(Float, default=0.0)
    status = Column(String(30), default="Not Started") # Not Started, In Progress, Blocked, Completed, Delayed
    priority = Column(String(20), default="Medium") # Low, Medium, High, Critical
    assigned_to_role = Column(String(30), default="contractor")
    assigned_team = Column(String(100), nullable=True)
    is_milestone = Column(Integer, default=0)
    is_critical_path = Column(Integer, default=0)
    dependency_ids = Column(Text, default="[]") # JSON string of IDs
    created_at = Column(DateTime, default=datetime.utcnow)

    project = relationship("Project", back_populates="tasks")
    phase = relationship("Phase", back_populates="tasks")
    progress_updates = relationship("ProgressUpdate", back_populates="task", cascade="all, delete-orphan")
    risk_assessments = relationship("RiskAssessment", back_populates="task", cascade="all, delete-orphan")

class ProgressUpdate(Base):
    __tablename__ = "progress_updates"
    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    task_id = Column(Integer, ForeignKey("tasks.id"), nullable=False)
    update_date = Column(Date, nullable=False)
    previous_progress = Column(Float, default=0.0)
    new_progress = Column(Float, nullable=False)
    work_completed = Column(Text, nullable=True)
    work_remaining = Column(Text, nullable=True)
    labor_count = Column(Integer, default=0)
    materials_used = Column(Text, nullable=True)
    problems_encountered = Column(Text, nullable=True)
    weather_delay_hours = Column(Float, default=0.0)
    photo_url = Column(String(255), nullable=True)
    submitted_by = Column(String(100), nullable=True)
    approved_by = Column(String(100), nullable=True)
    status = Column(String(20), default="Approved") # Pending, Approved, Rejected
    created_at = Column(DateTime, default=datetime.utcnow)

    task = relationship("Task", back_populates="progress_updates")

class Worker(Base):
    __tablename__ = "workers"
    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(100), nullable=False)
    role_title = Column(String(100), nullable=False)
    trade_category = Column(String(50), nullable=False) # Masons, Steel Barbenders, Electricians, Plumbers, Heavy Equipment Operators, General Labor
    phone = Column(String(30), nullable=True)
    email = Column(String(100), nullable=True)
    skills = Column(String(200), nullable=True)
    availability_status = Column(String(30), default="Available") # Available, Assigned, On Leave
    current_project_id = Column(Integer, ForeignKey("projects.id"), nullable=True)
    current_task_id = Column(Integer, ForeignKey("tasks.id"), nullable=True)
    daily_wage = Column(Float, default=750.0)

class Material(Base):
    __tablename__ = "materials"
    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    task_id = Column(Integer, ForeignKey("tasks.id"), nullable=True)
    material_name = Column(String(150), nullable=False)
    category = Column(String(50), default="Structural") # Structural, Finishing, MEP, Aggregates
    unit = Column(String(30), default="units")
    required_qty = Column(Float, default=1.0)
    available_qty = Column(Float, default=1.0)
    used_qty = Column(Float, default=0.0)
    reorder_threshold = Column(Float, default=0.0)
    supplier_name = Column(String(150), nullable=True)
    purchase_order_ref = Column(String(50), nullable=True)
    expected_delivery_date = Column(Date, nullable=False)
    actual_delivery_date = Column(Date, nullable=True)
    unit_cost = Column(Float, default=0.0)
    status = Column(String(30), default="Ordered") # Ordered, In Transit, Delivered, Delayed, Critical Shortage
    delay_days = Column(Integer, default=0)
    impact_level = Column(String(20), default="Medium")

    project = relationship("Project", back_populates="materials")

class InventoryTransaction(Base):
    __tablename__ = "inventory_transactions"
    id = Column(Integer, primary_key=True, index=True)
    material_id = Column(Integer, ForeignKey("materials.id"), nullable=False)
    transaction_type = Column(String(20), nullable=False) # Purchase, Usage, Return
    quantity = Column(Float, nullable=False)
    date_recorded = Column(Date, nullable=False)
    notes = Column(String(200), nullable=True)
    recorded_by = Column(String(100), nullable=True)

class Expense(Base):
    __tablename__ = "expenses"
    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    task_id = Column(Integer, ForeignKey("tasks.id"), nullable=True)
    category = Column(String(50), nullable=False) # Materials, Labor, Equipment, Subcontractor, Permits & Compliance, Overhead
    description = Column(String(200), nullable=False)
    planned_amount = Column(Float, default=0.0)
    actual_amount = Column(Float, default=0.0)
    date_incurred = Column(Date, nullable=True)
    invoice_ref = Column(String(50), nullable=True)
    approval_status = Column(String(20), default="Approved") # Pending, Approved, Rejected

    project = relationship("Project", back_populates="expenses")

class RiskAssessment(Base):
    __tablename__ = "risk_assessments"
    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("tasks.id"), nullable=False)
    assessed_at = Column(DateTime, default=datetime.utcnow)
    risk_level = Column(String(20), nullable=False) # Low, Medium, High
    risk_score = Column(Float, nullable=False) # 0 to 100
    rule_risk_level = Column(String(20), nullable=False)
    delay_probability = Column(Float, nullable=False)
    predicted_delay_days = Column(Float, default=0.0)
    key_factors = Column(Text, nullable=True) # JSON list
    recommended_actions = Column(Text, nullable=True) # JSON list
    model_version = Column(String(50), default="v1.0-RandomForest")
    is_addressed = Column(Integer, default=0)

    task = relationship("Task", back_populates="risk_assessments")

class Notification(Base):
    __tablename__ = "notifications"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    title = Column(String(150), nullable=False)
    message = Column(Text, nullable=False)
    category = Column(String(30), default="Risk") # Risk, Schedule, Material, Budget, System
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

class SiteIssue(Base):
    __tablename__ = "site_issues"
    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    task_id = Column(Integer, ForeignKey("tasks.id"), nullable=True)
    title = Column(String(150), nullable=False)
    description = Column(Text, nullable=True)
    severity = Column(String(20), default="Medium") # Low, Medium, High, Critical
    status = Column(String(20), default="Open") # Open, In Progress, Resolved
    reported_by = Column(String(100), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

class Document(Base):
    __tablename__ = "documents"
    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    title = Column(String(150), nullable=False)
    file_category = Column(String(50), default="Blueprint") # Blueprint, Safety Inspection, Permit, Contract
    file_url = Column(String(255), nullable=False)
    file_size_kb = Column(Integer, default=512)
    uploaded_by = Column(String(100), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

# Engine & Session
DB_URL = f"sqlite:///{DATABASE_PATH}"
engine = create_engine(DB_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def init_orm_db():
    Base.metadata.create_all(bind=engine)
