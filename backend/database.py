import sqlite3
from backend.config import DATABASE_PATH

VALID_ROLES = (
    "super_admin",
    "project_owner",
    "project_manager",
    "site_engineer",
    "finance_manager",
    "client_viewer",
)

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    full_name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'project_manager',
    email TEXT UNIQUE,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    code TEXT UNIQUE NOT NULL,
    description TEXT,
    location TEXT NOT NULL,
    client_name TEXT DEFAULT '',
    client_email TEXT DEFAULT '',
    project_manager TEXT DEFAULT '',
    planned_start_date DATE NOT NULL,
    planned_end_date DATE NOT NULL,
    actual_start_date DATE,
    actual_end_date DATE,
    budget REAL NOT NULL DEFAULT 0.0,
    status TEXT NOT NULL DEFAULT 'Planning' CHECK(status IN ('Planning', 'In Progress', 'Delayed', 'On Hold', 'Completed')),
    is_archived INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (owner_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS project_members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    project_role TEXT NOT NULL DEFAULT 'client_viewer',
    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(project_id, user_id),
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS phases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    order_index INTEGER DEFAULT 1,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL,
    phase_id INTEGER,
    title TEXT NOT NULL,
    description TEXT,
    planned_start DATE NOT NULL,
    planned_end DATE NOT NULL,
    actual_start DATE,
    actual_end DATE,
    planned_duration_days INTEGER NOT NULL DEFAULT 1,
    actual_duration_days INTEGER DEFAULT 0,
    planned_cost REAL DEFAULT 0.0,
    actual_cost REAL DEFAULT 0.0,
    progress_percent REAL DEFAULT 0.0,
    status TEXT NOT NULL DEFAULT 'Not Started' CHECK(status IN ('Not Started', 'In Progress', 'Completed', 'Delayed', 'Blocked')),
    priority TEXT NOT NULL DEFAULT 'Medium' CHECK(priority IN ('Low', 'Medium', 'High', 'Critical')),
    assigned_to_role TEXT DEFAULT 'site_engineer',
    assigned_team TEXT,
    is_milestone INTEGER DEFAULT 0,
    is_critical_path INTEGER DEFAULT 0,
    dependency_ids TEXT DEFAULT '[]',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
    FOREIGN KEY (phase_id) REFERENCES phases(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS progress_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id INTEGER NOT NULL,
    log_date DATE NOT NULL,
    reported_progress REAL NOT NULL,
    daily_notes TEXT,
    weather_delay_hours REAL DEFAULT 0.0,
    manpower_shortage INTEGER DEFAULT 0,
    material_delayed INTEGER DEFAULT 0,
    reported_by TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS resources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL,
    task_id INTEGER,
    resource_name TEXT NOT NULL,
    resource_type TEXT NOT NULL CHECK(resource_type IN ('Labor', 'Equipment', 'Specialist')),
    allocated_qty INTEGER DEFAULT 1,
    required_qty INTEGER DEFAULT 1,
    unit TEXT DEFAULT 'workers',
    status TEXT NOT NULL DEFAULT 'Adequate' CHECK(status IN ('Adequate', 'Shortage', 'Critical Shortage')),
    cost_per_day REAL DEFAULT 0.0,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
    FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS materials (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL,
    task_id INTEGER,
    material_name TEXT NOT NULL,
    supplier TEXT,
    quantity REAL DEFAULT 1.0,
    unit TEXT DEFAULT 'units',
    unit_cost REAL DEFAULT 0.0,
    required_date DATE NOT NULL,
    expected_delivery_date DATE NOT NULL,
    actual_delivery_date DATE,
    status TEXT NOT NULL DEFAULT 'Ordered' CHECK(status IN ('Ordered', 'In Transit', 'Delivered', 'Delayed', 'Critical Shortage')),
    delay_days INTEGER DEFAULT 0,
    impact_level TEXT DEFAULT 'Medium' CHECK(impact_level IN ('Low', 'Medium', 'High', 'Critical')),
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
    FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS expenses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL,
    task_id INTEGER,
    category TEXT NOT NULL CHECK(category IN ('Materials', 'Labor', 'Equipment', 'Subcontractor', 'Permits & Compliance', 'Overhead', 'Other')),
    description TEXT NOT NULL,
    vendor_name TEXT DEFAULT '',
    payment_status TEXT NOT NULL DEFAULT 'Paid' CHECK(payment_status IN ('Pending', 'Approved', 'Paid')),
    planned_amount REAL NOT NULL DEFAULT 0.0,
    actual_amount REAL NOT NULL DEFAULT 0.0,
    date_incurred DATE,
    invoice_ref TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
    FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS ai_risk_assessments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id INTEGER NOT NULL,
    assessed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    risk_level TEXT NOT NULL CHECK(risk_level IN ('Low', 'Medium', 'High')),
    risk_score REAL NOT NULL,
    rule_risk_level TEXT NOT NULL,
    delay_probability REAL NOT NULL,
    predicted_delay_days REAL DEFAULT 0.0,
    key_factors TEXT,
    recommended_actions TEXT,
    is_addressed INTEGER DEFAULT 0,
    FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS otp_verifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL,
    otp_code TEXT NOT NULL,
    purpose TEXT NOT NULL CHECK(purpose IN ('signup', 'login', 'reset_password')),
    expires_at TIMESTAMP NOT NULL,
    attempts INTEGER DEFAULT 0,
    is_verified INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS workers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id INTEGER,
    full_name TEXT NOT NULL,
    role_title TEXT NOT NULL,
    trade_category TEXT NOT NULL,
    phone TEXT,
    email TEXT,
    skills TEXT,
    availability_status TEXT DEFAULT 'Available',
    current_project_id INTEGER,
    current_task_id INTEGER,
    daily_wage REAL DEFAULT 750.0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (owner_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (current_project_id) REFERENCES projects(id) ON DELETE SET NULL,
    FOREIGN KEY (current_task_id) REFERENCES tasks(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS worker_attendance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    worker_id INTEGER NOT NULL,
    worker_name TEXT NOT NULL,
    trade_category TEXT NOT NULL,
    project_id INTEGER,
    punch_type TEXT NOT NULL DEFAULT 'CHECK-IN' CHECK(punch_type IN ('CHECK-IN', 'CHECK-OUT')),
    verification_method TEXT NOT NULL DEFAULT 'Biometric Face Scan (AI)',
    confidence_score REAL DEFAULT 98.5,
    status TEXT NOT NULL DEFAULT 'On Time' CHECK(status IN ('On Time', 'Late', 'Overtime')),
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    photo_snapshot TEXT,
    FOREIGN KEY (worker_id) REFERENCES workers(id) ON DELETE CASCADE,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS site_issues (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL,
    task_id INTEGER,
    title TEXT NOT NULL,
    description TEXT,
    severity TEXT NOT NULL DEFAULT 'Medium' CHECK(severity IN ('Low', 'Medium', 'High', 'Critical')),
    status TEXT NOT NULL DEFAULT 'Open' CHECK(status IN ('Open', 'In Progress', 'Resolved')),
    reported_by TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
    FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    file_category TEXT DEFAULT 'Blueprint',
    file_url TEXT NOT NULL,
    stored_filename TEXT,
    mime_type TEXT,
    file_size_kb INTEGER DEFAULT 0,
    uploaded_by TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    category TEXT DEFAULT 'System',
    is_read INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS vision_analyses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    task_id INTEGER,
    analysis_type TEXT NOT NULL CHECK(analysis_type IN ('image_detection', 'ppe_safety', 'material_equipment', 'progress_compare', 'video_analysis')),
    status TEXT NOT NULL DEFAULT 'completed' CHECK(status IN ('queued', 'processing', 'completed', 'failed')),
    original_filename TEXT NOT NULL,
    original_file_url TEXT NOT NULL,
    annotated_file_url TEXT,
    secondary_file_url TEXT,
    model_name TEXT NOT NULL,
    model_version TEXT NOT NULL,
    confidence_threshold REAL NOT NULL DEFAULT 0.35,
    total_objects INTEGER DEFAULT 0,
    workers_detected INTEGER DEFAULT 0,
    ppe_compliant_count INTEGER DEFAULT 0,
    ppe_missing_count INTEGER DEFAULT 0,
    ppe_uncertain_count INTEGER DEFAULT 0,
    safety_compliance_percent REAL,
    visual_change_percent REAL,
    activity_summary TEXT DEFAULT 'Insufficient Visual Evidence',
    quality_warnings TEXT DEFAULT '[]',
    human_verified INTEGER DEFAULT 0,
    verified_by TEXT,
    summary_json TEXT DEFAULT '{}',
    error_message TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS vision_detections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    analysis_id INTEGER NOT NULL,
    frame_number INTEGER DEFAULT 0,
    timestamp_sec REAL DEFAULT 0.0,
    track_id INTEGER,
    category TEXT NOT NULL,
    raw_label TEXT NOT NULL,
    confidence REAL NOT NULL,
    bbox_x1 REAL NOT NULL,
    bbox_y1 REAL NOT NULL,
    bbox_x2 REAL NOT NULL,
    bbox_y2 REAL NOT NULL,
    ppe_status TEXT DEFAULT 'N/A',
    attributes_json TEXT DEFAULT '{}',
    FOREIGN KEY (analysis_id) REFERENCES vision_analyses(id) ON DELETE CASCADE
);
"""


def get_db():
    conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db():
    conn = get_db()
    conn.executescript(SCHEMA_SQL)
    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()
    print("Database initialized successfully at", DATABASE_PATH)
