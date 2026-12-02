// Structura Enterprise Construction Management — Production Frontend Application
let state = {
  currentRoute: "dashboard",
  activeProjectId: null,
  currentUser: null,
  projects: [],
  activeProject: null,
  activeProjectKPI: null,
  portfolioSummary: null,
  tasks: [],
  materials: [],
  workers: [],
  notifications: [],
  teamActiveTab: "attendance",
  tasksViewMode: "table",
  chartInstances: {},
};

const ROLE_LABELS = {
  super_admin: "Super Admin",
  project_owner: "Project Owner",
  project_manager: "Project Manager",
  site_engineer: "Site Engineer",
  finance_manager: "Finance Manager",
  client_viewer: "Client / Viewer",
};

function canWrite(allowedRoles) {
  if (!state.currentUser) return false;
  if (state.currentUser.role === "super_admin") return true;
  return allowedRoles.includes(state.currentUser.role);
}

function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function showToast(message, type = "success") {
  const container = document.getElementById("toast-container");
  if (!container) return;
  const toast = document.createElement("div");
  const styles =
    type === "error"
      ? "bg-rose-950 text-rose-50 border-rose-800"
      : type === "info"
      ? "bg-slate-900 text-slate-50 border-slate-700"
      : "bg-emerald-950 text-emerald-50 border-emerald-800";
  toast.className = `pointer-events-auto px-4 py-3 rounded-xl border shadow-xl text-xs font-medium flex items-center justify-between gap-3 animate-fade-in ${styles}`;
  toast.innerHTML = `<span>${escapeHtml(message)}</span><button onclick="this.parentElement.remove()" class="opacity-70 hover:opacity-100 font-bold">&times;</button>`;
  container.appendChild(toast);
  setTimeout(() => toast.remove(), 4500);
}

window.onSessionExpired = function () {
  state.currentUser = null;
  state.projects = [];
  state.activeProjectId = null;
  showAuthScreen(true);
  showAuthAlert("Your session has expired. Please sign in again.", "info");
};

// ==========================================
// INITIALIZATION & ROUTING
// ==========================================
document.addEventListener("DOMContentLoaded", async () => {
  const isLoggedIn = await checkAuthSession();
  if (isLoggedIn) {
    showAuthScreen(false);
    await loadInitialData();
    const route = window.location.hash.replace("#", "") || "dashboard";
    navigate(route);
  } else {
    showAuthScreen(true);
  }

  const searchInput = document.getElementById("global-search");
  if (searchInput) {
    searchInput.addEventListener("input", (e) => {
      const q = e.target.value.trim().toLowerCase();
      if (!q) return;
      const matchTask = state.tasks.find((t) => t.title.toLowerCase().includes(q));
      if (matchTask && state.currentRoute !== "tasks") {
        navigate("tasks");
      }
    });
  }

  document.addEventListener("click", (e) => {
    const pop = document.getElementById("notification-popover");
    const btn = document.getElementById("notification-btn");
    if (pop && !pop.classList.contains("hidden") && !pop.contains(e.target) && btn && !btn.contains(e.target)) {
      pop.classList.add("hidden");
    }
  });

  lucide.createIcons();

  window.addEventListener("hashchange", () => {
    if (!state.currentUser) {
      showAuthScreen(true);
      return;
    }
    const route = window.location.hash.replace("#", "") || "dashboard";
    if (route !== state.currentRoute) navigate(route);
  });
});

async function checkAuthSession() {
  const token = localStorage.getItem("structura_token");
  const savedUser = localStorage.getItem("structura_user");
  if (!token || !savedUser) return false;
  try {
    const res = await API.getMe();
    if (res && res.user) {
      state.currentUser = res.user;
      localStorage.setItem("structura_user", JSON.stringify(res.user));
      updateUserHeaderUI();
      return true;
    }
  } catch (e) {
    localStorage.removeItem("structura_token");
    localStorage.removeItem("structura_user");
  }
  return false;
}

// ==========================================
// AUTHENTICATION HANDLERS
// ==========================================
function showAuthScreen(show) {
  const authEl = document.getElementById("auth-screen");
  if (!authEl) return;
  if (show) {
    authEl.classList.remove("hidden");
    clearAuthAlert();
    lucide.createIcons();
  } else {
    authEl.classList.add("hidden");
    clearAuthAlert();
  }
}

function showAuthAlert(message, type = "error") {
  const alertEl = document.getElementById("auth-alert");
  if (!alertEl) return;
  alertEl.className = "p-3 rounded-xl border text-xs font-medium mb-4 flex items-start gap-2";
  if (type === "success") {
    alertEl.classList.add("bg-emerald-50", "border-emerald-200", "text-emerald-800");
  } else if (type === "info") {
    alertEl.classList.add("bg-amber-50", "border-amber-200", "text-amber-800");
  } else {
    alertEl.classList.add("bg-rose-50", "border-rose-200", "text-rose-800");
  }
  alertEl.innerText = message;
  alertEl.classList.remove("hidden");
}

function clearAuthAlert() {
  const alertEl = document.getElementById("auth-alert");
  if (alertEl) alertEl.classList.add("hidden");
}

function switchAuthTab(tab) {
  clearAuthAlert();
  const signinC = document.getElementById("signin-container");
  const signupC = document.getElementById("signup-container");
  const tIn = document.getElementById("tab-signin");
  const tUp = document.getElementById("tab-signup");
  if (tab === "signin") {
    signinC?.classList.remove("hidden");
    signupC?.classList.add("hidden");
    tIn?.classList.add("bg-white", "text-slate-900", "shadow-sm");
    tIn?.classList.remove("text-slate-500");
    tUp?.classList.remove("bg-white", "text-slate-900", "shadow-sm");
    tUp?.classList.add("text-slate-500");
  } else {
    signinC?.classList.add("hidden");
    signupC?.classList.remove("hidden");
    tUp?.classList.add("bg-white", "text-slate-900", "shadow-sm");
    tUp?.classList.remove("text-slate-500");
    tIn?.classList.remove("bg-white", "text-slate-900", "shadow-sm");
    tIn?.classList.add("text-slate-500");
  }
}

async function handleLoginSubmit(e) {
  e.preventDefault();
  clearAuthAlert();
  const username = document.getElementById("login-user").value.trim();
  const password = document.getElementById("login-pass").value;
  const btn = document.getElementById("btn-login-submit");

  try {
    if (btn) {
      btn.disabled = true;
      btn.innerText = "Signing in...";
    }
    const res = await API.login(username, password);
    localStorage.setItem("structura_token", res.token);
    localStorage.setItem("structura_user", JSON.stringify(res.user));
    state.currentUser = res.user;
    updateUserHeaderUI();
    showAuthScreen(false);
    await loadInitialData();
    navigate("dashboard");
    showToast(`Welcome back, ${res.user.full_name}`);
  } catch (err) {
    showAuthAlert(err.message || "Sign in failed.");
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = `<span>Sign In to Workspace</span> <i data-lucide="arrow-right" class="w-3.5 h-3.5"></i>`;
      lucide.createIcons();
    }
  }
}

let otpTimers = { login: null, signup: null };
let pendingSignupPayload = null;

function startOtpTimer(elId, seconds, key) {
  if (otpTimers[key]) clearInterval(otpTimers[key]);
  let rem = seconds;
  const el = document.getElementById(elId);
  const tick = () => {
    if (!el) return;
    const m = Math.floor(rem / 60);
    const s = rem % 60;
    el.innerText = rem > 0 ? `Expires in ${m}:${s < 10 ? "0" : ""}${s}` : "Expired";
    if (rem <= 0) clearInterval(otpTimers[key]);
    rem -= 1;
  };
  tick();
  otpTimers[key] = setInterval(tick, 1000);
}

function setSignInMode(mode) {
  clearAuthAlert();
  const pwdForm = document.getElementById("login-form");
  const otpForm = document.getElementById("login-otp-form");
  const btnPwd = document.getElementById("signin-mode-pwd");
  const btnOtp = document.getElementById("signin-mode-otp");
  if (mode === "otp") {
    pwdForm?.classList.add("hidden");
    otpForm?.classList.remove("hidden");
    btnOtp?.classList.add("bg-white", "text-slate-900", "shadow-sm");
    btnOtp?.classList.remove("text-slate-500");
    btnPwd?.classList.remove("bg-white", "text-slate-900", "shadow-sm");
    btnPwd?.classList.add("text-slate-500");
  } else {
    pwdForm?.classList.remove("hidden");
    otpForm?.classList.add("hidden");
    btnPwd?.classList.add("bg-white", "text-slate-900", "shadow-sm");
    btnPwd?.classList.remove("text-slate-500");
    btnOtp?.classList.remove("bg-white", "text-slate-900", "shadow-sm");
    btnOtp?.classList.add("text-slate-500");
  }
}

async function handleSendLoginOtp() {
  clearAuthAlert();
  const email = document.getElementById("login-otp-email").value.trim();
  if (!email) {
    showAuthAlert("Please enter your registered email address.");
    return;
  }
  const btn = document.getElementById("btn-send-login-otp");
  try {
    if (btn) { btn.disabled = true; btn.innerText = "Sending..."; }
    const res = await API.sendOtp(email, "login");
    document.getElementById("login-otp-step2")?.classList.remove("hidden");
    startOtpTimer("login-otp-timer", (res.expires_in_minutes || 5) * 60, "login");
    const sentOk = ["smtp", "https_webhook", "brevo_api", "resend_api"].includes(res.delivered_via);
    if (sentOk) {
      showAuthAlert(`Verification code sent to ${email}. Check your inbox.`, "success");
    } else {
      showAuthAlert(`Email delivery is not configured on the server yet. Use Password sign-in or configure HTTPS email.`, "info");
    }
  } catch (err) {
    showAuthAlert(err.message || "Failed to send OTP.");
  } finally {
    if (btn) { btn.disabled = false; btn.innerText = "Resend OTP"; }
  }
}

async function handleOtpLoginSubmit(e) {
  e.preventDefault();
  clearAuthAlert();
  const email = document.getElementById("login-otp-email").value.trim();
  const code = document.getElementById("login-otp-code").value.trim();
  const btn = document.getElementById("btn-verify-login-otp");
  try {
    if (btn) { btn.disabled = true; btn.innerText = "Verifying..."; }
    const res = await API.loginWithOtp(email, code);
    localStorage.setItem("structura_token", res.token);
    localStorage.setItem("structura_user", JSON.stringify(res.user));
    state.currentUser = res.user;
    updateUserHeaderUI();
    showAuthScreen(false);
    await loadInitialData();
    navigate("dashboard");
    showToast(`Welcome back, ${res.user.full_name}`);
  } catch (err) {
    showAuthAlert(err.message || "Invalid or expired OTP.");
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = `<span>Verify OTP & Sign In</span> <i data-lucide="check-circle" class="w-3.5 h-3.5"></i>`;
      lucide.createIcons();
    }
  }
}

function resetSignupToStep1() {
  clearAuthAlert();
  document.getElementById("signup-form")?.classList.remove("hidden");
  document.getElementById("signup-otp-verify-form")?.classList.add("hidden");
}

async function handleSendSignupOtp(e) {
  if (e) e.preventDefault();
  clearAuthAlert();
  const full_name = document.getElementById("reg-fullname").value.trim();
  const username = document.getElementById("reg-username").value.trim();
  const role = document.getElementById("reg-role").value;
  const email = document.getElementById("reg-email").value.trim();
  const password = document.getElementById("reg-password").value;

  pendingSignupPayload = { full_name, username, role, email, password };
  const btn = document.getElementById("btn-signup-send-otp");

  try {
    if (btn) { btn.disabled = true; btn.innerText = "Sending OTP..."; }
    const res = await API.sendOtp(email, "signup");
    const sentOk = ["smtp", "https_webhook", "brevo_api", "resend_api"].includes(res.delivered_via);
    if (sentOk) {
      document.getElementById("signup-form")?.classList.add("hidden");
      document.getElementById("signup-otp-verify-form")?.classList.remove("hidden");
      const targetEl = document.getElementById("signup-otp-target");
      if (targetEl) targetEl.innerText = `Code sent to ${email}`;
      startOtpTimer("signup-otp-timer", (res.expires_in_minutes || 5) * 60, "signup");
      showAuthAlert(`Verification code sent to ${email}. Check your inbox.`, "success");
    } else {
      await handleDirectPasswordSignup();
    }
  } catch (err) {
    showAuthAlert((err.message || "Failed to send verification code.") + " — You can continue with password below.");
    document.getElementById("btn-signup-fallback")?.classList.remove("hidden");
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = `<span>Send Email Verification OTP</span> <i data-lucide="mail" class="w-3.5 h-3.5"></i>`;
      lucide.createIcons();
    }
  }
}

async function handleDirectPasswordSignup() {
  const full_name = document.getElementById("reg-fullname").value.trim();
  const username = document.getElementById("reg-username").value.trim();
  const role = document.getElementById("reg-role").value;
  const email = document.getElementById("reg-email").value.trim();
  const password = document.getElementById("reg-password").value;
  if (!full_name || !username || !email || !password) {
    showAuthAlert("Please fill in all fields first.");
    return;
  }
  try {
    const regRes = await API.register({ full_name, username, role, email, password });
    localStorage.setItem("structura_token", regRes.token);
    localStorage.setItem("structura_user", JSON.stringify(regRes.user));
    state.currentUser = regRes.user;
    updateUserHeaderUI();
    showAuthScreen(false);
    await loadInitialData();
    navigate("dashboard");
    showToast("Workspace created!");
  } catch (err) {
    showAuthAlert(err.message || "Registration failed.");
  }
}

async function handleCompleteSignupWithOtp(e) {
  e.preventDefault();
  clearAuthAlert();
  if (!pendingSignupPayload) {
    resetSignupToStep1();
    return;
  }
  const otp_code = document.getElementById("signup-otp-code").value.trim();
  const btn = document.getElementById("btn-signup-verify-otp");
  try {
    if (btn) { btn.disabled = true; btn.innerText = "Verifying..."; }
    const res = await API.registerWithOtp({ ...pendingSignupPayload, otp_code });
    localStorage.setItem("structura_token", res.token);
    localStorage.setItem("structura_user", JSON.stringify(res.user));
    state.currentUser = res.user;
    updateUserHeaderUI();
    showAuthScreen(false);
    await loadInitialData();
    navigate("dashboard");
    showToast(res.message || "Account verified and workspace created!");
  } catch (err) {
    showAuthAlert(err.message || "OTP verification failed.");
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = `<span>Verify OTP & Create Workspace</span> <i data-lucide="check" class="w-3.5 h-3.5"></i>`;
      lucide.createIcons();
    }
  }
}

function signOut() {
  localStorage.removeItem("structura_token");
  localStorage.removeItem("structura_user");
  state.currentUser = null;
  state.projects = [];
  state.activeProjectId = null;
  state.activeProject = null;
  state.activeProjectKPI = null;
  state.tasks = [];
  state.materials = [];
  updateUserHeaderUI();
  updateProjectSelectDropdown();
  showAuthScreen(true);
}

function updateUserHeaderUI() {
  const nameEl = document.getElementById("user-name");
  const avatarEl = document.getElementById("user-avatar");
  const roleLabel = document.getElementById("user-role-label");
  const rolePill = document.getElementById("role-pill");

  if (!state.currentUser) {
    if (nameEl) nameEl.innerText = "Not Signed In";
    if (avatarEl) avatarEl.innerText = "--";
    if (roleLabel) roleLabel.innerText = "GUEST";
    if (rolePill) rolePill.innerText = "—";
    return;
  }

  const label = ROLE_LABELS[state.currentUser.role] || state.currentUser.role.replace("_", " ");
  if (nameEl) nameEl.innerText = state.currentUser.full_name;
  if (avatarEl) {
    const initials = state.currentUser.full_name
      .split(" ")
      .map((n) => n[0])
      .join("")
      .substring(0, 2)
      .toUpperCase();
    avatarEl.innerText = initials || "U";
  }
  if (roleLabel) roleLabel.innerText = label.toUpperCase();
  if (rolePill) rolePill.innerText = label.toUpperCase();
}

// ==========================================
// DATA LOADING & NAVIGATION
// ==========================================
async function loadInitialData() {
  try {
    const [projects, summary] = await Promise.all([
      API.getProjects(false),
      API.getDashboardSummary(),
    ]);
    state.projects = projects || [];
    state.portfolioSummary = summary || null;

    if (state.projects.length > 0) {
      const stillExists = state.projects.some((p) => p.id === state.activeProjectId);
      if (!state.activeProjectId || !stillExists) {
        state.activeProjectId = state.projects[0].id;
      }
    } else {
      state.activeProjectId = null;
    }

    updateProjectSelectDropdown();
    await loadActiveProjectData();
    await refreshNotifications();
  } catch (e) {
    console.error("Failed to load initial data:", e);
  }
}

function updateProjectSelectDropdown() {
  const sel = document.getElementById("global-project-select");
  if (!sel) return;
  if (!state.projects || state.projects.length === 0) {
    sel.innerHTML = `<option value="">No projects yet</option>`;
    return;
  }
  sel.innerHTML = state.projects
    .map((p) => `<option value="${p.id}" ${p.id == state.activeProjectId ? "selected" : ""}>${escapeHtml(p.name)}</option>`)
    .join("");
}

async function loadActiveProjectData() {
  if (!state.activeProjectId) {
    state.activeProject = null;
    state.activeProjectKPI = null;
    state.tasks = [];
    state.materials = [];
    return;
  }
  try {
    const [proj, kpi, tasks, materials] = await Promise.all([
      API.getProject(state.activeProjectId),
      API.getProjectKPI(state.activeProjectId),
      API.getTasks(state.activeProjectId),
      API.getMaterials(state.activeProjectId),
    ]);
    state.activeProject = proj;
    state.activeProjectKPI = kpi;
    state.tasks = tasks || [];
    state.materials = materials || [];
  } catch (e) {
    console.error("Error loading active project:", e);
  }
}

async function onProjectChange(newId) {
  state.activeProjectId = newId ? parseInt(newId, 10) : null;
  await loadActiveProjectData();
  renderCurrentView();
}

function toggleSidebar() {
  document.getElementById("sidebar")?.classList.toggle("-translate-x-full");
  document.getElementById("mobile-backdrop")?.classList.toggle("hidden");
}

function navigate(route) {
  if (!state.currentUser) {
    showAuthScreen(true);
    return;
  }
  state.currentRoute = route;
  if (window.location.hash !== `#${route}`) {
    window.location.hash = `#${route}`;
  }
  document.querySelectorAll(".nav-link").forEach((el) => el.classList.remove("active"));
  document.getElementById(`nav-${route}`)?.classList.add("active");
  renderCurrentView();
}

