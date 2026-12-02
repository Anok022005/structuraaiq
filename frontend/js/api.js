// Structura API Client (Authenticated JWT + Production CRUD)
const API_BASE = "";

const API = {
  getToken() {
    return localStorage.getItem("structura_token") || "";
  },

  async req(endpoint, options = {}) {
    const token = API.getToken();
    const isFormData = options.body instanceof FormData;
    const headers = {
      ...(isFormData ? {} : { "Content-Type": "application/json" }),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(options.headers || {}),
    };

    try {
      const res = await fetch(`${API_BASE}${endpoint}`, {
        ...options,
        headers,
      });

      if (res.status === 401 && !endpoint.startsWith("/api/auth/login") && !endpoint.startsWith("/api/auth/register")) {
        localStorage.removeItem("structura_token");
        localStorage.removeItem("structura_user");
        if (typeof window.onSessionExpired === "function") {
          window.onSessionExpired();
        }
      }

      if (!res.ok) {
        const errorData = await res.json().catch(() => ({}));
        const msg = Array.isArray(errorData.detail)
          ? errorData.detail.map((d) => d.msg || JSON.stringify(d)).join("; ")
          : errorData.detail || `Request failed (${res.status})`;
        throw new Error(msg);
      }

      return await res.json();
    } catch (err) {
      console.error(`API Error on ${endpoint}:`, err);
      throw err;
    }
  },

  async downloadAuthenticated(endpoint, fallbackFilename) {
    const token = API.getToken();
    const res = await fetch(`${API_BASE}${endpoint}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `Download failed (${res.status})`);
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = fallbackFilename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  },

  // Auth
  login: (username, password) =>
    API.req("/api/auth/login", { method: "POST", body: JSON.stringify({ username, password }) }),
  register: (data) =>
    API.req("/api/auth/register", { method: "POST", body: JSON.stringify(data) }),
  sendOtp: (email, purpose = "signup") =>
    API.req("/api/auth/send-otp", { method: "POST", body: JSON.stringify({ email, purpose }) }),
  verifyOtp: (email, otp_code, purpose = "signup") =>
    API.req("/api/auth/verify-otp", { method: "POST", body: JSON.stringify({ email, otp_code, purpose }) }),
  registerWithOtp: (data) =>
    API.req("/api/auth/register-with-otp", { method: "POST", body: JSON.stringify(data) }),
  loginWithOtp: (email, otp_code) =>
    API.req("/api/auth/login-with-otp", { method: "POST", body: JSON.stringify({ email, otp_code }) }),
  getMe: () => API.req("/api/auth/me"),
  getUsers: () => API.req("/api/auth/users"),
  updateUserRole: (userId, role, isActive) =>
    API.req(`/api/auth/users/${userId}/role`, {
      method: "PUT",
      body: JSON.stringify({ role, is_active: isActive }),
    }),

  // Projects & Portfolio
  getDashboardSummary: () => API.req("/api/projects/dashboard/summary"),
  getProjects: (includeArchived = false) =>
    API.req(`/api/projects?include_archived=${includeArchived ? "true" : "false"}`),
  getProject: (id) => API.req(`/api/projects/${id}`),
  createProject: (data) => API.req("/api/projects", { method: "POST", body: JSON.stringify(data) }),
  updateProject: (id, data) => API.req(`/api/projects/${id}`, { method: "PUT", body: JSON.stringify(data) }),
  archiveProject: (id, archive = true) =>
    API.req(`/api/projects/${id}/archive?archive=${archive}`, { method: "POST" }),
  deleteProject: (id) => API.req(`/api/projects/${id}`, { method: "DELETE" }),
  addProjectMember: (projectId, userId, projectRole) =>
    API.req(`/api/projects/${projectId}/members`, {
      method: "POST",
      body: JSON.stringify({ user_id: userId, project_role: projectRole }),
    }),
  getProjectKPI: (id) => API.req(`/api/projects/${id}/kpi`),
  getSCurve: (id) => API.req(`/api/projects/${id}/s-curve`),

  // Tasks & CPM
  getTasks: (projectId) => API.req(`/api/tasks${projectId ? `?project_id=${projectId}` : ""}`),
  getTask: (id) => API.req(`/api/tasks/${id}`),
  createTask: (data) => API.req("/api/tasks", { method: "POST", body: JSON.stringify(data) }),
  updateTask: (id, data) => API.req(`/api/tasks/${id}`, { method: "PUT", body: JSON.stringify(data) }),
  deleteTask: (id) => API.req(`/api/tasks/${id}`, { method: "DELETE" }),
  logProgress: (taskId, data) => API.req(`/api/tasks/${taskId}/progress`, { method: "POST", body: JSON.stringify(data) }),
  getProjectProgressLogs: (projectId) => API.req(`/api/tasks/logs/project/${projectId}`),
  getCPM: (projectId) => API.req(`/api/tasks/cpm/${projectId}`),

  // Materials & Resources
  getMaterials: (projectId) => API.req(`/api/materials${projectId ? `?project_id=${projectId}` : ""}`),
  createMaterial: (data) => API.req("/api/materials", { method: "POST", body: JSON.stringify(data) }),
  updateMaterial: (id, data) => API.req(`/api/materials/${id}`, { method: "PUT", body: JSON.stringify(data) }),
  deleteMaterial: (id) => API.req(`/api/materials/${id}`, { method: "DELETE" }),
  getResources: (projectId) => API.req(`/api/resources${projectId ? `?project_id=${projectId}` : ""}`),
  createResource: (data) => API.req("/api/resources", { method: "POST", body: JSON.stringify(data) }),
  deleteResource: (id) => API.req(`/api/resources/${id}`, { method: "DELETE" }),

  // Expenses
  getExpenses: (projectId) => API.req(`/api/expenses${projectId ? `?project_id=${projectId}` : ""}`),
  getExpenseSummary: (projectId) => API.req(`/api/expenses/summary?project_id=${projectId}`),
  createExpense: (data) => API.req("/api/expenses", { method: "POST", body: JSON.stringify(data) }),
  updateExpense: (id, data) => API.req(`/api/expenses/${id}`, { method: "PUT", body: JSON.stringify(data) }),
  deleteExpense: (id) => API.req(`/api/expenses/${id}`, { method: "DELETE" }),

  // Team & Biometrics
  getTeamWorkers: (trade) => API.req(`/api/team${trade ? `?trade=${trade}` : ""}`),
  createWorker: (data) => API.req("/api/team", { method: "POST", body: JSON.stringify(data) }),
  deleteWorker: (id) => API.req(`/api/team/${id}`, { method: "DELETE" }),
  getAttendance: () => API.req("/api/team/attendance"),
  recordFaceAttendance: (data) => API.req("/api/team/attendance/scan", { method: "POST", body: JSON.stringify(data) }),

  // Notifications
  getNotifications: () => API.req("/api/notifications"),
  markAllNotificationsRead: () => API.req("/api/notifications/mark-all-read", { method: "POST" }),
  markNotificationRead: (id) => API.req(`/api/notifications/${id}/read`, { method: "POST" }),

  // Site Issues & Documents
  getIssues: (projectId) => API.req(`/api/issues${projectId ? `?project_id=${projectId}` : ""}`),
  createIssue: (data) => API.req("/api/issues", { method: "POST", body: JSON.stringify(data) }),
  updateIssueStatus: (id, status) => API.req(`/api/issues/${id}/status?status=${encodeURIComponent(status)}`, { method: "PUT" }),
  deleteIssue: (id) => API.req(`/api/issues/${id}`, { method: "DELETE" }),
  getDocuments: (projectId) => API.req(`/api/documents${projectId ? `?project_id=${projectId}` : ""}`),
  uploadDocument: (formData) => API.req("/api/documents/upload", { method: "POST", body: formData }),
  createDocument: (data) => API.req("/api/documents", { method: "POST", body: JSON.stringify(data) }),
  deleteDocument: (id) => API.req(`/api/documents/${id}`, { method: "DELETE" }),

  // AI & Research
  analyzeTask: (taskId) => API.req(`/api/ai/analyze-task/${taskId}`, { method: "POST" }),
  analyzeProject: (projectId) => API.req(`/api/ai/analyze-project/${projectId}`, { method: "POST" }),
  getPriorityList: (projectId) => API.req(`/api/ai/priority-list/${projectId}`),
  runWhatIf: (projectId, taskId, additionalDelayDays) =>
    API.req("/api/ai/what-if", {
      method: "POST",
      body: JSON.stringify({ project_id: projectId, task_id: taskId, additional_delay_days: additionalDelayDays }),
    }),
  getBaselineComparison: () => API.req("/api/evaluation/baseline-comparison"),
  getFeatureImportance: () => API.req("/api/evaluation/feature-importance"),
  getConfusionMatrices: () => API.req("/api/evaluation/confusion-matrices"),

  // Reports
  getSummaryReport: (projectId) => API.req(`/api/reports/summary/${projectId}`),
  downloadTasksCSV: (projectId) => API.downloadAuthenticated(`/api/reports/csv/tasks?project_id=${projectId}`, `structura_project_${projectId}_tasks.csv`),
  downloadExpensesCSV: (projectId) => API.downloadAuthenticated(`/api/reports/csv/expenses?project_id=${projectId}`, `structura_project_${projectId}_financials.csv`),
  downloadPDFReport: (projectId) => API.downloadAuthenticated(`/api/reports/pdf/${projectId}`, `structura_project_${projectId}_audit.pdf`),

  // Structura AI Vision
  analyzeVisionImage: (formData) => API.req("/api/vision/images/analyze", { method: "POST", body: formData }),
  analyzeVisionVideo: (formData) => API.req("/api/vision/videos/analyze", { method: "POST", body: formData }),
  compareVisionProgress: (formData) => API.req("/api/vision/progress/compare", { method: "POST", body: formData }),
  getVisionAnalyses: (params = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== null && v !== undefined && v !== "") qs.append(k, v);
    });
    return API.req(`/api/vision/analyses${qs.toString() ? `?${qs.toString()}` : ""}`);
  },
  getVisionAnalysisDetail: (id) => API.req(`/api/vision/analyses/${id}`),
  verifyVisionAnalysis: (id) => API.req(`/api/vision/analyses/${id}/verify`, { method: "POST" }),
  retryVisionAnalysis: (id) => API.req(`/api/vision/analyses/${id}/retry`, { method: "POST" }),
  getVisionProjectAnalytics: (projectId) => API.req(`/api/vision/projects/${projectId}/analytics`),
  deleteVisionAnalysis: (id) => API.req(`/api/vision/analyses/${id}`, { method: "DELETE" }),
  async fetchProtectedImageUrl(endpoint) {
    const token = API.getToken();
    const res = await fetch(`${API_BASE}${endpoint}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) return "";
    const blob = await res.blob();
    return URL.createObjectURL(blob);
  },
};