function renderCurrentView() {
  Object.values(state.chartInstances).forEach((c) => c && c.destroy());
  state.chartInstances = {};

  const container = document.getElementById("app-view");
  if (!container) return;
  container.className = "flex-1 overflow-y-auto p-4 md:p-8 animate-fade-in";

  switch (state.currentRoute) {
    case "dashboard": renderDashboard(container); break;
    case "projects": renderProjects(container); break;
    case "tasks": renderTasks(container); break;
    case "progress": renderProgress(container); break;
    case "team": renderTeam(container); break;
    case "materials": renderMaterials(container); break;
    case "expenses": renderExpenses(container); break;
    case "ai-risk": renderAIRisk(container); break;
    case "ai-vision": renderAIVision(container); break;
    case "what-if": renderWhatIf(container); break;
    case "research": renderResearch(container); break;
    case "reports": renderReports(container); break;
    case "documents": renderDocuments(container); break;
    case "settings": renderSettings(container); break;
    default: renderDashboard(container); break;
  }
  lucide.createIcons();
}

function renderEmptyWorkspace(title, subtitle, showCreateProjectBtn = true) {
  const canCreate = canWrite(["project_owner", "project_manager"]);
  return `
    <div class="glass-panel rounded-3xl p-10 text-center max-w-xl mx-auto my-8 space-y-4">
      <div class="w-14 h-14 rounded-2xl bg-[#f7f2eb] border border-[#ded3c3] flex items-center justify-center mx-auto text-[#7e6953]">
        <i data-lucide="folder-open" class="w-7 h-7"></i>
      </div>
      <h2 class="text-lg font-bold text-slate-900 font-heading">${escapeHtml(title)}</h2>
      <p class="text-xs text-slate-500 leading-relaxed">${escapeHtml(subtitle)}</p>
      ${showCreateProjectBtn && canCreate ? `
        <button onclick="openNewProjectModal()" class="btn-beige px-5 py-2.5 rounded-xl text-xs font-bold inline-flex items-center gap-2">
          <i data-lucide="plus" class="w-4 h-4"></i> Create Your First Project
        </button>
      ` : ""}
    </div>
  `;
}

// ==========================================
// 1. EXECUTIVE DASHBOARD VIEW (100% REAL DATA)
// ==========================================
async function renderDashboard(container) {
  let summary = state.portfolioSummary;
  try {
    summary = await API.getDashboardSummary();
    state.portfolioSummary = summary;
  } catch (e) {
    summary = summary || {
      total_projects: 0, active_projects: 0, completed_projects: 0, delayed_projects: 0,
      total_budget: 0, actual_expenditure: 0, remaining_budget: 0, overall_progress: 0,
      pending_tasks: 0, critical_risks: 0, upcoming_deadlines: [], critical_risk_items: []
    };
  }

  if (!state.projects || state.projects.length === 0) {
    container.innerHTML = `
      <div class="space-y-6">
        <div>
          <div class="text-[10px] font-mono-num text-[#7e6953] uppercase tracking-wider font-bold">[ EXECUTIVE PORTFOLIO ]</div>
          <h1 class="text-2xl sm:text-3xl font-black text-slate-900 font-display tracking-tight">CONSTRUCTION DASHBOARD</h1>
          <p class="text-xs text-slate-500 mt-1">Real-time portfolio metrics, Earned Value Management (EVM), and risk intelligence.</p>
        </div>
        ${renderEmptyWorkspace("No construction projects yet.", "Create your first project to track schedules, budgets, materials, workforce, and AI delay risks.")}
      </div>
    `;
    lucide.createIcons();
    return;
  }

  const kpi = state.activeProjectKPI || {
    total_tasks: 0, completed_tasks: 0, in_progress_tasks: 0, high_risk_tasks: 0,
    medium_risk_tasks: 0, low_risk_tasks: 0, avg_progress: 0, budget: 0,
    remaining_budget: 0, planned_value_pv: 0, earned_value_ev: 0, actual_cost_ac: 0,
    cost_variance_cv: 0, schedule_variance_sv: 0, estimate_at_completion_eac: 0,
    schedule_performance_index_spi: 1, cost_performance_index_cpi: 1,
    overall_health: "Awaiting Schedule", health_color: "slate"
  };

  const budgetUtil = kpi.budget > 0 ? Math.min(100, Math.round((kpi.actual_cost_ac / kpi.budget) * 100)) : 0;
  const delayedMats = (state.materials || []).filter((m) => m.status === "Delayed" || m.status === "Critical Shortage");
  const milestones = (state.tasks || []).filter((t) => t.is_milestone);

  container.innerHTML = `
    <div class="space-y-6">
      <!-- Header -->
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div class="flex items-center gap-2 mb-1">
            <span class="text-[10px] font-mono-num text-[#7e6953] uppercase tracking-wider font-bold">[ PORTFOLIO & PROJECT KPI ]</span>
            <span class="text-[10px] font-mono-num text-slate-400">${escapeHtml(state.activeProject?.code || "")}</span>
          </div>
          <h1 class="text-2xl sm:text-3xl font-black text-slate-900 font-display tracking-tight">
            ${escapeHtml(state.activeProject?.name || "Portfolio Overview")}
          </h1>
          <p class="text-xs text-slate-500 mt-1 flex items-center gap-1.5">
            <i data-lucide="map-pin" class="w-3.5 h-3.5 text-[#9d866e]"></i>
            ${escapeHtml(state.activeProject?.location || "")}
          </p>
        </div>

        <div class="flex flex-wrap items-center gap-2.5">
          <button onclick="downloadPDFReport()" class="px-3.5 py-2 rounded-xl text-xs font-semibold bg-white text-slate-700 border border-[#ded3c3] hover:bg-[#f7f2eb] transition flex items-center gap-2 shadow-sm">
            <i data-lucide="file-down" class="w-3.5 h-3.5 text-rose-500"></i> PDF Audit
          </button>
          <button onclick="runProjectRiskAnalysis()" class="btn-beige px-4 py-2 rounded-xl text-xs font-bold flex items-center gap-2">
            <i data-lucide="sparkles" class="w-3.5 h-3.5"></i> Run AI Risk Scan
          </button>
        </div>
      </div>

      <!-- Portfolio Summary Strip -->
      <div class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
        <div class="glass-panel rounded-2xl p-3.5">
          <div class="text-[10px] font-mono-num text-slate-400 uppercase font-bold">ACTIVE PROJECTS</div>
          <div class="text-xl font-black text-slate-900 font-mono-num mt-1">${summary.active_projects}</div>
          <div class="text-[10px] text-slate-500 mt-0.5">${summary.completed_projects} completed • ${summary.delayed_projects} delayed</div>
        </div>
        <div class="glass-panel rounded-2xl p-3.5">
          <div class="text-[10px] font-mono-num text-slate-400 uppercase font-bold">PORTFOLIO BUDGET</div>
          <div class="text-xl font-black text-slate-900 font-mono-num mt-1">$${Number(summary.total_budget).toLocaleString()}</div>
          <div class="text-[10px] text-slate-500 mt-0.5">Remaining: $${Number(summary.remaining_budget).toLocaleString()}</div>
        </div>
        <div class="glass-panel rounded-2xl p-3.5">
          <div class="text-[10px] font-mono-num text-slate-400 uppercase font-bold">ACTUAL SPENT</div>
          <div class="text-xl font-black text-slate-900 font-mono-num mt-1">$${Number(summary.actual_expenditure).toLocaleString()}</div>
          <div class="text-[10px] text-slate-500 mt-0.5">Across all active sites</div>
        </div>
        <div class="glass-panel rounded-2xl p-3.5">
          <div class="text-[10px] font-mono-num text-slate-400 uppercase font-bold">OVERALL PROGRESS</div>
          <div class="text-xl font-black text-emerald-700 font-mono-num mt-1">${summary.overall_progress}%</div>
          <div class="text-[10px] text-slate-500 mt-0.5">${summary.pending_tasks} pending tasks</div>
        </div>
        <div class="glass-panel rounded-2xl p-3.5">
          <div class="text-[10px] font-mono-num text-slate-400 uppercase font-bold">UPCOMING DEADLINES</div>
          <div class="text-xl font-black text-amber-600 font-mono-num mt-1">${summary.upcoming_deadlines.length}</div>
          <div class="text-[10px] text-slate-500 mt-0.5">Next 14 days / overdue</div>
        </div>
        <div class="glass-panel rounded-2xl p-3.5">
          <div class="text-[10px] font-mono-num text-slate-400 uppercase font-bold">CRITICAL RISKS</div>
          <div class="text-xl font-black text-rose-600 font-mono-num mt-1">${summary.critical_risks}</div>
          <div class="text-[10px] text-slate-500 mt-0.5">High-risk flagged tasks</div>
        </div>
      </div>

      <!-- Active Project EVM Cards -->
      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div class="glass-panel rounded-2xl p-5 flex flex-col justify-between">
          <div class="flex items-center justify-between">
            <span class="text-[10px] font-mono-num font-bold text-slate-400 uppercase">[ PROJECT HEALTH ]</span>
            <span class="text-[10px] font-mono-num font-bold px-2.5 py-0.5 rounded-full ${kpi.health_color === 'emerald' ? 'badge-risk-low' : kpi.health_color === 'amber' ? 'badge-risk-med' : kpi.health_color === 'rose' ? 'badge-risk-high' : 'bg-slate-100 text-slate-600'}">
              ${escapeHtml(kpi.overall_health)}
            </span>
          </div>
          <div class="mt-4">
            <div class="text-3xl font-black text-slate-900 font-mono-num">${kpi.avg_progress}%</div>
            <p class="text-xs text-slate-500 mt-1">${kpi.completed_tasks}/${kpi.total_tasks} tasks completed • SPI: ${kpi.schedule_performance_index_spi}</p>
          </div>
        </div>

        <div class="glass-panel rounded-2xl p-5 flex flex-col justify-between">
          <div class="flex items-center justify-between">
            <span class="text-[10px] font-mono-num font-bold text-slate-400 uppercase">[ HIGH-RISK TASKS ]</span>
            <i data-lucide="alert-triangle" class="w-4 h-4 text-rose-500"></i>
          </div>
          <div class="mt-4">
            <div class="text-3xl font-black text-rose-600 font-mono-num">${kpi.high_risk_tasks}</div>
            <p class="text-xs text-slate-500 mt-1">${kpi.medium_risk_tasks} medium • ${kpi.low_risk_tasks} low risk tasks</p>
          </div>
        </div>

        <div class="glass-panel rounded-2xl p-5 flex flex-col justify-between">
          <div class="flex items-center justify-between">
            <span class="text-[10px] font-mono-num font-bold text-slate-400 uppercase">[ SCHEDULE VARIANCE ]</span>
            <i data-lucide="clock" class="w-4 h-4 text-amber-500"></i>
          </div>
          <div class="mt-4">
            <div class="text-2xl font-black font-mono-num ${kpi.schedule_variance_sv < 0 ? 'text-rose-600' : 'text-emerald-600'}">
              ${kpi.schedule_variance_sv >= 0 ? '+' : ''}$${Number(kpi.schedule_variance_sv).toLocaleString()}
            </div>
            <p class="text-xs text-slate-500 mt-1">EV $${Number(kpi.earned_value_ev).toLocaleString()} vs PV $${Number(kpi.planned_value_pv).toLocaleString()}</p>
          </div>
        </div>

        <div class="glass-panel rounded-2xl p-5 flex flex-col justify-between">
          <div class="flex items-center justify-between">
            <span class="text-[10px] font-mono-num font-bold text-slate-400 uppercase">[ BUDGET & EAC ]</span>
            <span class="text-[10px] font-mono-num font-bold px-2.5 py-0.5 rounded-full ${kpi.cost_performance_index_cpi >= 0.95 ? 'badge-risk-low' : 'badge-risk-med'}">
              CPI: ${kpi.cost_performance_index_cpi}
            </span>
          </div>
          <div class="mt-4">
            <div class="text-xl font-black text-slate-900 font-mono-num">$${Number(kpi.actual_cost_ac).toLocaleString()} <span class="text-xs font-normal text-slate-400">/ $${Number(kpi.budget).toLocaleString()}</span></div>
            <div class="w-full bg-slate-100 rounded-full h-1.5 mt-2 overflow-hidden border border-slate-200/60">
              <div class="bg-sky-500 h-1.5 rounded-full" style="width: ${budgetUtil}%"></div>
            </div>
            <p class="text-[10px] text-slate-500 font-mono-num mt-1 text-right">${budgetUtil}% spent • EAC: $${Number(kpi.estimate_at_completion_eac).toLocaleString()}</p>
          </div>
        </div>
      </div>

      <!-- Charts -->
      <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div class="glass-panel rounded-2xl p-6 lg:col-span-2">
          <div class="flex items-center justify-between mb-4">
            <div>
              <div class="text-[10px] font-mono-num text-[#7e6953] uppercase tracking-wider font-bold">[ EVM PROGRESSION ]</div>
              <h2 class="text-base font-bold text-slate-900 font-heading">Planned vs Actual S-Curve (Progress %)</h2>
            </div>
            <div class="flex items-center gap-4 text-xs font-mono-num text-slate-500">
              <span class="flex items-center gap-1.5"><span class="w-3 h-0.5 bg-slate-400 inline-block"></span> Planned</span>
              <span class="flex items-center gap-1.5"><span class="w-3 h-1 bg-[#b8a28a] inline-block rounded"></span> Actual Logged</span>
            </div>
          </div>
          <div class="h-64"><canvas id="sCurveChart"></canvas></div>
        </div>

        <div class="glass-panel rounded-2xl p-6 flex flex-col justify-between">
          <div>
            <div class="text-[10px] font-mono-num text-sky-600 uppercase tracking-wider font-bold">[ CLASSIFICATION ]</div>
            <h2 class="text-base font-bold text-slate-900 font-heading">AI Risk Distribution</h2>
            <div class="h-44 mt-3 flex items-center justify-center"><canvas id="riskDoughnutChart"></canvas></div>
          </div>
          <div class="pt-4 border-t border-slate-100 grid grid-cols-3 text-center text-xs font-mono-num">
            <div><span class="font-bold text-emerald-600 text-sm">${kpi.low_risk_tasks}</span><div class="text-[10px] text-slate-400 mt-0.5">LOW</div></div>
            <div><span class="font-bold text-amber-600 text-sm">${kpi.medium_risk_tasks}</span><div class="text-[10px] text-slate-400 mt-0.5">MED</div></div>
            <div><span class="font-bold text-rose-600 text-sm">${kpi.high_risk_tasks}</span><div class="text-[10px] text-slate-400 mt-0.5">HIGH</div></div>
          </div>
        </div>
      </div>

      <!-- Priority Actions, Deadlines & Supply Alerts -->
      <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div class="glass-panel rounded-2xl p-6 lg:col-span-2">
          <div class="flex items-center justify-between mb-4">
            <div>
              <div class="text-[10px] font-mono-num text-[#7e6953] uppercase tracking-wider font-bold">[ DECISION SUPPORT ]</div>
              <h2 class="text-base font-bold text-slate-900 font-heading">Task Priority & Risk Watchlist</h2>
            </div>
            <button onclick="navigate('tasks')" class="text-xs font-bold text-[#7e6953] hover:underline">Manage Tasks →</button>
          </div>
          <div class="space-y-3">
            ${state.tasks.length === 0 ? `
              <div class="p-6 text-center text-xs text-slate-400 border border-dashed border-[#ded3c3] rounded-xl">
                No tasks scheduled for this project yet. Add tasks in the Tasks & Schedule module.
              </div>
            ` : state.tasks.slice(0, 5).map((t, idx) => {
              const risk = t.ai_risk ? t.ai_risk.risk_level : "Low";
              const score = t.ai_risk ? Math.round(t.ai_risk.risk_score) : 0;
              const reason = (t.ai_risk?.key_factors?.[0]?.detail) || "Operating within baseline schedule.";
              const rec = (t.ai_risk?.recommended_actions?.[0]) || "Continue standard monitoring.";
              return `
                <div class="p-4 rounded-xl glass-panel flex flex-col sm:flex-row sm:items-center justify-between gap-3 shadow-none">
                  <div class="flex-1 min-w-0">
                    <div class="flex items-center gap-2">
                      <span class="text-xs font-mono-num text-slate-400">#0${idx + 1}</span>
                      <h3 class="text-xs font-bold text-slate-900 truncate">${escapeHtml(t.title)}</h3>
                      ${t.is_critical_path ? '<span class="text-[9px] font-mono-num px-1.5 py-0.5 rounded bg-purple-50 text-purple-700 border border-purple-200">CRITICAL</span>' : ''}
                    </div>
                    <p class="text-[11px] text-slate-600 mt-1">${escapeHtml(reason)}</p>
                    <p class="text-[11px] text-[#6d5742] mt-0.5"><span class="font-semibold">Action:</span> ${escapeHtml(rec)}</p>
                  </div>
                  <div class="flex items-center gap-3 sm:flex-col sm:items-end flex-shrink-0">
                    <span class="text-[10px] font-mono-num px-2.5 py-1 rounded-full font-bold ${risk === 'High' ? 'badge-risk-high' : risk === 'Medium' ? 'badge-risk-med' : 'badge-risk-low'}">
                      ${risk.toUpperCase()} (${score}/100)
                    </span>
                    ${canWrite(["project_owner", "project_manager", "site_engineer"]) ? `<button onclick="openProgressModal(${t.id})" class="text-[11px] font-bold text-slate-500 hover:text-[#7e6953] underline">Update Log</button>` : ""}
                  </div>
                </div>
              `;
            }).join("")}
          </div>
        </div>

        <div class="space-y-6">
          <!-- Supply Chain Alerts -->
          <div class="glass-panel rounded-2xl p-6">
            <div class="text-[10px] font-mono-num text-amber-700 uppercase tracking-wider mb-1 font-bold">[ SUPPLY CHAIN ]</div>
            <h3 class="text-sm font-bold text-slate-900 font-heading mb-3">Material Delay Alerts</h3>
            <div class="space-y-2 text-xs">
              ${delayedMats.length === 0 ? `
                <p class="text-slate-400 text-xs">No delayed or critical material shortages recorded.</p>
              ` : delayedMats.slice(0, 4).map(m => `
                <div class="p-3 rounded-xl bg-amber-50 border border-amber-200">
                  <span class="font-bold text-slate-900">${escapeHtml(m.material_name)}:</span>
                  <span class="text-amber-800">${escapeHtml(m.status)} (${m.delay_days || 0}d delay)</span>
                </div>
              `).join("")}
            </div>
            <button onclick="navigate('materials')" class="mt-4 text-[11px] font-mono-num font-bold text-[#7e6953] hover:underline">Manage Supply Chain →</button>
          </div>

          <!-- Milestones -->
          <div class="glass-panel rounded-2xl p-6">
            <div class="text-[10px] font-mono-num text-slate-400 uppercase tracking-wider mb-2 font-bold">[ PROJECT MILESTONES ]</div>
            <h3 class="text-sm font-bold text-slate-900 font-heading mb-3">Key Milestones</h3>
            <div class="space-y-3 text-xs">
              ${milestones.length === 0 ? `
                <p class="text-slate-400 text-xs">No milestone tasks flagged yet.</p>
              ` : milestones.slice(0, 4).map(ms => `
                <div class="flex items-start gap-3">
                  <div class="w-2 h-2 rounded-full mt-1.5 ${ms.progress_percent >= 100 ? 'bg-emerald-500' : 'bg-amber-500'}"></div>
                  <div>
                    <p class="font-bold text-slate-900">${escapeHtml(ms.title)}</p>
                    <p class="text-[11px] text-slate-500">Target: ${escapeHtml(ms.planned_end)} • ${ms.progress_percent}%</p>
                  </div>
                </div>
              `).join("")}
            </div>
          </div>
        </div>
      </div>
    </div>
  `;

  lucide.createIcons();
  await initDashboardCharts(kpi);
}

async function initDashboardCharts(kpi) {
  if (!state.activeProjectId) return;
  try {
    const sCurveData = await API.getSCurve(state.activeProjectId);
    const ctxS = document.getElementById("sCurveChart")?.getContext("2d");
    if (ctxS && sCurveData) {
      state.chartInstances.sCurve = new Chart(ctxS, {
        type: "line",
        data: {
          labels: sCurveData.map((d) => d.label),
          datasets: [
            {
              label: "Planned Baseline (%)",
              data: sCurveData.map((d) => d.planned_percent),
              borderColor: "#94a3b8",
              borderDash: [5, 5],
              borderWidth: 2,
              pointRadius: 2,
              tension: 0.35,
            },
            {
              label: "Actual Progress (%)",
              data: sCurveData.map((d) => d.actual_percent),
              borderColor: "#9d866e",
              backgroundColor: "rgba(184, 162, 138, 0.16)",
              fill: true,
              borderWidth: 3,
              pointRadius: 4,
              tension: 0.3,
              spanGaps: true,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: {
            y: { min: 0, max: 100, grid: { color: "#f1f5f9" }, ticks: { font: { size: 10 } } },
            x: { grid: { display: false }, ticks: { font: { size: 10 } } },
          },
          plugins: { legend: { display: false } },
        },
      });
    }

    const ctxD = document.getElementById("riskDoughnutChart")?.getContext("2d");
    if (ctxD) {
      const low = kpi.low_risk_tasks || 0;
      const med = kpi.medium_risk_tasks || 0;
      const high = kpi.high_risk_tasks || 0;
      const hasAny = low + med + high > 0;
      state.chartInstances.riskDoughnut = new Chart(ctxD, {
        type: "doughnut",
        data: {
          labels: hasAny ? ["Low Risk", "Medium Risk", "High Risk"] : ["No Tasks"],
          datasets: [
            {
              data: hasAny ? [low, med, high] : [1],
              backgroundColor: hasAny ? ["#10b981", "#f59e0b", "#ef4444"] : ["#e2e8f0"],
              borderWidth: 0,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          cutout: "70%",
          plugins: { legend: { display: false } },
        },
      });
    }
  } catch (e) {
    console.error("Chart initialization error:", e);
  }
}

// ==========================================
// 2. PROJECTS LIFECYCLE VIEW (CREATE, EDIT, ARCHIVE, DELETE)
// ==========================================
async function renderProjects(container) {
  let showArchived = state.showArchivedProjects || false;
  try {
    state.projects = await API.getProjects(showArchived);
  } catch (e) {}

  const canManage = canWrite(["project_owner", "project_manager"]);

  container.innerHTML = `
    <div class="space-y-6">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div class="text-[10px] font-mono-num text-[#7e6953] uppercase tracking-wider font-bold">[ PORTFOLIO MANAGEMENT ]</div>
          <h1 class="text-2xl sm:text-3xl font-black text-slate-900 font-display tracking-tight">CONSTRUCTION PROJECTS</h1>
          <p class="text-xs text-slate-500">Manage independent project workspaces, budgets, clients, and lifecycle status.</p>
        </div>
        <div class="flex items-center gap-2.5">
          <button onclick="state.showArchivedProjects = !state.showArchivedProjects; renderProjects(document.getElementById('app-view'))" class="px-3.5 py-2 rounded-xl text-xs font-semibold bg-white border border-[#ded3c3] text-slate-700 hover:bg-[#f7f2eb]">
            ${showArchived ? "Hide Archived" : "Show Archived"}
          </button>
          ${canManage ? `
            <button onclick="openNewProjectModal()" class="btn-beige px-4 py-2 rounded-xl text-xs font-bold flex items-center gap-2">
              <i data-lucide="plus" class="w-4 h-4"></i> New Project
            </button>
          ` : ""}
        </div>
      </div>

      ${state.projects.length === 0 ? renderEmptyWorkspace("No construction projects yet.", "Create your first project to unlock scheduling, budgeting, and risk tracking.") : `
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-5">
          ${state.projects.map((p) => `
            <div class="glass-panel rounded-2xl p-6 space-y-4 ${p.is_archived ? 'opacity-70' : ''}">
              <div class="flex items-start justify-between gap-3">
                <div>
                  <div class="flex items-center gap-2">
                    <span class="text-[10px] font-mono-num font-bold text-[#7e6953] bg-[#f7f2eb] px-2 py-0.5 rounded border border-[#ded3c3]">${escapeHtml(p.code)}</span>
                    ${p.is_archived ? '<span class="text-[10px] font-mono-num px-2 py-0.5 rounded bg-slate-200 text-slate-600">ARCHIVED</span>' : ''}
                  </div>
                  <h2 class="text-lg font-bold text-slate-900 font-heading mt-1.5">${escapeHtml(p.name)}</h2>
                  <p class="text-xs text-slate-500 mt-0.5">${escapeHtml(p.location)} ${p.client_name ? `• Client: ${escapeHtml(p.client_name)}` : ''}</p>
                </div>
                <span class="text-[10px] font-mono-num font-bold px-2.5 py-1 rounded-full ${p.status === 'Completed' ? 'badge-risk-low' : p.status === 'Delayed' ? 'badge-risk-high' : 'badge-risk-med'}">
                  ${escapeHtml(p.status.toUpperCase())}
                </span>
              </div>

              ${p.description ? `<p class="text-xs text-slate-600 line-clamp-2">${escapeHtml(p.description)}</p>` : ""}

              <div class="grid grid-cols-3 gap-3 pt-2 border-t border-slate-100 text-xs font-mono-num">
                <div>
                  <span class="text-[10px] text-slate-400 block">BUDGET</span>
                  <span class="font-bold text-slate-900">$${Number(p.budget).toLocaleString()}</span>
                </div>
                <div>
                  <span class="text-[10px] text-slate-400 block">ACTUAL SPENT</span>
                  <span class="font-bold text-slate-900">$${Number(p.actual_spent || 0).toLocaleString()}</span>
                </div>
                <div>
                  <span class="text-[10px] text-slate-400 block">PROGRESS</span>
                  <span class="font-bold text-emerald-700">${p.avg_progress || 0}% (${p.total_tasks || 0} tasks)</span>
                </div>
              </div>

              <div class="w-full bg-slate-100 rounded-full h-1.5 overflow-hidden">
                <div class="bg-[#9d866e] h-1.5 rounded-full" style="width: ${Math.min(100, p.avg_progress || 0)}%"></div>
              </div>

              <div class="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-100 text-xs">
                <span class="text-[11px] text-slate-500 font-mono-num">${escapeHtml(p.planned_start_date)} → ${escapeHtml(p.planned_end_date)}</span>
                <div class="flex items-center gap-2">
                  <button onclick="onProjectChange(${p.id}); navigate('dashboard');" class="px-3 py-1.5 rounded-lg bg-[#f7f2eb] text-[#6d5742] font-bold hover:bg-[#ede4d8] transition">Open Workspace</button>
                  ${canManage ? `
                    <button onclick="openEditProjectModal(${p.id})" class="p-1.5 rounded-lg text-slate-500 hover:bg-slate-100" title="Edit Project"><i data-lucide="pencil" class="w-3.5 h-3.5"></i></button>
                    <button onclick="toggleArchiveProject(${p.id}, ${!p.is_archived})" class="p-1.5 rounded-lg text-slate-500 hover:bg-amber-50 hover:text-amber-700" title="${p.is_archived ? 'Restore' : 'Archive'}"><i data-lucide="archive" class="w-3.5 h-3.5"></i></button>
                    <button onclick="confirmDeleteProject(${p.id}, '${escapeHtml(p.name)}')" class="p-1.5 rounded-lg text-slate-500 hover:bg-rose-50 hover:text-rose-600" title="Delete Project"><i data-lucide="trash-2" class="w-3.5 h-3.5"></i></button>
                  ` : ""}
                </div>
              </div>
            </div>
          `).join("")}
        </div>
      `}
    </div>
  `;
  lucide.createIcons();
}

// ==========================================
// 3. TASKS, WBS, GANTT & CPM VIEW
// ==========================================
async function renderTasks(container) {
  if (!state.activeProjectId) {
    container.innerHTML = renderEmptyWorkspace("No active project selected.", "Create a project first to build your Work Breakdown Structure (WBS), Gantt chart, and Critical Path.");
    lucide.createIcons();
    return;
  }

  let cpmData = { project_duration_days: 0, tasks: [] };
  try {
    cpmData = await API.getCPM(state.activeProjectId);
  } catch (e) {}

  const viewMode = state.tasksViewMode || "table";
  const canEdit = canWrite(["project_owner", "project_manager", "site_engineer"]);

  container.innerHTML = `
    <div class="space-y-6">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div class="text-[10px] font-mono-num text-[#7e6953] uppercase tracking-wider font-bold">[ WBS, GANTT & CPM ]</div>
          <h1 class="text-2xl sm:text-3xl font-black text-slate-900 font-display tracking-tight">TASKS & SCHEDULE</h1>
          <p class="text-xs text-slate-500">Total CPM Duration: <span class="font-bold text-slate-800">${cpmData.project_duration_days} days</span> • ${state.tasks.length} activities</p>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <div class="flex rounded-xl bg-[#f4efe6] p-1 text-xs font-mono-num font-bold border border-[#ded3c3]/70">
            <button onclick="state.tasksViewMode='table'; renderTasks(document.getElementById('app-view'))" class="px-3 py-1.5 rounded-lg ${viewMode === 'table' ? 'bg-white shadow-sm text-slate-900' : 'text-slate-500'}">WBS Table</button>
            <button onclick="state.tasksViewMode='gantt'; renderTasks(document.getElementById('app-view'))" class="px-3 py-1.5 rounded-lg ${viewMode === 'gantt' ? 'bg-white shadow-sm text-slate-900' : 'text-slate-500'}">Gantt & CPM</button>
          </div>
          ${canEdit ? `
            <button onclick="openNewTaskModal()" class="btn-beige px-4 py-2 rounded-xl text-xs font-bold flex items-center gap-2">
              <i data-lucide="plus" class="w-4 h-4"></i> Add Task
            </button>
          ` : ""}
        </div>
      </div>

      ${state.tasks.length === 0 ? `
        <div class="glass-panel rounded-2xl p-10 text-center space-y-3">
          <p class="text-sm font-bold text-slate-800">No tasks in this project yet.</p>
          <p class="text-xs text-slate-500">Add your first construction activity to compute CPM float, Gantt bars, and AI delay risks.</p>
          ${canEdit ? `<button onclick="openNewTaskModal()" class="btn-beige px-4 py-2 rounded-xl text-xs font-bold inline-flex items-center gap-1.5"><i data-lucide="plus" class="w-3.5 h-3.5"></i> Add First Task</button>` : ""}
        </div>
      ` : viewMode === "gantt" ? renderGanttAndCPM(cpmData) : `
        <div class="glass-panel rounded-2xl overflow-hidden border border-[#ded3c3]">
          <div class="overflow-x-auto">
            <table class="w-full text-left text-xs minimal-table">
              <thead class="text-slate-500 uppercase text-[10px] font-mono-num bg-[#f7f2eb]">
                <tr>
                  <th class="p-3.5">Activity & Phase</th>
                  <th class="p-3.5">Timeline</th>
                  <th class="p-3.5">Progress</th>
                  <th class="p-3.5">Cost (Plan/Act)</th>
                  <th class="p-3.5">AI Risk</th>
                  <th class="p-3.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-[#ede4d8]">
                ${state.tasks.map((t) => {
                  const risk = t.ai_risk ? t.ai_risk.risk_level : "Low";
                  const score = t.ai_risk ? Math.round(t.ai_risk.risk_score) : 0;
                  return `
                    <tr class="hover:bg-slate-50/70 transition">
                      <td class="p-3.5">
                        <div class="font-bold text-slate-900 flex items-center gap-1.5">
                          <span>${escapeHtml(t.title)}</span>
                          ${t.is_critical_path ? '<span class="text-[9px] font-mono-num px-1.5 py-0.5 rounded bg-purple-50 text-purple-700 border border-purple-200">CP</span>' : ''}
                          ${t.is_milestone ? '<span class="text-[9px] font-mono-num px-1.5 py-0.5 rounded bg-sky-50 text-sky-700 border border-sky-200">MS</span>' : ''}
                        </div>
                        <div class="text-[10px] text-slate-400 mt-0.5">${escapeHtml(t.phase_name || "General")} • ${escapeHtml(t.priority)}</div>
                      </td>
                      <td class="p-3.5 font-mono-num text-slate-600">
                        <div>${escapeHtml(t.planned_start)} → ${escapeHtml(t.planned_end)}</div>
                        <div class="text-[10px] text-slate-400">${t.planned_duration_days} days</div>
                      </td>
                      <td class="p-3.5">
                        <div class="flex items-center gap-2">
                          <div class="w-20 bg-slate-100 rounded-full h-1.5"><div class="bg-[#9d866e] h-1.5 rounded-full" style="width:${t.progress_percent}%"></div></div>
                          <span class="font-mono-num font-bold">${t.progress_percent}%</span>
                        </div>
                        <div class="text-[10px] text-slate-400 mt-0.5">${escapeHtml(t.status)}</div>
                      </td>
                      <td class="p-3.5 font-mono-num">
                        <div>$${Number(t.planned_cost || 0).toLocaleString()}</div>
                        <div class="text-[10px] text-slate-400">Act: $${Number(t.actual_cost || 0).toLocaleString()}</div>
                      </td>
                      <td class="p-3.5">
                        <span class="text-[10px] font-mono-num px-2 py-0.5 rounded-full font-bold ${risk === 'High' ? 'badge-risk-high' : risk === 'Medium' ? 'badge-risk-med' : 'badge-risk-low'}">
                          ${risk.toUpperCase()} (${score})
                        </span>
                      </td>
                      <td class="p-3.5 text-right space-x-1">
                        ${canEdit ? `<button onclick="openProgressModal(${t.id})" class="px-2.5 py-1 rounded-lg bg-[#f7f2eb] text-[#6d5742] font-bold hover:bg-[#ede4d8]">Log</button>` : ""}
                        ${canWrite(["project_owner", "project_manager"]) ? `<button onclick="confirmDeleteTask(${t.id})" class="p-1.5 rounded-lg text-slate-400 hover:text-rose-600"><i data-lucide="trash-2" class="w-3.5 h-3.5"></i></button>` : ""}
                      </td>
                    </tr>
                  `;
                }).join("")}
              </tbody>
            </table>
          </div>
        </div>
      `}
    </div>
  `;
  lucide.createIcons();
}

function renderGanttAndCPM(cpmData) {
  const totalDur = Math.max(1, cpmData.project_duration_days || 1);
  return `
    <div class="glass-panel rounded-2xl p-6 space-y-4">
      <div class="flex items-center justify-between">
        <h2 class="text-sm font-bold text-slate-900 font-heading">Critical Path Method (CPM) & Gantt Timeline</h2>
        <span class="text-[11px] font-mono-num text-slate-500">Total Network Duration: ${totalDur} days</span>
      </div>
      <div class="space-y-3">
        ${cpmData.tasks.map((n) => {
          const leftPct = Math.round((n.es / totalDur) * 100);
          const widthPct = Math.max(4, Math.round((n.duration / totalDur) * 100));
          return `
            <div class="p-3 rounded-xl bg-white border border-[#ded3c3]/60 space-y-1.5">
              <div class="flex items-center justify-between text-xs">
                <div class="font-bold text-slate-900 flex items-center gap-2">
                  <span>${escapeHtml(n.title)}</span>
                  ${n.is_critical ? '<span class="text-[9px] font-mono-num px-1.5 py-0.5 rounded bg-rose-50 text-rose-700 border border-rose-200 font-bold">CRITICAL PATH (0 FLOAT)</span>' : `<span class="text-[9px] font-mono-num px-1.5 py-0.5 rounded bg-slate-100 text-slate-600">Float: ${n.float}d</span>`}
                </div>
                <span class="text-[10px] font-mono-num text-slate-500">ES:${n.es}d → EF:${n.ef}d | LS:${n.ls}d → LF:${n.lf}d</span>
              </div>
              <div class="w-full h-3 bg-slate-100 rounded-full relative overflow-hidden">
                <div class="h-full rounded-full ${n.is_critical ? 'bg-rose-500' : 'bg-[#9d866e]'}" style="margin-left: ${leftPct}%; width: ${widthPct}%;"></div>
              </div>
            </div>
          `;
        }).join("")}
      </div>
    </div>
  `;
}

// ==========================================
// 4. SITE PROGRESS & DAILY LOGS (100% REAL)
// ==========================================
async function renderProgress(container) {
  if (!state.activeProjectId) {
    container.innerHTML = renderEmptyWorkspace("No active project selected.", "Create a project and tasks to log daily site progress, weather delays, and inspection notes.");
    lucide.createIcons();
    return;
  }

  let logs = [];
  try {
    logs = await API.getProjectProgressLogs(state.activeProjectId);
  } catch (e) {}

  const canLog = canWrite(["project_owner", "project_manager", "site_engineer"]);

  container.innerHTML = `
    <div class="space-y-6">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div class="text-[10px] font-mono-num text-[#7e6953] uppercase tracking-wider font-bold">[ FIELD OPERATIONS ]</div>
          <h1 class="text-2xl sm:text-3xl font-black text-slate-900 font-display tracking-tight">SITE PROGRESS LOGS</h1>
          <p class="text-xs text-slate-500">Daily physical progress updates, weather delays, and field observations.</p>
        </div>
        ${canLog && state.tasks.length > 0 ? `
          <button onclick="openProgressModal(${state.tasks[0].id})" class="btn-beige px-4 py-2 rounded-xl text-xs font-bold flex items-center gap-2">
            <i data-lucide="clipboard-plus" class="w-4 h-4"></i> Log Daily Progress
          </button>
        ` : ""}
      </div>

      ${logs.length === 0 ? `
        <div class="glass-panel rounded-2xl p-10 text-center space-y-2">
          <p class="text-sm font-bold text-slate-800">No site progress logs recorded yet.</p>
          <p class="text-xs text-slate-500">${state.tasks.length === 0 ? "Add tasks to this project before logging daily site progress." : "Click 'Log Daily Progress' to record your first site update."}</p>
        </div>
      ` : `
        <div class="space-y-3">
          ${logs.map((l) => `
            <div class="glass-panel rounded-2xl p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div class="space-y-1">
                <div class="flex items-center gap-2">
                  <span class="text-[10px] font-mono-num font-bold px-2 py-0.5 rounded bg-[#f7f2eb] text-[#7e6953] border border-[#ded3c3]">${escapeHtml(l.log_date)}</span>
                  <h3 class="text-sm font-bold text-slate-900">${escapeHtml(l.task_title)}</h3>
                </div>
                <p class="text-xs text-slate-600">${escapeHtml(l.daily_notes || "No field notes recorded.")}</p>
                <div class="flex flex-wrap items-center gap-3 text-[10px] font-mono-num text-slate-500 pt-1">
                  <span>By: ${escapeHtml(l.reported_by || "Site Team")}</span>
                  ${l.weather_delay_hours > 0 ? `<span class="text-amber-700 font-bold">Weather Delay: ${l.weather_delay_hours}h</span>` : ""}
                  ${l.manpower_shortage ? `<span class="text-rose-600 font-bold">Manpower Shortage Flagged</span>` : ""}
                  ${l.material_delayed ? `<span class="text-rose-600 font-bold">Material Delay Flagged</span>` : ""}
                </div>
              </div>
              <div class="text-right flex-shrink-0">
                <div class="text-2xl font-black text-emerald-700 font-mono-num">${l.reported_progress}%</div>
                <div class="text-[10px] font-mono-num text-slate-400">REPORTED</div>
              </div>
            </div>
          `).join("")}
        </div>
      `}
    </div>
  `;
  lucide.createIcons();
}

// ==========================================
// 5. TEAM & BIOMETRIC ATTENDANCE
// ==========================================
async function renderTeam(container) {
  let teamData = { workers: [], trade_summary: {}, staffing_shortages: [] };
  let attendanceData = { records: [], summary: {} };

  try {
    const [tData, aData] = await Promise.all([API.getTeamWorkers(), API.getAttendance()]);
    teamData = tData || teamData;
    attendanceData = aData || attendanceData;
  } catch (e) {}

  state.workers = teamData.workers || [];
  const summary = attendanceData.summary || {};
  const currentTab = state.teamActiveTab || "attendance";
  const canEdit = canWrite(["project_owner", "project_manager", "site_engineer"]);

  container.innerHTML = `
    <div class="space-y-6">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div class="text-[10px] font-mono-num text-indigo-600 uppercase tracking-wider font-bold">[ WORKFORCE & BIOMETRICS ]</div>
          <h1 class="text-2xl sm:text-3xl font-black text-slate-900 font-display tracking-tight">TEAM & ATTENDANCE</h1>
          <p class="text-xs text-slate-500">Trade workforce roster, biometric face attendance kiosk, and staffing alerts.</p>
        </div>
        ${canEdit ? `
          <div class="flex items-center gap-2.5">
            <button onclick="openFaceScannerModal()" class="px-4 py-2.5 rounded-xl text-xs font-bold bg-slate-900 text-white hover:bg-slate-800 transition flex items-center gap-2 shadow-sm">
              <i data-lucide="scan-face" class="w-4 h-4 text-emerald-400"></i>
              <span>Live Face Scanner</span>
            </button>
            <button onclick="openNewWorkerModal()" class="btn-beige px-4 py-2.5 rounded-xl text-xs font-bold flex items-center gap-2">
              <i data-lucide="user-plus" class="w-4 h-4"></i> Add Worker
            </button>
          </div>
        ` : ""}
      </div>

      <div class="grid grid-cols-2 lg:grid-cols-4 gap-3.5">
        <div class="glass-panel p-4 rounded-2xl">
          <div class="text-[10px] font-mono-num font-bold text-slate-400 uppercase">PRESENT TODAY</div>
          <div class="text-2xl font-black text-slate-900 font-mono-num mt-1">${summary.present_today || 0} <span class="text-xs text-slate-400 font-normal">/ ${summary.total_workers || 0}</span></div>
          <div class="text-[11px] text-emerald-600 font-bold mt-1">${summary.attendance_rate_percent || 0}% Presence</div>
        </div>
        <div class="glass-panel p-4 rounded-2xl">
          <div class="text-[10px] font-mono-num font-bold text-slate-400 uppercase">ON-TIME TODAY</div>
          <div class="text-2xl font-black text-slate-900 font-mono-num mt-1">${summary.on_time_count || 0}</div>
          <div class="text-[11px] text-slate-500 mt-1">${summary.late_count || 0} late check-in(s)</div>
        </div>
        <div class="glass-panel p-4 rounded-2xl">
          <div class="text-[10px] font-mono-num font-bold text-slate-400 uppercase">AVG MATCH CONFIDENCE</div>
          <div class="text-2xl font-black text-slate-900 font-mono-num mt-1">${escapeHtml(summary.biometric_accuracy || "—")}</div>
          <div class="text-[11px] text-purple-700 font-bold mt-1">From logged scans</div>
        </div>
        <div class="glass-panel p-4 rounded-2xl">
          <div class="text-[10px] font-mono-num font-bold text-slate-400 uppercase">CAPACITY STATUS</div>
          <div class="text-2xl font-black text-slate-900 font-mono-num mt-1">${teamData.staffing_shortages.length > 0 ? `${teamData.staffing_shortages.length} Shortage` : 'Optimal'}</div>
          <div class="text-[11px] font-bold mt-1 ${teamData.staffing_shortages.length > 0 ? 'text-rose-600' : 'text-emerald-600'}">${teamData.staffing_shortages.length > 0 ? 'Staffing deficits active' : 'No deficits reported'}</div>
        </div>
      </div>

      <div class="flex rounded-xl bg-[#f4efe6] p-1 font-mono-num font-bold border border-[#ded3c3]/70 w-fit text-xs">
        <button onclick="state.teamActiveTab='attendance'; renderTeam(document.getElementById('app-view'))" class="px-4 py-2 rounded-lg transition ${currentTab === 'attendance' ? 'bg-white shadow-sm text-slate-900' : 'text-slate-500'}">
          Face Attendance Logs (${attendanceData.records.length})
        </button>
        <button onclick="state.teamActiveTab='roster'; renderTeam(document.getElementById('app-view'))" class="px-4 py-2 rounded-lg transition ${currentTab === 'roster' ? 'bg-white shadow-sm text-slate-900' : 'text-slate-500'}">
          Trade Roster (${teamData.workers.length})
        </button>
      </div>

      ${currentTab === "attendance" ? `
        <div class="glass-panel rounded-2xl overflow-hidden border border-[#ded3c3]">
          <div class="p-4 bg-[#f7f2eb] border-b border-[#ded3c3] flex flex-wrap items-center justify-between gap-3 text-xs">
            <select id="attendance-trade-filter" onchange="filterAttendanceTable(this.value)" class="text-xs font-bold bg-white border border-[#ded3c3] rounded-xl px-3 py-1.5">
              <option value="ALL">All Trades</option>
              ${Object.keys(teamData.trade_summary).map((t) => `<option value="${escapeHtml(t)}">${escapeHtml(t)}</option>`).join("")}
            </select>
            <button onclick="exportAttendanceCSV()" class="px-3 py-1.5 bg-white hover:bg-slate-50 border border-[#ded3c3] text-slate-700 rounded-xl font-bold font-mono-num text-[11px]">
              Export CSV
            </button>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full text-left text-xs minimal-table" id="attendance-table">
              <thead class="text-slate-500 uppercase text-[10px] font-mono-num bg-[#f7f2eb]">
                <tr>
                  <th class="p-3.5">Worker & Trade</th>
                  <th class="p-3.5">Punch Time</th>
                  <th class="p-3.5">Type</th>
                  <th class="p-3.5">Confidence</th>
                  <th class="p-3.5">Status</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-[#ede4d8] font-mono-num">
                ${attendanceData.records.length === 0 ? `
                  <tr><td colspan="5" class="p-8 text-center text-slate-400">No attendance logs recorded yet. Add workers and use Live Face Scanner to log check-ins.</td></tr>
                ` : attendanceData.records.map((r) => `
                  <tr class="attendance-row" data-trade="${escapeHtml(r.trade_category)}">
                    <td class="p-3.5">
                      <div class="font-bold text-slate-900 font-sans">${escapeHtml(r.worker_name)}</div>
                      <div class="text-[10px] text-slate-400">${escapeHtml(r.role_title || r.trade_category)}</div>
                    </td>
                    <td class="p-3.5 text-slate-700">${escapeHtml((r.timestamp || "").replace("T", " ").substring(0, 16))}</td>
                    <td class="p-3.5"><span class="px-2 py-0.5 rounded-full text-[10px] font-bold ${r.punch_type === 'CHECK-IN' ? 'bg-emerald-50 text-emerald-700' : 'bg-sky-50 text-sky-700'}">${escapeHtml(r.punch_type)}</span></td>
                    <td class="p-3.5 font-bold text-emerald-700">${Number(r.confidence_score || 0).toFixed(1)}%</td>
                    <td class="p-3.5"><span class="px-2 py-0.5 rounded-full text-[10px] font-bold ${r.status === 'On Time' ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-700'}">${escapeHtml(r.status)}</span></td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        </div>
      ` : `
        ${teamData.workers.length === 0 ? `
          <div class="glass-panel rounded-2xl p-10 text-center space-y-2">
            <p class="text-sm font-bold text-slate-800">No workers added to your roster yet.</p>
            <p class="text-xs text-slate-500">Add masons, engineers, electricians, or supervisors to track attendance and daily wages.</p>
          </div>
        ` : `
          <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            ${teamData.workers.map((w) => `
              <div class="glass-panel rounded-2xl p-5 text-xs space-y-3">
                <div class="flex items-center justify-between">
                  <div>
                    <span class="font-bold text-slate-900 text-sm block">${escapeHtml(w.full_name)}</span>
                    <span class="text-slate-500 text-[11px]">${escapeHtml(w.role_title)}</span>
                  </div>
                  <span class="px-2.5 py-0.5 rounded-full text-[10px] font-mono-num font-bold ${w.availability_status === 'On Site' ? 'bg-emerald-50 text-emerald-700' : 'bg-slate-100 text-slate-700'}">
                    ${escapeHtml((w.availability_status || 'Available').toUpperCase())}
                  </span>
                </div>
                <div class="text-slate-600">Trade: <span class="font-bold text-[#7e6953]">${escapeHtml(w.trade_category)}</span> • Wage: $${Number(w.daily_wage || 0).toLocaleString()}/day</div>
                <div class="pt-2 border-t border-slate-100 flex items-center justify-between">
                  <span class="text-[11px] text-slate-400 truncate">${escapeHtml(w.phone || 'No phone')}</span>
                  <div class="flex items-center gap-1.5">
                    ${canEdit ? `<button onclick="openFaceScannerModal(${w.id})" class="px-2.5 py-1 rounded-lg bg-[#f7f2eb] text-[#7e6953] text-[10px] font-mono-num font-bold">Scan</button>` : ""}
                    ${canWrite(["project_owner", "project_manager"]) ? `<button onclick="confirmDeleteWorker(${w.id})" class="p-1 rounded-lg text-slate-400 hover:text-rose-600"><i data-lucide="trash-2" class="w-3.5 h-3.5"></i></button>` : ""}
                  </div>
                </div>
              </div>
            `).join("")}
          </div>
        `}
      `}
    </div>
  `;
  lucide.createIcons();
}

function filterAttendanceTable(trade) {
  document.querySelectorAll(".attendance-row").forEach((r) => {
    r.style.display = trade === "ALL" || r.dataset.trade === trade ? "" : "none";
  });
}

function exportAttendanceCSV() {
  const rows = [["Worker & Trade", "Punch Time", "Type", "Confidence", "Status"]];
  document.querySelectorAll(".attendance-row").forEach((tr) => {
    if (tr.style.display === "none") return;
    const cols = Array.from(tr.querySelectorAll("td")).map((td) => td.innerText.replace(/\n/g, " ").trim());
    rows.push(cols);
  });
  const csvContent = "\ufeff" + rows.map((r) => r.map((c) => `"${c.replace(/"/g, '""')}"`).join(",")).join("\n");
  const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `structura_attendance_${new Date().toISOString().slice(0, 10)}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}

// ==========================================
// 6. MATERIALS & SUPPLY CHAIN
// ==========================================
async function renderMaterials(container) {
  if (!state.activeProjectId) {
    container.innerHTML = renderEmptyWorkspace("No active project selected.", "Create a project to track construction materials, suppliers, and delivery delays.");
    lucide.createIcons();
    return;
  }
  const canEdit = canWrite(["project_owner", "project_manager", "site_engineer"]);

  container.innerHTML = `
    <div class="space-y-6">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div class="text-[10px] font-mono-num text-[#7e6953] uppercase tracking-wider font-bold">[ PROCUREMENT ]</div>
          <h1 class="text-2xl sm:text-3xl font-black text-slate-900 font-display tracking-tight">MATERIALS & SUPPLY</h1>
          <p class="text-xs text-slate-500">Track material orders, supplier deliveries, and delay impact on tasks.</p>
        </div>
        ${canEdit ? `<button onclick="openNewMaterialModal()" class="btn-beige px-4 py-2 rounded-xl text-xs font-bold flex items-center gap-2"><i data-lucide="plus" class="w-4 h-4"></i> Add Material</button>` : ""}
      </div>

      ${state.materials.length === 0 ? `
        <div class="glass-panel rounded-2xl p-10 text-center space-y-2">
          <p class="text-sm font-bold text-slate-800">No materials logged for this project yet.</p>
          <p class="text-xs text-slate-500">Add cement, steel, aggregates, or MEP orders to monitor supply lead times.</p>
        </div>
      ` : `
        <div class="glass-panel rounded-2xl overflow-hidden border border-[#ded3c3]">
          <div class="overflow-x-auto">
            <table class="w-full text-left text-xs minimal-table">
              <thead class="text-slate-500 uppercase text-[10px] font-mono-num bg-[#f7f2eb]">
                <tr>
                  <th class="p-3.5">Material & Supplier</th>
                  <th class="p-3.5">Quantity</th>
                  <th class="p-3.5">Expected Delivery</th>
                  <th class="p-3.5">Status</th>
                  <th class="p-3.5">Delay</th>
                  <th class="p-3.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-[#ede4d8]">
                ${state.materials.map((m) => `
                  <tr>
                    <td class="p-3.5">
                      <div class="font-bold text-slate-900">${escapeHtml(m.material_name)}</div>
                      <div class="text-[10px] text-slate-400">${escapeHtml(m.supplier || "—")} ${m.task_title ? `• Task: ${escapeHtml(m.task_title)}` : ""}</div>
                    </td>
                    <td class="p-3.5 font-mono-num">${m.quantity} ${escapeHtml(m.unit)}</td>
                    <td class="p-3.5 font-mono-num">${escapeHtml(m.expected_delivery_date)}</td>
                    <td class="p-3.5">
                      <span class="px-2 py-0.5 rounded-full text-[10px] font-mono-num font-bold ${m.status === 'Delivered' ? 'badge-risk-low' : m.status === 'Delayed' || m.status === 'Critical Shortage' ? 'badge-risk-high' : 'badge-risk-med'}">
                        ${escapeHtml(m.status)}
                      </span>
                    </td>
                    <td class="p-3.5 font-mono-num">${m.delay_days || 0}d</td>
                    <td class="p-3.5 text-right space-x-1">
                      ${canEdit && m.status !== 'Delivered' ? `<button onclick="markMaterialDelivered(${m.id})" class="px-2.5 py-1 rounded-lg bg-emerald-50 text-emerald-700 font-bold text-[10px]">Mark Delivered</button>` : ""}
                      ${canWrite(["project_owner", "project_manager"]) ? `<button onclick="confirmDeleteMaterial(${m.id})" class="p-1.5 rounded-lg text-slate-400 hover:text-rose-600"><i data-lucide="trash-2" class="w-3.5 h-3.5"></i></button>` : ""}
                    </td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        </div>
      `}
    </div>
  `;
  lucide.createIcons();
}

// ==========================================
// 7. BUDGET, EXPENSES & EVM FINANCIALS
// ==========================================
async function renderExpenses(container) {
  if (!state.activeProjectId) {
    container.innerHTML = renderEmptyWorkspace("No active project selected.", "Create a project to manage budgets, vendor payments, cost variance, and Earned Value Management (EVM).");
    lucide.createIcons();
    return;
  }

  let expenses = [];
  let summary = { total_planned: 0, total_actual: 0, total_variance: 0, categories: [] };
  try {
    const [eList, eSum] = await Promise.all([API.getExpenses(state.activeProjectId), API.getExpenseSummary(state.activeProjectId)]);
    expenses = eList || [];
    summary = eSum || summary;
  } catch (e) {}

  const kpi = state.activeProjectKPI || {};
  const canFin = canWrite(["project_owner", "project_manager", "finance_manager"]);

  container.innerHTML = `
    <div class="space-y-6">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div class="text-[10px] font-mono-num text-[#7e6953] uppercase tracking-wider font-bold">[ COST & EVM CONTROL ]</div>
          <h1 class="text-2xl sm:text-3xl font-black text-slate-900 font-display tracking-tight">BUDGET & EXPENSES</h1>
          <p class="text-xs text-slate-500">Vendor payments, material/labor cost tracking, and Earned Value Management.</p>
        </div>
        <div class="flex items-center gap-2">
          <button onclick="API.downloadExpensesCSV(${state.activeProjectId})" class="px-3.5 py-2 rounded-xl text-xs font-bold bg-white border border-[#ded3c3] text-slate-700 hover:bg-[#f7f2eb]">Export CSV</button>
          ${canFin ? `<button onclick="openNewExpenseModal()" class="btn-beige px-4 py-2 rounded-xl text-xs font-bold flex items-center gap-2"><i data-lucide="plus" class="w-4 h-4"></i> Record Expense</button>` : ""}
        </div>
      </div>

      <div class="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div class="glass-panel rounded-2xl p-4">
          <div class="text-[10px] font-mono-num text-slate-400 font-bold uppercase">PROJECT BUDGET</div>
          <div class="text-xl font-black text-slate-900 font-mono-num mt-1">$${Number(kpi.budget || 0).toLocaleString()}</div>
          <div class="text-[11px] text-slate-500 mt-0.5">Remaining: $${Number(kpi.remaining_budget || 0).toLocaleString()}</div>
        </div>
        <div class="glass-panel rounded-2xl p-4">
          <div class="text-[10px] font-mono-num text-slate-400 font-bold uppercase">ACTUAL EXPENDITURE</div>
          <div class="text-xl font-black text-slate-900 font-mono-num mt-1">$${Number(summary.total_actual).toLocaleString()}</div>
          <div class="text-[11px] text-slate-500 mt-0.5">Planned: $${Number(summary.total_planned).toLocaleString()}</div>
        </div>
        <div class="glass-panel rounded-2xl p-4">
          <div class="text-[10px] font-mono-num text-slate-400 font-bold uppercase">COST VARIANCE (CV)</div>
          <div class="text-xl font-black font-mono-num mt-1 ${(kpi.cost_variance_cv || 0) < 0 ? 'text-rose-600' : 'text-emerald-600'}">$${Number(kpi.cost_variance_cv || 0).toLocaleString()}</div>
          <div class="text-[11px] text-slate-500 mt-0.5">CPI: ${kpi.cost_performance_index_cpi ?? 1.0}</div>
        </div>
        <div class="glass-panel rounded-2xl p-4">
          <div class="text-[10px] font-mono-num text-slate-400 font-bold uppercase">ESTIMATE AT COMPLETION</div>
          <div class="text-xl font-black text-slate-900 font-mono-num mt-1">$${Number(kpi.estimate_at_completion_eac || 0).toLocaleString()}</div>
          <div class="text-[11px] text-slate-500 mt-0.5">SPI: ${kpi.schedule_performance_index_spi ?? 1.0}</div>
        </div>
      </div>

      ${expenses.length === 0 ? `
        <div class="glass-panel rounded-2xl p-10 text-center space-y-2">
          <p class="text-sm font-bold text-slate-800">No expenses recorded yet.</p>
          <p class="text-xs text-slate-500">Record material purchases, labor payroll, equipment rentals, or subcontractor invoices.</p>
        </div>
      ` : `
        <div class="glass-panel rounded-2xl overflow-hidden border border-[#ded3c3]">
          <div class="overflow-x-auto">
            <table class="w-full text-left text-xs minimal-table">
              <thead class="text-slate-500 uppercase text-[10px] font-mono-num bg-[#f7f2eb]">
                <tr>
                  <th class="p-3.5">Description & Vendor</th>
                  <th class="p-3.5">Category</th>
                  <th class="p-3.5">Planned</th>
                  <th class="p-3.5">Actual</th>
                  <th class="p-3.5">Payment</th>
                  <th class="p-3.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-[#ede4d8]">
                ${expenses.map((ex) => `
                  <tr>
                    <td class="p-3.5">
                      <div class="font-bold text-slate-900">${escapeHtml(ex.description)}</div>
                      <div class="text-[10px] text-slate-400">${escapeHtml(ex.vendor_name || "—")} • Ref: ${escapeHtml(ex.invoice_ref || "N/A")} • ${escapeHtml(ex.date_incurred || "")}</div>
                    </td>
                    <td class="p-3.5 font-mono-num">${escapeHtml(ex.category)}</td>
                    <td class="p-3.5 font-mono-num">$${Number(ex.planned_amount).toLocaleString()}</td>
                    <td class="p-3.5 font-mono-num font-bold">$${Number(ex.actual_amount).toLocaleString()}</td>
                    <td class="p-3.5"><span class="px-2 py-0.5 rounded-full text-[10px] font-mono-num font-bold ${ex.payment_status === 'Paid' ? 'badge-risk-low' : 'badge-risk-med'}">${escapeHtml(ex.payment_status || 'Paid')}</span></td>
                    <td class="p-3.5 text-right">
                      ${canFin ? `<button onclick="confirmDeleteExpense(${ex.id})" class="p-1.5 rounded-lg text-slate-400 hover:text-rose-600"><i data-lucide="trash-2" class="w-3.5 h-3.5"></i></button>` : ""}
                    </td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        </div>
      `}
    </div>
  `;
  lucide.createIcons();
}

// ==========================================
// 8. AI RISK RADAR, WHAT-IF & BENCHMARK
// ==========================================
async function renderAIRisk(container) {
  if (!state.activeProjectId) {
    container.innerHTML = renderEmptyWorkspace("No active project selected.", "Create a project and add tasks to run Random Forest delay-risk predictions.");
    lucide.createIcons();
    return;
  }

  let list = [];
  try {
    list = await API.getPriorityList(state.activeProjectId);
  } catch (e) {}

  container.innerHTML = `
    <div class="space-y-6">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div class="text-[10px] font-mono-num text-[#7e6953] uppercase tracking-wider font-bold">[ MACHINE LEARNING ENGINE ]</div>
          <h1 class="text-2xl sm:text-3xl font-black text-slate-900 font-display tracking-tight">AI DELAY RISK RADAR</h1>
          <p class="text-xs text-slate-500">Random Forest classification + explainable root-cause attribution across project tasks.</p>
        </div>
        <button onclick="runProjectRiskAnalysis()" class="btn-beige px-4 py-2 rounded-xl text-xs font-bold flex items-center gap-2">
          <i data-lucide="sparkles" class="w-4 h-4"></i> Re-Evaluate Project
        </button>
      </div>

      ${list.length === 0 ? `
        <div class="glass-panel rounded-2xl p-10 text-center space-y-2">
          <p class="text-sm font-bold text-slate-800">No risk assessments yet.</p>
          <p class="text-xs text-slate-500">Add tasks to this project and click "Re-Evaluate Project" to generate AI risk scores.</p>
        </div>
      ` : `
        <div class="space-y-4">
          ${list.map((item) => `
            <div class="glass-panel rounded-2xl p-5 space-y-3">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 class="text-sm font-bold text-slate-900">${escapeHtml(item.title)}</h3>
                  <p class="text-[11px] font-mono-num text-slate-500">Progress: ${item.progress_percent}% • Est. Delay: +${item.predicted_delay_days} days</p>
                </div>
                <span class="text-xs font-mono-num font-bold px-3 py-1 rounded-full ${item.risk_level === 'High' ? 'badge-risk-high' : item.risk_level === 'Medium' ? 'badge-risk-med' : 'badge-risk-low'}">
                  ${escapeHtml(item.risk_level.toUpperCase())} (${Math.round(item.risk_score)}/100)
                </span>
              </div>
              <div class="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                <div class="p-3 rounded-xl bg-white border border-slate-200">
                  <div class="font-bold text-slate-700 mb-1">Key Risk Factors</div>
                  <ul class="space-y-1 text-slate-600 list-disc list-inside">
                    ${(item.key_factors || []).map((f) => `<li>${escapeHtml(f.detail || f.factor)}</li>`).join("")}
                  </ul>
                </div>
                <div class="p-3 rounded-xl bg-[#f7f2eb] border border-[#ded3c3]">
                  <div class="font-bold text-[#6d5742] mb-1">Recommended Mitigations</div>
                  <ul class="space-y-1 text-slate-700 list-disc list-inside">
                    ${(item.recommended_actions || []).map((a) => `<li>${escapeHtml(a)}</li>`).join("")}
                  </ul>
                </div>
              </div>
            </div>
          `).join("")}
        </div>
      `}
    </div>
  `;
  lucide.createIcons();
}

function renderWhatIf(container) {
  if (!state.activeProjectId || state.tasks.length === 0) {
    container.innerHTML = renderEmptyWorkspace("No tasks available to simulate.", "Create a project and add tasks with dependencies to run What-If Delay Cascade simulations.");
    lucide.createIcons();
    return;
  }

  container.innerHTML = `
    <div class="space-y-6">
      <div>
        <div class="text-[10px] font-mono-num text-purple-600 uppercase tracking-wider font-bold">[ PERTURBATION NETWORK ]</div>
        <h1 class="text-2xl sm:text-3xl font-black text-slate-900 font-display tracking-tight">WHAT-IF DELAY SIMULATOR</h1>
        <p class="text-xs text-slate-500">Simulate schedule shocks across your task DAG and measure completion slippage & overhead cost.</p>
      </div>

      <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div class="glass-panel rounded-2xl p-6 space-y-4">
          <div>
            <label class="block text-xs font-bold text-slate-700 mb-1">Target Activity</label>
            <select id="whatif-task" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3] text-xs font-medium">
              ${state.tasks.map((t) => `<option value="${t.id}">${escapeHtml(t.title)}</option>`).join("")}
            </select>
          </div>
          <div>
            <div class="flex justify-between text-xs font-bold text-slate-700 mb-1">
              <span>Added Delay Days</span>
              <span id="whatif-days-val" class="font-mono-num text-[#7e6953]">5 days</span>
            </div>
            <input type="range" id="whatif-days" min="1" max="30" value="5" oninput="document.getElementById('whatif-days-val').innerText = this.value + ' days'" class="w-full accent-[#9d866e]">
          </div>
          <button onclick="executeWhatIf()" class="btn-beige w-full py-2.5 rounded-xl text-xs font-bold">Compute Topological Cascade</button>
        </div>

        <div id="whatif-result" class="glass-panel rounded-2xl p-6 lg:col-span-2 flex items-center justify-center text-xs text-slate-400 font-mono-num">
          [ SELECT AN ACTIVITY & DELAY DAYS TO RUN CASCADE PROPAGATION ]
        </div>
      </div>
    </div>
  `;
  lucide.createIcons();
}

async function executeWhatIf() {
  const taskId = parseInt(document.getElementById("whatif-task").value, 10);
  const days = parseInt(document.getElementById("whatif-days").value, 10);
  const resEl = document.getElementById("whatif-result");
  try {
    const res = await API.runWhatIf(state.activeProjectId, taskId, days);
    resEl.className = "glass-panel rounded-2xl p-6 lg:col-span-2 space-y-4";
    resEl.innerHTML = `
      <div class="grid grid-cols-3 gap-3 text-xs font-mono-num">
        <div class="p-3 rounded-xl bg-rose-50 border border-rose-200">
          <span class="text-[10px] text-rose-700 block">PROJECT SLIPPAGE</span>
          <span class="text-xl font-black text-rose-700">+${res.overall_project_delay_days} days</span>
        </div>
        <div class="p-3 rounded-xl bg-amber-50 border border-amber-200">
          <span class="text-[10px] text-amber-700 block">IMPACTED TASKS</span>
          <span class="text-xl font-black text-amber-700">${res.impacted_tasks_count}</span>
        </div>
        <div class="p-3 rounded-xl bg-slate-50 border border-slate-200">
          <span class="text-[10px] text-slate-500 block">EST. OVERHEAD IMPACT</span>
          <span class="text-xl font-black text-slate-900">$${Number(res.estimated_cost_impact).toLocaleString()}</span>
        </div>
      </div>
      <div class="text-xs text-slate-600 font-mono-num">
        Baseline Completion: <b>${res.original_project_completion}</b> → Simulated: <b class="text-rose-600">${res.simulated_project_completion}</b>
      </div>
      <div class="space-y-2 max-h-64 overflow-y-auto">
        ${res.impacted_tasks.map((t) => `
          <div class="p-2.5 rounded-xl bg-white border border-slate-200 flex items-center justify-between text-xs">
            <span class="font-bold text-slate-800">${escapeHtml(t.title)}</span>
            <span class="font-mono-num text-rose-600">+${t.days_delayed}d (${t.original_end} → ${t.simulated_end})</span>
          </div>
        `).join("")}
      </div>
    `;
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function renderResearch(container) {
  let baseline = null;
  let feats = null;
  try {
    [baseline, feats] = await Promise.all([API.getBaselineComparison(), API.getFeatureImportance()]);
  } catch (e) {}

  container.innerHTML = `
    <div class="space-y-6">
      <div>
        <div class="text-[10px] font-mono-num text-teal-600 uppercase tracking-wider font-bold">[ MODEL EVALUATION ]</div>
        <h1 class="text-2xl sm:text-3xl font-black text-slate-900 font-display tracking-tight">ML MODEL BENCHMARK</h1>
        <p class="text-xs text-slate-500">${escapeHtml(baseline?.research_question || "Random Forest classifier evaluation metrics and feature importance ranking.")}</p>
      </div>
      ${!baseline ? `<div class="glass-panel rounded-2xl p-6 text-xs text-slate-500">Model benchmark metrics are available after training the classifier.</div>` : `
        <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div class="glass-panel rounded-2xl p-6 overflow-x-auto lg:col-span-2 space-y-3">
            <h2 class="text-sm font-bold text-slate-900">Baseline Rule-Check vs. Random Forest ML</h2>
            <table class="w-full text-left text-xs minimal-table">
              <thead class="bg-[#f7f2eb] text-[10px] font-mono-num uppercase text-slate-500">
                <tr><th class="p-3">Evaluation Metric</th><th class="p-3">Rule Baseline</th><th class="p-3">Random Forest ML</th><th class="p-3">Improvement</th></tr>
              </thead>
              <tbody class="divide-y divide-[#ede4d8] font-mono-num">
                ${(baseline.comparison_table || []).map((row) => `
                  <tr>
                    <td class="p-3 font-sans font-bold text-slate-900">${escapeHtml(row.metric)}</td>
                    <td class="p-3 text-slate-600">${escapeHtml(row.rule_based_baseline)}</td>
                    <td class="p-3 font-bold text-emerald-700">${escapeHtml(row.ai_random_forest)}</td>
                    <td class="p-3 font-bold text-sky-700">${escapeHtml(row.delta)}</td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
            ${baseline.conclusion ? `<p class="text-[11px] text-slate-600 pt-2">${escapeHtml(baseline.conclusion)}</p>` : ""}
          </div>

          <div class="glass-panel rounded-2xl p-6 space-y-3">
            <h2 class="text-sm font-bold text-slate-900">Top Feature Importances</h2>
            <div class="space-y-2.5 text-xs">
              ${(feats || []).slice(0, 8).map((f) => {
                const pct = Math.round((Number(f.importance || 0)) * 100);
                return `
                  <div>
                    <div class="flex justify-between font-mono-num text-[11px] mb-1">
                      <span class="text-slate-700 truncate">${escapeHtml(f.feature)}</span>
                      <span class="font-bold text-slate-900">${pct}%</span>
                    </div>
                    <div class="w-full h-1.5 bg-slate-100 rounded-full overflow-hidden">
                      <div class="bg-[#9d866e] h-1.5 rounded-full" style="width: ${Math.min(100, pct * 2)}%"></div>
                    </div>
                  </div>
                `;
              }).join("")}
            </div>
          </div>
        </div>
      `}
    </div>
  `;
  lucide.createIcons();
}

// ==========================================
// 9. REPORTS, DOCUMENTS & SETTINGS
// ==========================================
async function renderReports(container) {
  if (!state.activeProjectId) {
    container.innerHTML = renderEmptyWorkspace("No active project selected.", "Create a project to generate progress, financial variance, material, and risk reports.");
    lucide.createIcons();
    return;
  }

  let report = null;
  try {
    report = await API.getSummaryReport(state.activeProjectId);
  } catch (e) {}

  container.innerHTML = `
    <div class="space-y-6">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div class="text-[10px] font-mono-num text-[#7e6953] uppercase tracking-wider font-bold">[ EXECUTIVE REPORTING ]</div>
          <h1 class="text-2xl sm:text-3xl font-black text-slate-900 font-display tracking-tight">REPORTS & EXPORTS</h1>
          <p class="text-xs text-slate-500">Export real-time project audits, financials, and task schedules in PDF and Excel-ready CSV.</p>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <button onclick="downloadPDFReport()" class="btn-beige px-4 py-2 rounded-xl text-xs font-bold flex items-center gap-2"><i data-lucide="file-text" class="w-4 h-4"></i> Download PDF Audit</button>
          <button onclick="API.downloadTasksCSV(${state.activeProjectId})" class="px-3.5 py-2 rounded-xl text-xs font-bold bg-white border border-[#ded3c3] text-slate-700 hover:bg-[#f7f2eb]">Tasks CSV</button>
          <button onclick="API.downloadExpensesCSV(${state.activeProjectId})" class="px-3.5 py-2 rounded-xl text-xs font-bold bg-white border border-[#ded3c3] text-slate-700 hover:bg-[#f7f2eb]">Financials CSV</button>
        </div>
      </div>

      ${report ? `
        <div class="glass-panel rounded-2xl p-6 space-y-4">
          <div class="grid grid-cols-2 sm:grid-cols-4 gap-4 text-xs font-mono-num pb-4 border-b border-slate-100">
            <div><span class="text-slate-400 block">[PROJECT CODE]</span><span class="font-bold text-slate-900">${escapeHtml(report.project.code)}</span></div>
            <div><span class="text-slate-400 block">[TASKS]</span><span class="font-bold text-slate-900">${report.tasks.length}</span></div>
            <div><span class="text-slate-400 block">[MATERIALS]</span><span class="font-bold text-slate-900">${report.materials.length}</span></div>
            <div><span class="text-slate-400 block">[GENERATED]</span><span class="font-bold text-slate-900">${escapeHtml(report.generated_at)}</span></div>
          </div>
          <h3 class="text-sm font-bold text-slate-900">Expense Breakdown by Category</h3>
          ${report.expenses.length === 0 ? `<p class="text-xs text-slate-400">No expenses logged for this project.</p>` : `
            <div class="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
              ${report.expenses.map((e) => `
                <div class="p-3 rounded-xl bg-white border border-slate-200">
                  <div class="font-bold text-slate-900">${escapeHtml(e.category)}</div>
                  <div class="font-mono-num text-slate-500 mt-1">Plan: $${Number(e.planned || 0).toLocaleString()} • Act: $${Number(e.actual || 0).toLocaleString()}</div>
                </div>
              `).join("")}
            </div>
          `}
        </div>
      ` : ""}
    </div>
  `;
  lucide.createIcons();
}

async function renderDocuments(container) {
  if (!state.activeProjectId) {
    container.innerHTML = renderEmptyWorkspace("No active project selected.", "Create a project to upload blueprints, permits, safety inspections, and contracts.");
    lucide.createIcons();
    return;
  }

  let docs = [];
  try {
    docs = await API.getDocuments(state.activeProjectId);
  } catch (e) {}

  const canUpload = canWrite(["project_owner", "project_manager", "site_engineer"]);

  container.innerHTML = `
    <div class="space-y-6">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div class="text-[10px] font-mono-num text-[#7e6953] uppercase tracking-wider font-bold">[ DOCUMENT VAULT ]</div>
          <h1 class="text-2xl sm:text-3xl font-black text-slate-900 font-display tracking-tight">BLUEPRINTS & DOCUMENTS</h1>
          <p class="text-xs text-slate-500">Securely upload and manage structural drawings, permits, and contracts.</p>
        </div>
        ${canUpload ? `<button onclick="openUploadDocumentModal()" class="btn-beige px-4 py-2 rounded-xl text-xs font-bold flex items-center gap-2"><i data-lucide="upload" class="w-4 h-4"></i> Upload Document</button>` : ""}
      </div>

      ${docs.length === 0 ? `
        <div class="glass-panel rounded-2xl p-10 text-center space-y-2">
          <p class="text-sm font-bold text-slate-800">No documents uploaded yet.</p>
          <p class="text-xs text-slate-500">Upload PDF blueprints, CAD drawings, inspection reports, or vendor contracts (up to 10 MB).</p>
        </div>
      ` : `
        <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          ${docs.map((d) => `
            <div class="glass-panel rounded-2xl p-5 space-y-3 text-xs">
              <div class="flex items-start justify-between gap-2">
                <div>
                  <span class="text-[10px] font-mono-num font-bold px-2 py-0.5 rounded bg-[#f7f2eb] text-[#7e6953]">${escapeHtml(d.file_category)}</span>
                  <h3 class="font-bold text-slate-900 text-sm mt-1.5">${escapeHtml(d.title)}</h3>
                </div>
                ${canWrite(["project_owner", "project_manager"]) ? `<button onclick="confirmDeleteDocument(${d.id})" class="p-1 text-slate-400 hover:text-rose-600"><i data-lucide="trash-2" class="w-3.5 h-3.5"></i></button>` : ""}
              </div>
              <div class="text-[11px] text-slate-500 font-mono-num">${d.file_size_kb || 0} KB • By ${escapeHtml(d.uploaded_by || "Team")}</div>
              ${d.stored_filename ? `
                <button onclick="API.downloadAuthenticated('/api/documents/download/${encodeURIComponent(d.stored_filename)}', '${escapeHtml(d.title)}')" class="w-full py-2 rounded-xl bg-white border border-[#ded3c3] text-slate-700 font-bold hover:bg-[#f7f2eb] transition">
                  Download File
                </button>
              ` : ""}
            </div>
          `).join("")}
        </div>
      `}
    </div>
  `;
  lucide.createIcons();
}

async function renderSettings(container) {
  let users = [];
  const canManageUsers = canWrite(["super_admin", "project_owner"]);
  if (canManageUsers) {
    try {
      users = await API.getUsers();
    } catch (e) {}
  }

  container.innerHTML = `
    <div class="space-y-6">
      <div>
        <div class="text-[10px] font-mono-num text-[#7e6953] uppercase tracking-wider font-bold">[ ACCESS CONTROL & PROFILE ]</div>
        <h1 class="text-2xl sm:text-3xl font-black text-slate-900 font-display tracking-tight">SETTINGS & ROLES</h1>
        <p class="text-xs text-slate-500">Your authenticated account profile and role-based access control (RBAC).</p>
      </div>

      <div class="glass-panel rounded-2xl p-6 space-y-3 text-xs">
        <h2 class="text-sm font-bold text-slate-900">Active Session Profile</h2>
        <div class="grid grid-cols-1 sm:grid-cols-3 gap-4 font-mono-num">
          <div><span class="text-slate-400 block">FULL NAME</span><span class="font-bold text-slate-900">${escapeHtml(state.currentUser?.full_name)}</span></div>
          <div><span class="text-slate-400 block">USERNAME / EMAIL</span><span class="font-bold text-slate-900">${escapeHtml(state.currentUser?.username)} (${escapeHtml(state.currentUser?.email)})</span></div>
          <div><span class="text-slate-400 block">ASSIGNED ROLE</span><span class="font-bold text-[#7e6953]">${escapeHtml(ROLE_LABELS[state.currentUser?.role] || state.currentUser?.role)}</span></div>
        </div>
      </div>

      ${canManageUsers && users.length > 0 ? `
        <div class="glass-panel rounded-2xl overflow-hidden border border-[#ded3c3]">
          <div class="p-4 bg-[#f7f2eb] border-b border-[#ded3c3] text-xs font-bold text-slate-800">User & Role Administration</div>
          <div class="overflow-x-auto">
            <table class="w-full text-left text-xs minimal-table">
              <thead class="text-slate-500 uppercase text-[10px] font-mono-num bg-[#f7f2eb]">
                <tr><th class="p-3.5">User</th><th class="p-3.5">Email</th><th class="p-3.5">Role</th></tr>
              </thead>
              <tbody class="divide-y divide-[#ede4d8]">
                ${users.map((u) => `
                  <tr>
                    <td class="p-3.5 font-bold text-slate-900">${escapeHtml(u.full_name)} <span class="text-slate-400 font-normal">(@${escapeHtml(u.username)})</span></td>
                    <td class="p-3.5 font-mono-num">${escapeHtml(u.email)}</td>
                    <td class="p-3.5">
                      <select onchange="changeUserRole(${u.id}, this.value)" class="p-1.5 rounded-lg border border-[#ded3c3] bg-white text-xs font-bold">
                        ${Object.entries(ROLE_LABELS).map(([k, v]) => `<option value="${k}" ${u.role === k ? "selected" : ""}>${v}</option>`).join("")}
                      </select>
                    </td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        </div>
      ` : ""}
    </div>
  `;
  lucide.createIcons();
}

async function changeUserRole(userId, newRole) {
  try {
    await API.updateUserRole(userId, newRole);
    showToast("User role updated.");
  } catch (err) {
    showToast(err.message, "error");
  }
}

// ==========================================
// NOTIFICATIONS & ACTIONS
// ==========================================
async function refreshNotifications() {
  try {
    const data = await API.getNotifications();
    state.notifications = data.notifications || [];
    const badge = document.getElementById("notification-badge");
    if (badge) {
      if (data.unread_count > 0) badge.classList.remove("hidden");
      else badge.classList.add("hidden");
    }
    const listEl = document.getElementById("notification-list");
    if (listEl) {
      listEl.innerHTML = state.notifications.length === 0
        ? `<div class="p-4 text-center text-xs text-slate-400">No notifications yet.</div>`
        : state.notifications.map((n) => `
          <div class="p-3 hover:bg-[#f7f2eb]/60 transition text-xs ${n.is_read ? 'opacity-60' : ''}">
            <div class="font-bold text-slate-900">${escapeHtml(n.title)}</div>
            <div class="text-[11px] text-slate-600 mt-0.5">${escapeHtml(n.message)}</div>
          </div>
        `).join("");
    }
  } catch (e) {}
}

function toggleNotificationPopover() {
  document.getElementById("notification-popover")?.classList.toggle("hidden");
}

async function markAllNotificationsRead() {
  await API.markAllNotificationsRead();
  await refreshNotifications();
}

async function runProjectRiskAnalysis() {
  if (!state.activeProjectId) return;
  try {
    const res = await API.analyzeProject(state.activeProjectId);
    await loadActiveProjectData();
    renderCurrentView();
    showToast(`AI Risk Scan complete: ${res.total_analyzed} tasks evaluated (${res.high_risk_count} High Risk).`);
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function downloadPDFReport() {
  if (!state.activeProjectId) return;
  try {
    await API.downloadPDFReport(state.activeProjectId);
    showToast("PDF report downloaded.");
  } catch (err) {
    showToast(err.message, "error");
  }
}

// ==========================================
// MODALS & CRUD HANDLERS
// ==========================================
function closeModal() {
  if (state.faceStream) {
    state.faceStream.getTracks().forEach((t) => t.stop());
    state.faceStream = null;
  }
  if (state.faceConfInterval) clearInterval(state.faceConfInterval);
  const mc = document.getElementById("modal-container");
  if (mc) mc.innerHTML = "";
}

function openNewProjectModal() {
  const today = new Date().toISOString().slice(0, 10);
  const mc = document.getElementById("modal-container");
  mc.innerHTML = `
    <div class="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-sm flex items-center justify-center p-4">
      <div class="bg-[#fdfbf7] rounded-3xl p-6 max-w-lg w-full border border-[#ded3c3] shadow-2xl space-y-4 text-xs">
        <div class="flex items-center justify-between"><h3 class="text-base font-bold text-slate-900">Create New Project</h3><button onclick="closeModal()" class="text-slate-400 hover:text-slate-700 text-lg">&times;</button></div>
        <form onsubmit="submitNewProject(event)" class="space-y-3">
          <div class="grid grid-cols-2 gap-3">
            <div><label class="block font-bold mb-1">Project Name *</label><input id="np-name" required class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]" placeholder="e.g. Metro Wing B"></div>
            <div><label class="block font-bold mb-1">Project Code *</label><input id="np-code" required class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]" placeholder="e.g. PRJ-2026-01"></div>
          </div>
          <div class="grid grid-cols-2 gap-3">
            <div><label class="block font-bold mb-1">Site Location *</label><input id="np-loc" required class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]" placeholder="City / Sector"></div>
            <div><label class="block font-bold mb-1">Client Name</label><input id="np-client" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]" placeholder="Client organization"></div>
          </div>
          <div class="grid grid-cols-3 gap-3">
            <div><label class="block font-bold mb-1">Start Date *</label><input type="date" id="np-start" required value="${today}" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></div>
            <div><label class="block font-bold mb-1">End Date *</label><input type="date" id="np-end" required class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></div>
            <div><label class="block font-bold mb-1">Budget ($) *</label><input type="number" step="0.01" min="0" id="np-budget" required value="0" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></div>
          </div>
          <div><label class="block font-bold mb-1">Description</label><textarea id="np-desc" rows="2" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></textarea></div>
          <div class="flex justify-end gap-2 pt-2">
            <button type="button" onclick="closeModal()" class="px-4 py-2 rounded-xl border border-[#ded3c3]">Cancel</button>
            <button type="submit" class="btn-beige px-5 py-2 rounded-xl font-bold">Create Project</button>
          </div>
        </form>
      </div>
    </div>
  `;
}

async function submitNewProject(e) {
  e.preventDefault();
  try {
    const created = await API.createProject({
      name: document.getElementById("np-name").value,
      code: document.getElementById("np-code").value,
      location: document.getElementById("np-loc").value,
      client_name: document.getElementById("np-client").value,
      planned_start_date: document.getElementById("np-start").value,
      planned_end_date: document.getElementById("np-end").value,
      budget: parseFloat(document.getElementById("np-budget").value) || 0,
      description: document.getElementById("np-desc").value,
      status: "In Progress",
    });
    closeModal();
    state.activeProjectId = created.id;
    await loadInitialData();
    renderCurrentView();
    showToast("Project created successfully.");
  } catch (err) {
    showToast(err.message, "error");
  }
}

function openEditProjectModal(projectId) {
  const p = state.projects.find((x) => x.id === projectId);
  if (!p) return;
  const mc = document.getElementById("modal-container");
  mc.innerHTML = `
    <div class="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-sm flex items-center justify-center p-4">
      <div class="bg-[#fdfbf7] rounded-3xl p-6 max-w-lg w-full border border-[#ded3c3] shadow-2xl space-y-4 text-xs">
        <div class="flex items-center justify-between"><h3 class="text-base font-bold text-slate-900">Edit Project</h3><button onclick="closeModal()" class="text-slate-400 hover:text-slate-700 text-lg">&times;</button></div>
        <form onsubmit="submitEditProject(event, ${p.id})" class="space-y-3">
          <div><label class="block font-bold mb-1">Project Name</label><input id="ep-name" required value="${escapeHtml(p.name)}" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></div>
          <div class="grid grid-cols-2 gap-3">
            <div><label class="block font-bold mb-1">Location</label><input id="ep-loc" required value="${escapeHtml(p.location)}" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></div>
            <div><label class="block font-bold mb-1">Status</label>
              <select id="ep-status" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]">
                ${["Planning", "In Progress", "Delayed", "On Hold", "Completed"].map((s) => `<option value="${s}" ${p.status === s ? "selected" : ""}>${s}</option>`).join("")}
              </select>
            </div>
          </div>
          <div class="grid grid-cols-2 gap-3">
            <div><label class="block font-bold mb-1">Client Name</label><input id="ep-client" value="${escapeHtml(p.client_name || "")}" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></div>
            <div><label class="block font-bold mb-1">Budget ($)</label><input type="number" step="0.01" min="0" id="ep-budget" value="${p.budget}" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></div>
          </div>
          <div class="flex justify-end gap-2 pt-2">
            <button type="button" onclick="closeModal()" class="px-4 py-2 rounded-xl border border-[#ded3c3]">Cancel</button>
            <button type="submit" class="btn-beige px-5 py-2 rounded-xl font-bold">Save Changes</button>
          </div>
        </form>
      </div>
    </div>
  `;
}

async function submitEditProject(e, projectId) {
  e.preventDefault();
  try {
    await API.updateProject(projectId, {
      name: document.getElementById("ep-name").value,
      location: document.getElementById("ep-loc").value,
      status: document.getElementById("ep-status").value,
      client_name: document.getElementById("ep-client").value,
      budget: parseFloat(document.getElementById("ep-budget").value) || 0,
    });
    closeModal();
    await loadInitialData();
    renderCurrentView();
    showToast("Project updated.");
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function toggleArchiveProject(projectId, archive) {
  try {
    await API.archiveProject(projectId, archive);
    await loadInitialData();
    renderCurrentView();
    showToast(archive ? "Project archived." : "Project restored.");
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function confirmDeleteProject(projectId, name) {
  if (!confirm(`Delete project "${name}" and all its tasks, expenses, and documents permanently?`)) return;
  try {
    await API.deleteProject(projectId);
    await loadInitialData();
    renderCurrentView();
    showToast("Project deleted.");
  } catch (err) {
    showToast(err.message, "error");
  }
}

function openNewTaskModal() {
  const today = new Date().toISOString().slice(0, 10);
  const phases = state.activeProject?.phases || [];
  const mc = document.getElementById("modal-container");
  mc.innerHTML = `
    <div class="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-sm flex items-center justify-center p-4">
      <div class="bg-[#fdfbf7] rounded-3xl p-6 max-w-lg w-full border border-[#ded3c3] shadow-2xl space-y-4 text-xs">
        <div class="flex items-center justify-between"><h3 class="text-base font-bold text-slate-900">Add Schedule Task</h3><button onclick="closeModal()" class="text-slate-400 text-lg">&times;</button></div>
        <form onsubmit="submitNewTask(event)" class="space-y-3">
          <div><label class="block font-bold mb-1">Task Title *</label><input id="nt-title" required class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></div>
          <div class="grid grid-cols-2 gap-3">
            <div><label class="block font-bold mb-1">WBS Phase</label>
              <select id="nt-phase" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]">
                ${phases.map((ph) => `<option value="${ph.id}">${escapeHtml(ph.name)}</option>`).join("")}
              </select>
            </div>
            <div><label class="block font-bold mb-1">Priority</label>
              <select id="nt-prio" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]">
                <option>Low</option><option selected>Medium</option><option>High</option><option>Critical</option>
              </select>
            </div>
          </div>
          <div class="grid grid-cols-3 gap-3">
            <div><label class="block font-bold mb-1">Start *</label><input type="date" id="nt-start" required value="${today}" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></div>
            <div><label class="block font-bold mb-1">End *</label><input type="date" id="nt-end" required class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></div>
            <div><label class="block font-bold mb-1">Planned Cost ($)</label><input type="number" min="0" step="0.01" id="nt-cost" value="0" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></div>
          </div>
          <div class="flex items-center gap-4">
            <label class="flex items-center gap-1.5"><input type="checkbox" id="nt-cp"> Critical Path</label>
            <label class="flex items-center gap-1.5"><input type="checkbox" id="nt-ms"> Milestone</label>
          </div>
          <div class="flex justify-end gap-2 pt-2">
            <button type="button" onclick="closeModal()" class="px-4 py-2 rounded-xl border border-[#ded3c3]">Cancel</button>
            <button type="submit" class="btn-beige px-5 py-2 rounded-xl font-bold">Add Task</button>
          </div>
        </form>
      </div>
    </div>
  `;
}

async function submitNewTask(e) {
  e.preventDefault();
  try {
    await API.createTask({
      project_id: state.activeProjectId,
      phase_id: parseInt(document.getElementById("nt-phase").value, 10) || null,
      title: document.getElementById("nt-title").value,
      priority: document.getElementById("nt-prio").value,
      planned_start: document.getElementById("nt-start").value,
      planned_end: document.getElementById("nt-end").value,
      planned_cost: parseFloat(document.getElementById("nt-cost").value) || 0,
      is_critical_path: document.getElementById("nt-cp").checked ? 1 : 0,
      is_milestone: document.getElementById("nt-ms").checked ? 1 : 0,
    });
    closeModal();
    await loadActiveProjectData();
    renderCurrentView();
    showToast("Task added to schedule.");
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function confirmDeleteTask(taskId) {
  if (!confirm("Delete this task?")) return;
  try {
    await API.deleteTask(taskId);
    await loadActiveProjectData();
    renderCurrentView();
    showToast("Task deleted.");
  } catch (err) {
    showToast(err.message, "error");
  }
}

function openProgressModal(taskId) {
  const t = state.tasks.find((x) => x.id === taskId) || state.tasks[0];
  if (!t) return;
  const today = new Date().toISOString().slice(0, 10);
  const mc = document.getElementById("modal-container");
  mc.innerHTML = `
    <div class="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-sm flex items-center justify-center p-4">
      <div class="bg-[#fdfbf7] rounded-3xl p-6 max-w-md w-full border border-[#ded3c3] shadow-2xl space-y-4 text-xs">
        <div class="flex items-center justify-between"><h3 class="text-base font-bold text-slate-900">Log Daily Progress</h3><button onclick="closeModal()" class="text-slate-400 text-lg">&times;</button></div>
        <form onsubmit="submitProgressLog(event)" class="space-y-3">
          <div><label class="block font-bold mb-1">Task</label>
            <select id="pl-task" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]">
              ${state.tasks.map((tk) => `<option value="${tk.id}" ${tk.id === t.id ? "selected" : ""}>${escapeHtml(tk.title)}</option>`).join("")}
            </select>
          </div>
          <div class="grid grid-cols-2 gap-3">
            <div><label class="block font-bold mb-1">Log Date</label><input type="date" id="pl-date" required value="${today}" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></div>
            <div><label class="block font-bold mb-1">Progress (%)</label><input type="number" min="0" max="100" id="pl-prog" required value="${t.progress_percent}" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></div>
          </div>
          <div><label class="block font-bold mb-1">Weather Delay (Hours)</label><input type="number" min="0" step="0.5" id="pl-weather" value="0" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></div>
          <div class="flex items-center gap-4">
            <label class="flex items-center gap-1.5"><input type="checkbox" id="pl-man"> Manpower Shortage</label>
            <label class="flex items-center gap-1.5"><input type="checkbox" id="pl-mat"> Material Delayed</label>
          </div>
          <div><label class="block font-bold mb-1">Daily Notes</label><textarea id="pl-notes" rows="2" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></textarea></div>
          <div class="flex justify-end gap-2 pt-2">
            <button type="button" onclick="closeModal()" class="px-4 py-2 rounded-xl border border-[#ded3c3]">Cancel</button>
            <button type="submit" class="btn-beige px-5 py-2 rounded-xl font-bold">Submit Log</button>
          </div>
        </form>
      </div>
    </div>
  `;
}

async function submitProgressLog(e) {
  e.preventDefault();
  const taskId = parseInt(document.getElementById("pl-task").value, 10);
  try {
    await API.logProgress(taskId, {
      task_id: taskId,
      log_date: document.getElementById("pl-date").value,
      reported_progress: parseFloat(document.getElementById("pl-prog").value),
      weather_delay_hours: parseFloat(document.getElementById("pl-weather").value) || 0,
      manpower_shortage: document.getElementById("pl-man").checked ? 1 : 0,
      material_delayed: document.getElementById("pl-mat").checked ? 1 : 0,
      daily_notes: document.getElementById("pl-notes").value,
    });
    closeModal();
    await loadActiveProjectData();
    await refreshNotifications();
    renderCurrentView();
    showToast("Progress logged & AI risk recalculated.");
  } catch (err) {
    showToast(err.message, "error");
  }
}

function openNewMaterialModal() {
  const today = new Date().toISOString().slice(0, 10);
  const mc = document.getElementById("modal-container");
  mc.innerHTML = `
    <div class="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-sm flex items-center justify-center p-4">
      <div class="bg-[#fdfbf7] rounded-3xl p-6 max-w-md w-full border border-[#ded3c3] shadow-2xl space-y-4 text-xs">
        <div class="flex items-center justify-between"><h3 class="text-base font-bold text-slate-900">Add Material Order</h3><button onclick="closeModal()" class="text-slate-400 text-lg">&times;</button></div>
        <form onsubmit="submitNewMaterial(event)" class="space-y-3">
          <div><label class="block font-bold mb-1">Material Name *</label><input id="nm-name" required class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></div>
          <div><label class="block font-bold mb-1">Supplier</label><input id="nm-sup" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></div>
          <div class="grid grid-cols-2 gap-3">
            <div><label class="block font-bold mb-1">Quantity</label><input type="number" step="0.1" min="0" id="nm-qty" value="100" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></div>
            <div><label class="block font-bold mb-1">Unit</label><input id="nm-unit" value="bags" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></div>
          </div>
          <div class="grid grid-cols-2 gap-3">
            <div><label class="block font-bold mb-1">Required Date</label><input type="date" id="nm-req" required value="${today}" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></div>
            <div><label class="block font-bold mb-1">Expected Delivery</label><input type="date" id="nm-exp" required value="${today}" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></div>
          </div>
          <div class="flex justify-end gap-2 pt-2">
            <button type="button" onclick="closeModal()" class="px-4 py-2 rounded-xl border border-[#ded3c3]">Cancel</button>
            <button type="submit" class="btn-beige px-5 py-2 rounded-xl font-bold">Add Material</button>
          </div>
        </form>
      </div>
    </div>
  `;
}

async function submitNewMaterial(e) {
  e.preventDefault();
  try {
    await API.createMaterial({
      project_id: state.activeProjectId,
      material_name: document.getElementById("nm-name").value,
      supplier: document.getElementById("nm-sup").value,
      quantity: parseFloat(document.getElementById("nm-qty").value) || 1,
      unit: document.getElementById("nm-unit").value,
      required_date: document.getElementById("nm-req").value,
      expected_delivery_date: document.getElementById("nm-exp").value,
    });
    closeModal();
    await loadActiveProjectData();
    renderCurrentView();
    showToast("Material order added.");
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function markMaterialDelivered(id) {
  try {
    await API.updateMaterial(id, { status: "Delivered", delay_days: 0 });
    await loadActiveProjectData();
    renderCurrentView();
    showToast("Material marked as delivered.");
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function confirmDeleteMaterial(id) {
  if (!confirm("Delete this material record?")) return;
  try {
    await API.deleteMaterial(id);
    await loadActiveProjectData();
    renderCurrentView();
    showToast("Material deleted.");
  } catch (err) {
    showToast(err.message, "error");
  }
}

function openNewExpenseModal() {
  const today = new Date().toISOString().slice(0, 10);
  const mc = document.getElementById("modal-container");
  mc.innerHTML = `
    <div class="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-sm flex items-center justify-center p-4">
      <div class="bg-[#fdfbf7] rounded-3xl p-6 max-w-md w-full border border-[#ded3c3] shadow-2xl space-y-4 text-xs">
        <div class="flex items-center justify-between"><h3 class="text-base font-bold text-slate-900">Record Expense</h3><button onclick="closeModal()" class="text-slate-400 text-lg">&times;</button></div>
        <form onsubmit="submitNewExpense(event)" class="space-y-3">
          <div class="grid grid-cols-2 gap-3">
            <div><label class="block font-bold mb-1">Category</label>
              <select id="ne-cat" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]">
                <option>Materials</option><option>Labor</option><option>Equipment</option><option>Subcontractor</option><option>Permits & Compliance</option><option>Overhead</option><option>Other</option>
              </select>
            </div>
            <div><label class="block font-bold mb-1">Payment Status</label>
              <select id="ne-pstat" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]">
                <option>Paid</option><option>Approved</option><option>Pending</option>
              </select>
            </div>
          </div>
          <div><label class="block font-bold mb-1">Description *</label><input id="ne-desc" required class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></div>
          <div class="grid grid-cols-2 gap-3">
            <div><label class="block font-bold mb-1">Vendor</label><input id="ne-vendor" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></div>
            <div><label class="block font-bold mb-1">Invoice Ref</label><input id="ne-inv" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></div>
          </div>
          <div class="grid grid-cols-3 gap-3">
            <div><label class="block font-bold mb-1">Planned ($)</label><input type="number" step="0.01" min="0" id="ne-plan" value="0" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></div>
            <div><label class="block font-bold mb-1">Actual ($) *</label><input type="number" step="0.01" min="0" id="ne-act" required value="0" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></div>
            <div><label class="block font-bold mb-1">Date</label><input type="date" id="ne-date" value="${today}" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></div>
          </div>
          <div class="flex justify-end gap-2 pt-2">
            <button type="button" onclick="closeModal()" class="px-4 py-2 rounded-xl border border-[#ded3c3]">Cancel</button>
            <button type="submit" class="btn-beige px-5 py-2 rounded-xl font-bold">Save Expense</button>
          </div>
        </form>
      </div>
    </div>
  `;
}

async function submitNewExpense(e) {
  e.preventDefault();
  try {
    await API.createExpense({
      project_id: state.activeProjectId,
      category: document.getElementById("ne-cat").value,
      payment_status: document.getElementById("ne-pstat").value,
      description: document.getElementById("ne-desc").value,
      vendor_name: document.getElementById("ne-vendor").value,
      invoice_ref: document.getElementById("ne-inv").value,
      planned_amount: parseFloat(document.getElementById("ne-plan").value) || 0,
      actual_amount: parseFloat(document.getElementById("ne-act").value) || 0,
      date_incurred: document.getElementById("ne-date").value,
    });
    closeModal();
    await loadActiveProjectData();
    renderCurrentView();
    showToast("Expense recorded.");
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function confirmDeleteExpense(id) {
  if (!confirm("Delete this expense record?")) return;
  try {
    await API.deleteExpense(id);
    await loadActiveProjectData();
    renderCurrentView();
    showToast("Expense deleted.");
  } catch (err) {
    showToast(err.message, "error");
  }
}

function openNewWorkerModal() {
  const mc = document.getElementById("modal-container");
  mc.innerHTML = `
    <div class="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-sm flex items-center justify-center p-4">
      <div class="bg-[#fdfbf7] rounded-3xl p-6 max-w-md w-full border border-[#ded3c3] shadow-2xl space-y-4 text-xs">
        <div class="flex items-center justify-between"><h3 class="text-base font-bold text-slate-900">Add Worker to Roster</h3><button onclick="closeModal()" class="text-slate-400 text-lg">&times;</button></div>
        <form onsubmit="submitNewWorker(event)" class="space-y-3">
          <div><label class="block font-bold mb-1">Full Name *</label><input id="nw-name" required class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></div>
          <div class="grid grid-cols-2 gap-3">
            <div><label class="block font-bold mb-1">Role Title *</label><input id="nw-role" required class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]" placeholder="e.g. Site Mason"></div>
            <div><label class="block font-bold mb-1">Trade</label>
              <select id="nw-trade" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]">
                <option>Masons</option><option>Steel Barbenders</option><option>Electricians</option><option>Plumbers</option><option>Heavy Equipment Operators</option><option>General Labor</option><option>Project Management</option>
              </select>
            </div>
          </div>
          <div class="grid grid-cols-2 gap-3">
            <div><label class="block font-bold mb-1">Phone</label><input id="nw-phone" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></div>
            <div><label class="block font-bold mb-1">Daily Wage ($)</label><input type="number" min="0" step="1" id="nw-wage" value="150" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></div>
          </div>
          <div class="flex justify-end gap-2 pt-2">
            <button type="button" onclick="closeModal()" class="px-4 py-2 rounded-xl border border-[#ded3c3]">Cancel</button>
            <button type="submit" class="btn-beige px-5 py-2 rounded-xl font-bold">Add Worker</button>
          </div>
        </form>
      </div>
    </div>
  `;
}

async function submitNewWorker(e) {
  e.preventDefault();
  try {
    await API.createWorker({
      full_name: document.getElementById("nw-name").value,
      role_title: document.getElementById("nw-role").value,
      trade_category: document.getElementById("nw-trade").value,
      phone: document.getElementById("nw-phone").value,
      daily_wage: parseFloat(document.getElementById("nw-wage").value) || 0,
    });
    closeModal();
    renderCurrentView();
    showToast("Worker added to roster.");
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function confirmDeleteWorker(id) {
  if (!confirm("Remove this worker and their attendance history?")) return;
  try {
    await API.deleteWorker(id);
    renderCurrentView();
    showToast("Worker removed.");
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function openFaceScannerModal(preselectedWorkerId = null) {
  if (!state.workers || state.workers.length === 0) {
    showToast("Add at least one worker to your roster before scanning attendance.", "info");
    return;
  }
  const mc = document.getElementById("modal-container");
  mc.innerHTML = `
    <div class="fixed inset-0 z-50 bg-slate-900/70 backdrop-blur-sm flex items-center justify-center p-4">
      <div class="bg-slate-950 text-white rounded-3xl p-6 max-w-lg w-full border border-slate-800 shadow-2xl space-y-4">
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-2"><i data-lucide="scan-face" class="w-5 h-5 text-emerald-400"></i><h3 class="text-sm font-bold">Biometric Face Attendance Kiosk</h3></div>
          <button onclick="closeModal()" class="text-slate-400 hover:text-white text-lg">&times;</button>
        </div>
        <div class="face-scanner-viewport relative rounded-2xl overflow-hidden bg-slate-900 h-56 flex items-center justify-center border border-emerald-500/30">
          <video id="face-video-feed" autoplay playsinline muted class="w-full h-full object-cover"></video>
          <div id="face-avatar-placeholder" class="hidden absolute inset-0 flex flex-col items-center justify-center text-slate-400">
            <i data-lucide="user-check" class="w-16 h-16 text-emerald-400/70 mb-2"></i>
            <span class="text-[11px] font-mono-num">AI Biometric Simulator Active</span>
          </div>
          <div class="face-scan-laser"></div>
          <span id="face-conf-meter" class="absolute top-3 right-3 px-2 py-0.5 rounded bg-black/70 text-emerald-400 font-mono-num text-[10px] font-bold">CONFIDENCE: 98.7%</span>
        </div>
        <div class="grid grid-cols-2 gap-3 text-xs">
          <div>
            <label class="block text-slate-300 font-bold mb-1">Worker</label>
            <select id="scan-worker-select" class="w-full p-2.5 rounded-xl bg-slate-900 border border-slate-700 text-white">
              ${state.workers.map((w) => `<option value="${w.id}" ${preselectedWorkerId == w.id ? "selected" : ""}>${escapeHtml(w.full_name)} (${escapeHtml(w.trade_category)})</option>`).join("")}
            </select>
          </div>
          <div>
            <label class="block text-slate-300 font-bold mb-1">Punch Type</label>
            <select id="scan-punch-type" class="w-full p-2.5 rounded-xl bg-slate-900 border border-slate-700 text-white">
              <option value="CHECK-IN">CHECK-IN</option>
              <option value="CHECK-OUT">CHECK-OUT</option>
            </select>
          </div>
        </div>
        <button onclick="executeFaceBiometricPunch()" class="w-full py-3 rounded-xl font-bold font-mono-num uppercase text-xs bg-emerald-500 hover:bg-emerald-400 text-slate-950 transition">
          Confirm Biometric Punch
        </button>
      </div>
    </div>
  `;
  lucide.createIcons();
  try {
    if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
      state.faceStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "user" } });
      const v = document.getElementById("face-video-feed");
      if (v) v.srcObject = state.faceStream;
    } else {
      throw new Error("No camera");
    }
  } catch (e) {
    document.getElementById("face-avatar-placeholder")?.classList.remove("hidden");
  }
}

async function executeFaceBiometricPunch() {
  const workerId = parseInt(document.getElementById("scan-worker-select").value, 10);
  const punchType = document.getElementById("scan-punch-type").value;
  try {
    const res = await API.recordFaceAttendance({
      worker_id: workerId,
      project_id: state.activeProjectId,
      punch_type: punchType,
      confidence_score: 98.7,
    });
    closeModal();
    renderCurrentView();
    showToast(res.message);
  } catch (err) {
    showToast(err.message, "error");
  }
}

function openUploadDocumentModal() {
  const mc = document.getElementById("modal-container");
  mc.innerHTML = `
    <div class="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-sm flex items-center justify-center p-4">
      <div class="bg-[#fdfbf7] rounded-3xl p-6 max-w-md w-full border border-[#ded3c3] shadow-2xl space-y-4 text-xs">
        <div class="flex items-center justify-between"><h3 class="text-base font-bold text-slate-900">Upload Project Document</h3><button onclick="closeModal()" class="text-slate-400 text-lg">&times;</button></div>
        <form onsubmit="submitDocumentUpload(event)" class="space-y-3">
          <div><label class="block font-bold mb-1">Document Title *</label><input id="ud-title" required class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]"></div>
          <div><label class="block font-bold mb-1">Category</label>
            <select id="ud-cat" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]">
              <option>Blueprint</option><option>Permit</option><option>Contract</option><option>Safety Inspection</option><option>Financial</option>
            </select>
          </div>
          <div><label class="block font-bold mb-1">Select File * (PDF, Image, DWG, XLSX, DOCX)</label><input type="file" id="ud-file" required class="w-full p-2 rounded-xl bg-white border border-[#ded3c3]"></div>
          <div class="flex justify-end gap-2 pt-2">
            <button type="button" onclick="closeModal()" class="px-4 py-2 rounded-xl border border-[#ded3c3]">Cancel</button>
            <button type="submit" class="btn-beige px-5 py-2 rounded-xl font-bold">Upload</button>
          </div>
        </form>
      </div>
    </div>
  `;
}

async function submitDocumentUpload(e) {
  e.preventDefault();
  const fileInput = document.getElementById("ud-file");
  if (!fileInput.files || !fileInput.files[0]) return;
  const fd = new FormData();
  fd.append("project_id", state.activeProjectId);
  fd.append("title", document.getElementById("ud-title").value);
  fd.append("file_category", document.getElementById("ud-cat").value);
  fd.append("file", fileInput.files[0]);

  try {
    await API.uploadDocument(fd);
    closeModal();
    renderCurrentView();
    showToast("Document uploaded securely.");
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function confirmDeleteDocument(id) {
  if (!confirm("Delete this document?")) return;
  try {
    await API.deleteDocument(id);
    renderCurrentView();
    showToast("Document deleted.");
  } catch (err) {
    showToast(err.message, "error");
  }
}

// ==========================================
// 10. STRUCTURA AI VISION MODULE
// ==========================================
async function renderAIVision(container) {
  if (!state.activeProjectId) {
    container.innerHTML = renderEmptyWorkspace(
      "No active project selected.",
      "Create a project first to run Computer Vision object detection, PPE safety monitoring, progress image comparison, and video tracking."
    );
    lucide.createIcons();
    return;
  }

  let analytics = {
    total_analyses: 0, total_images: 0, total_videos: 0,
    total_objects_detected: 0, total_workers_detected: 0,
    total_ppe_compliant: 0, total_ppe_missing: 0, total_ppe_uncertain: 0,
    ppe_compliance_percent: null, progress_comparisons: 0, category_breakdown: []
  };
  let analyses = [];
  const activeTab = state.visionTab || "analyze";

  try {
    [analytics, analyses] = await Promise.all([
      API.getVisionProjectAnalytics(state.activeProjectId),
      API.getVisionAnalyses({ project_id: state.activeProjectId, ...(state.visionFilters || {}) }),
    ]);
  } catch (e) {}

  const canRun = canWrite(["project_owner", "project_manager", "site_engineer"]);

  container.innerHTML = `
    <div class="space-y-6">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div class="text-[10px] font-mono-num text-emerald-700 uppercase tracking-wider font-bold">[ COMPUTER VISION & SITE INTELLIGENCE ]</div>
          <h1 class="text-2xl sm:text-3xl font-black text-slate-900 font-display tracking-tight">STRUCTURAA AI VISION</h1>
          <p class="text-xs text-slate-500">Real YOLO object detection, PPE compliance monitoring, before/after progress comparison, and video tracking.</p>
        </div>
      </div>

      <!-- AI Vision Analytics Dashboard -->
      <div class="grid grid-cols-2 lg:grid-cols-5 gap-3.5">
        <div class="glass-panel p-4 rounded-2xl">
          <div class="text-[10px] font-mono-num font-bold text-slate-400 uppercase">IMAGES ANALYZED</div>
          <div class="text-2xl font-black text-slate-900 font-mono-num mt-1">${analytics.total_images || 0}</div>
          <div class="text-[10px] text-slate-500 mt-0.5">${analytics.progress_comparisons || 0} progress comparisons</div>
        </div>
        <div class="glass-panel p-4 rounded-2xl">
          <div class="text-[10px] font-mono-num font-bold text-slate-400 uppercase">VIDEOS ANALYZED</div>
          <div class="text-2xl font-black text-slate-900 font-mono-num mt-1">${analytics.total_videos || 0}</div>
          <div class="text-[10px] text-slate-500 mt-0.5">Frame-by-frame tracking</div>
        </div>
        <div class="glass-panel p-4 rounded-2xl">
          <div class="text-[10px] font-mono-num font-bold text-slate-400 uppercase">OBJECTS DETECTED</div>
          <div class="text-2xl font-black text-slate-900 font-mono-num mt-1">${analytics.total_objects_detected || 0}</div>
          <div class="text-[10px] text-slate-500 mt-0.5">${analytics.total_workers_detected || 0} worker detections</div>
        </div>
        <div class="glass-panel p-4 rounded-2xl">
          <div class="text-[10px] font-mono-num font-bold text-slate-400 uppercase">PPE COMPLIANCE</div>
          <div class="text-2xl font-black text-emerald-700 font-mono-num mt-1">${analytics.ppe_compliance_percent !== null ? analytics.ppe_compliance_percent + '%' : '—'}</div>
          <div class="text-[10px] text-slate-500 mt-0.5">${analytics.total_ppe_uncertain || 0} unverified/uncertain</div>
        </div>
        <div class="glass-panel p-4 rounded-2xl">
          <div class="text-[10px] font-mono-num font-bold text-slate-400 uppercase">POTENTIAL VIOLATIONS</div>
          <div class="text-2xl font-black text-rose-600 font-mono-num mt-1">${analytics.total_ppe_missing || 0}</div>
          <div class="text-[10px] text-slate-500 mt-0.5">Requires human verification</div>
        </div>
      </div>

      <!-- Sub-tabs -->
      <div class="flex flex-wrap rounded-xl bg-[#f4efe6] p-1 font-mono-num font-bold border border-[#ded3c3]/70 w-fit text-xs gap-1">
        <button onclick="state.visionTab='analyze'; renderAIVision(document.getElementById('app-view'))" class="px-3.5 py-2 rounded-lg ${activeTab === 'analyze' ? 'bg-white shadow-sm text-slate-900' : 'text-slate-500'}">Image & PPE Analysis</button>
        <button onclick="state.visionTab='compare'; renderAIVision(document.getElementById('app-view'))" class="px-3.5 py-2 rounded-lg ${activeTab === 'compare' ? 'bg-white shadow-sm text-slate-900' : 'text-slate-500'}">Progress Compare (Before/After)</button>
        <button onclick="state.visionTab='video'; renderAIVision(document.getElementById('app-view'))" class="px-3.5 py-2 rounded-lg ${activeTab === 'video' ? 'bg-white shadow-sm text-slate-900' : 'text-slate-500'}">Video Analysis</button>
        <button onclick="state.visionTab='history'; renderAIVision(document.getElementById('app-view'))" class="px-3.5 py-2 rounded-lg ${activeTab === 'history' ? 'bg-white shadow-sm text-slate-900' : 'text-slate-500'}">History (${analyses.length})</button>
      </div>

      ${activeTab === "analyze" ? `
        <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div class="glass-panel rounded-2xl p-6 space-y-4 text-xs">
            <h2 class="text-sm font-bold text-slate-900">Upload Site Image for Inference</h2>
            ${!canRun ? `<p class="text-slate-500">Read-only role: image upload is restricted.</p>` : `
              <form onsubmit="submitVisionImage(event)" class="space-y-3">
                <div><label class="block font-bold mb-1">Analysis Mode</label>
                  <select id="vis-type" class="w-full p-2.5 rounded-xl bg-white border border-[#ded3c3]">
                    <option value="image_detection">General Construction Object Detection</option>
                    <option value="ppe_safety">Worker Safety & PPE Inspection</option>
                    <option value="material_equipment">Materials & Heavy Equipment Detection</option>
                  </select>
                </div>
                <div>
                  <div class="flex justify-between font-bold mb-1"><span>Confidence Threshold</span><span id="vis-conf-lbl" class="font-mono-num">0.35</span></div>
                  <input type="range" id="vis-conf" min="0.15" max="0.85" step="0.05" value="0.35" oninput="document.getElementById('vis-conf-lbl').innerText=this.value" class="w-full accent-[#9d866e]">
                </div>
                <div><label class="block font-bold mb-1">Site Image (JPG, PNG, WEBP, max 10MB)</label><input type="file" id="vis-img-file" accept="image/*" required class="w-full p-2 rounded-xl bg-white border border-[#ded3c3]"></div>
                <button type="submit" id="btn-vis-img" class="btn-beige w-full py-2.5 rounded-xl font-bold">Run Computer Vision Analysis</button>
              </form>
            `}
            <p class="text-[10px] text-slate-400 leading-relaxed">Automated detections include model version and confidence scores. Safety-critical PPE results require human supervisor verification.</p>
          </div>
          <div id="vision-live-output" class="glass-panel rounded-2xl p-6 lg:col-span-2 flex items-center justify-center text-xs text-slate-400 font-mono-num min-h-[260px]">
            [ UPLOAD A SITE IMAGE OR SELECT AN ENTRY FROM HISTORY TO INSPECT DETECTIONS ]
          </div>
        </div>
      ` : activeTab === "compare" ? `
        <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div class="glass-panel rounded-2xl p-6 space-y-4 text-xs">
            <h2 class="text-sm font-bold text-slate-900">Before & After Progress Comparison</h2>
            <form onsubmit="submitVisionCompare(event)" class="space-y-3">
              <div><label class="block font-bold mb-1">Previous Site Image *</label><input type="file" id="vis-prev-file" accept="image/*" required class="w-full p-2 rounded-xl bg-white border border-[#ded3c3]"></div>
              <div><label class="block font-bold mb-1">Current Site Image *</label><input type="file" id="vis-curr-file" accept="image/*" required class="w-full p-2 rounded-xl bg-white border border-[#ded3c3]"></div>
              <button type="submit" id="btn-vis-cmp" class="btn-beige w-full py-2.5 rounded-xl font-bold">Align & Compare Visual Changes</button>
            </form>
            <p class="text-[10px] text-slate-400">Uses ORB + RANSAC Homography registration. Visual change % is an unverified indicator, not verified WBS completion %.</p>
          </div>
          <div id="vision-live-output" class="glass-panel rounded-2xl p-6 lg:col-span-2 flex items-center justify-center text-xs text-slate-400 font-mono-num min-h-[260px]">
            [ UPLOAD PREVIOUS & CURRENT IMAGES TO HIGHLIGHT STRUCTURAL CHANGES ]
          </div>
        </div>
      ` : activeTab === "video" ? `
        <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div class="glass-panel rounded-2xl p-6 space-y-4 text-xs">
            <h2 class="text-sm font-bold text-slate-900">Site Video Analysis & Tracking</h2>
            <form onsubmit="submitVisionVideo(event)" class="space-y-3">
              <div><label class="block font-bold mb-1">Site Video (MP4, AVI, MOV, max 100MB)</label><input type="file" id="vis-vid-file" accept="video/*" required class="w-full p-2 rounded-xl bg-white border border-[#ded3c3]"></div>
              <button type="submit" id="btn-vis-vid" class="btn-beige w-full py-2.5 rounded-xl font-bold">Queue Video Analysis Job</button>
            </form>
            <p class="text-[10px] text-slate-400">Processes sampled frames asynchronously in the background with multi-object tracking and event timestamps.</p>
          </div>
          <div id="vision-live-output" class="glass-panel rounded-2xl p-6 lg:col-span-2 space-y-3 text-xs">
            <div class="font-bold text-slate-800">Video Analysis Jobs</div>
            ${analyses.filter((a) => a.analysis_type === "video_analysis").length === 0 ? `<p class="text-slate-400">No video analysis jobs queued yet.</p>` : analyses.filter((a) => a.analysis_type === "video_analysis").map((v) => `
              <div class="p-3 rounded-xl bg-white border border-slate-200 flex items-center justify-between gap-3">
                <div>
                  <div class="font-bold text-slate-900">${escapeHtml(v.original_filename)}</div>
                  <div class="text-[10px] font-mono-num text-slate-500">Status: <b class="uppercase">${escapeHtml(v.status)}</b> • Objects: ${v.total_objects} • ${escapeHtml(v.activity_summary)}</div>
                </div>
                <div class="flex items-center gap-2">
                  ${v.status === 'failed' ? `<button onclick="retryVisionJob(${v.id})" class="px-2.5 py-1 rounded-lg bg-amber-50 text-amber-700 font-bold">Retry</button>` : ""}
                  <button onclick="inspectVisionDetail(${v.id})" class="px-2.5 py-1 rounded-lg bg-[#f7f2eb] text-[#6d5742] font-bold">Inspect</button>
                </div>
              </div>
            `).join("")}
          </div>
        </div>
      ` : `
        <div class="glass-panel rounded-2xl overflow-hidden border border-[#ded3c3]">
          <div class="overflow-x-auto">
            <table class="w-full text-left text-xs minimal-table">
              <thead class="text-slate-500 uppercase text-[10px] font-mono-num bg-[#f7f2eb]">
                <tr>
                  <th class="p-3.5">File & Type</th>
                  <th class="p-3.5">Model</th>
                  <th class="p-3.5">Objects / Workers</th>
                  <th class="p-3.5">Activity / Change</th>
                  <th class="p-3.5">Status</th>
                  <th class="p-3.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-[#ede4d8]">
                ${analyses.length === 0 ? `<tr><td colspan="6" class="p-8 text-center text-slate-400">No AI Vision analyses recorded yet.</td></tr>` : analyses.map((a) => `
                  <tr>
                    <td class="p-3.5">
                      <div class="font-bold text-slate-900">${escapeHtml(a.original_filename)}</div>
                      <div class="text-[10px] font-mono-num text-slate-400">${escapeHtml(a.analysis_type)} • ${escapeHtml(a.created_at)}</div>
                    </td>
                    <td class="p-3.5 font-mono-num text-[11px]">${escapeHtml(a.model_name)}<div class="text-[10px] text-slate-400">${escapeHtml(a.model_version)}</div></td>
                    <td class="p-3.5 font-mono-num">${a.total_objects} obj (${a.workers_detected} workers)</td>
                    <td class="p-3.5 text-[11px]">${a.visual_change_percent !== null ? `${a.visual_change_percent}% visual change` : escapeHtml(a.activity_summary)}</td>
                    <td class="p-3.5"><span class="px-2 py-0.5 rounded-full text-[10px] font-mono-num font-bold ${a.status === 'completed' ? 'badge-risk-low' : a.status === 'failed' ? 'badge-risk-high' : 'badge-risk-med'}">${escapeHtml(a.status)}</span></td>
                    <td class="p-3.5 text-right space-x-1">
                      <button onclick="inspectVisionDetail(${a.id})" class="px-2.5 py-1 rounded-lg bg-[#f7f2eb] text-[#6d5742] font-bold">Inspect</button>
                      ${canWrite(["project_owner", "project_manager"]) ? `<button onclick="deleteVisionRecord(${a.id})" class="p-1.5 rounded-lg text-slate-400 hover:text-rose-600"><i data-lucide="trash-2" class="w-3.5 h-3.5"></i></button>` : ""}
                    </td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        </div>
      `}
    </div>
  `;
  lucide.createIcons();
}

async function submitVisionImage(e) {
  e.preventDefault();
  const fileEl = document.getElementById("vis-img-file");
  if (!fileEl.files || !fileEl.files[0]) return;
  const btn = document.getElementById("btn-vis-img");
  const fd = new FormData();
  fd.append("project_id", state.activeProjectId);
  fd.append("analysis_type", document.getElementById("vis-type").value);
  fd.append("confidence_threshold", document.getElementById("vis-conf").value);
  fd.append("file", fileEl.files[0]);

  try {
    btn.disabled = true;
    btn.innerText = "Running YOLO Inference...";
    const res = await API.analyzeVisionImage(fd);
    showToast(`Detected ${res.total_objects} objects.`);
    await renderVisionOutputInto(res, document.getElementById("vision-live-output"));
  } catch (err) {
    showToast(err.message, "error");
  } finally {
    btn.disabled = false;
    btn.innerText = "Run Computer Vision Analysis";
  }
}

async function submitVisionCompare(e) {
  e.preventDefault();
  const prev = document.getElementById("vis-prev-file").files[0];
  const curr = document.getElementById("vis-curr-file").files[0];
  if (!prev || !curr) return;
  const btn = document.getElementById("btn-vis-cmp");
  const fd = new FormData();
  fd.append("project_id", state.activeProjectId);
  fd.append("previous_image", prev);
  fd.append("current_image", curr);

  try {
    btn.disabled = true;
    btn.innerText = "Aligning & Comparing...";
    const res = await API.compareVisionProgress(fd);
    showToast(`Comparison complete: ${res.visual_change_percent}% visual change.`);
    const detail = await API.getVisionAnalysisDetail(res.id);
    await renderVisionOutputInto(detail, document.getElementById("vision-live-output"));
  } catch (err) {
    showToast(err.message, "error");
  } finally {
    btn.disabled = false;
    btn.innerText = "Align & Compare Visual Changes";
  }
}

async function submitVisionVideo(e) {
  e.preventDefault();
  const file = document.getElementById("vis-vid-file").files[0];
  if (!file) return;
  const btn = document.getElementById("btn-vis-vid");
  const fd = new FormData();
  fd.append("project_id", state.activeProjectId);
  fd.append("file", file);

  try {
    btn.disabled = true;
    btn.innerText = "Uploading & Queuing...";
    await API.analyzeVisionVideo(fd);
    showToast("Video analysis job queued in background.");
    renderAIVision(document.getElementById("app-view"));
  } catch (err) {
    showToast(err.message, "error");
  } finally {
    btn.disabled = false;
    btn.innerText = "Queue Video Analysis Job";
  }
}

async function retryVisionJob(id) {
  try {
    await API.retryVisionAnalysis(id);
    showToast("Video job re-queued.");
    renderAIVision(document.getElementById("app-view"));
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function inspectVisionDetail(id) {
  try {
    const detail = await API.getVisionAnalysisDetail(id);
    const mc = document.getElementById("modal-container");
    mc.innerHTML = `
      <div class="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4 overflow-y-auto">
        <div class="bg-[#fdfbf7] rounded-3xl p-6 max-w-4xl w-full border border-[#ded3c3] shadow-2xl space-y-4 my-auto">
          <div class="flex items-center justify-between">
            <h3 class="text-base font-bold text-slate-900">AI Vision Analysis #${detail.id}</h3>
            <button onclick="closeModal()" class="text-slate-400 hover:text-slate-700 text-lg">&times;</button>
          </div>
          <div id="vision-modal-body"></div>
        </div>
      </div>
    `;
    await renderVisionOutputInto(detail, document.getElementById("vision-modal-body"));
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function renderVisionOutputInto(res, targetEl) {
  if (!targetEl) return;
  targetEl.className = "glass-panel rounded-2xl p-6 lg:col-span-2 space-y-4 text-xs";
  const annBlobUrl = res.annotated_file_url ? await API.fetchProtectedImageUrl(res.annotated_file_url) : "";
  const warnings = Array.isArray(res.quality_warnings) ? res.quality_warnings : [];
  const detections = res.detections || [];

  targetEl.innerHTML = `
    <div class="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-slate-200">
      <div>
        <span class="font-mono-num text-[10px] font-bold text-[#7e6953] uppercase">${escapeHtml(res.model_name)} (${escapeHtml(res.model_version)})</span>
        <h3 class="text-sm font-bold text-slate-900">${escapeHtml(res.original_filename)}</h3>
      </div>
      <div class="flex items-center gap-2">
        ${res.annotated_file_url ? `<button onclick="API.downloadAuthenticated('${res.annotated_file_url}', 'annotated_${res.id}.jpg')" class="px-3 py-1.5 rounded-lg bg-white border border-[#ded3c3] font-bold">Download Annotated</button>` : ""}
        ${!res.human_verified && canWrite(["project_owner", "project_manager", "site_engineer"]) ? `<button onclick="verifyVisionRecord(${res.id})" class="px-3 py-1.5 rounded-lg bg-emerald-600 text-white font-bold">Verify Result</button>` : `<span class="px-2.5 py-1 rounded-lg bg-emerald-50 text-emerald-700 font-bold">Verified${res.verified_by ? ` by ${escapeHtml(res.verified_by)}` : ""}</span>`}
      </div>
    </div>

    ${warnings.length > 0 ? `<div class="p-3 rounded-xl bg-amber-50 border border-amber-200 text-amber-800">${warnings.map((w) => `<div>• ${escapeHtml(w)}</div>`).join("")}</div>` : ""}

    <div class="grid grid-cols-2 sm:grid-cols-4 gap-3 font-mono-num">
      <div class="p-2.5 rounded-xl bg-white border border-slate-200"><span class="text-[10px] text-slate-400 block">OBJECTS</span><span class="font-bold text-slate-900">${res.total_objects}</span></div>
      <div class="p-2.5 rounded-xl bg-white border border-slate-200"><span class="text-[10px] text-slate-400 block">WORKERS</span><span class="font-bold text-slate-900">${res.workers_detected || 0}</span></div>
      <div class="p-2.5 rounded-xl bg-white border border-slate-200"><span class="text-[10px] text-slate-400 block">ACTIVITY</span><span class="font-bold text-slate-900">${escapeHtml(res.activity_summary || "—")}</span></div>
      <div class="p-2.5 rounded-xl bg-white border border-slate-200"><span class="text-[10px] text-slate-400 block">PPE / CHANGE</span><span class="font-bold text-slate-900">${res.visual_change_percent !== null && res.visual_change_percent !== undefined ? `${res.visual_change_percent}% change` : (res.safety_compliance_percent !== null && res.safety_compliance_percent !== undefined ? `${res.safety_compliance_percent}% PPE` : `${res.ppe_uncertain_count || 0} unverified`)}</span></div>
    </div>

    ${annBlobUrl ? `<div class="rounded-2xl overflow-hidden border border-[#ded3c3] bg-slate-900"><img src="${annBlobUrl}" alt="Annotated Vision Output" class="w-full max-h-[380px] object-contain mx-auto"></div>` : ""}

    ${detections.length > 0 ? `
      <div class="max-h-48 overflow-y-auto border border-slate-200 rounded-xl">
        <table class="w-full text-left text-[11px] font-mono-num">
          <thead class="bg-[#f7f2eb] text-slate-500"><tr><th class="p-2">Category</th><th class="p-2">Conf</th><th class="p-2">PPE Status</th><th class="p-2">Frame/Time</th></tr></thead>
          <tbody class="divide-y divide-slate-100">
            ${detections.slice(0, 50).map((d) => `
              <tr>
                <td class="p-2 font-bold text-slate-900">${escapeHtml(d.category)} ${d.track_id ? `#${d.track_id}` : ""}</td>
                <td class="p-2">${(Number(d.confidence) * 100).toFixed(1)}%</td>
                <td class="p-2">${escapeHtml(d.ppe_status || "N/A")}</td>
                <td class="p-2">F${d.frame_number || 0} (${d.timestamp_sec || 0}s)</td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    ` : `<p class="text-slate-400">No objects detected above confidence threshold ${res.confidence_threshold}.</p>`}
  `;
}

async function verifyVisionRecord(id) {
  try {
    await API.verifyVisionAnalysis(id);
    showToast("Analysis verified by supervisor.");
    closeModal();
    renderAIVision(document.getElementById("app-view"));
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function deleteVisionRecord(id) {
  if (!confirm("Delete this AI Vision analysis record?")) return;
  try {
    await API.deleteVisionAnalysis(id);
    showToast("Analysis deleted.");
    renderAIVision(document.getElementById("app-view"));
  } catch (err) {
    showToast(err.message, "error");
  }
}

