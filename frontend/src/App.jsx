import { useState, useEffect } from "react";
import "./App.css";

const API = "http://127.0.0.1:8000";

const addDaysStr = (days) => {
  const d = new Date();
  d.setDate(d.getDate() + days);
  return d.toISOString().split("T")[0];
};

const addMonthsToDateStr = (dateStr, months) => {
  const d = new Date(dateStr || new Date());
  d.setMonth(d.getMonth() + months);
  return d.toISOString().split("T")[0];
};

export default function App() {
  const [token, setToken] = useState(localStorage.getItem("ip_token") || "");
  const [user, setUser] = useState(() => {
    const saved = localStorage.getItem("ip_user");
    return saved ? JSON.parse(saved) : null;
  });
  const [authMode, setAuthMode] = useState("LOGIN");
  const [authForm, setAuthForm] = useState({
    name: "",
    email: "",
    password: "",
    role: "STUDENT",
  });

  const [notifs, setNotifs] = useState({ unread_count: 0, notifications: [] });
  const [showBell, setShowBell] = useState(false);

  // ---------------- STUDENT STATE ----------------
  const [studentTab, setStudentTab] = useState("APPLY");
  const [step, setStep] = useState(1);
  const [resumeFilename, setResumeFilename] = useState("");
  const [uploadMsg, setUploadMsg] = useState("");
  const [autoFilled, setAutoFilled] = useState({});
  const [skillInput, setSkillInput] = useState("");
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    phone: "",
    college: "",
    department: "",
    year_of_study: "",
    skills: [],
    compensation: "PAID",
    work_mode: "HYBRID",
    location: "",
    start_date: "",
    portfolio_url: "",
    pay_min: "",
    pay_max: "",
    duration: "Up to 3 months",
    note: "",
    valid_until: addDaysStr(30),
  });
  const [myApps, setMyApps] = useState([]);
  const [slotModalThread, setSlotModalThread] = useState(null);
  const [pickedSlotId, setPickedSlotId] = useState(null);
  const [settingsApp, setSettingsApp] = useState(null);
  const [expiryInput, setExpiryInput] = useState("");
  const [mentorMsgBody, setMentorMsgBody] = useState("");

  // ---------------- NEW ENHANCEMENT STATE ----------------
  const [toasts, setToasts] = useState([]);
  const [darkMode, setDarkMode] = useState(localStorage.getItem("ip_dark") === "true");
  const [studentStats, setStudentStats] = useState(null);
  const [companyStats, setCompanyStats] = useState(null);
  const [adminStats, setAdminStats] = useState(null);
  const [timelineApp, setTimelineApp] = useState(null);
  const [timelineData, setTimelineData] = useState([]);

  // ---------------- COMPANY STATE ----------------
  const [companyTab, setCompanyTab] = useState("POOL"); // POOL | INTERVIEWS | SETTINGS
  const [poolBlocked, setPoolBlocked] = useState(null);
  const [poolRequests, setPoolRequests] = useState([]);
  const [poolFilters, setPoolFilters] = useState({
    skill: "",
    location: "",
    work_mode: "",
    compensation: "",
    duration: "",
    pay_min: "",
    expires_within: "",
  });
  const [selectedPoolReq, setSelectedPoolReq] = useState(null);
  const [scheduleModalReq, setScheduleModalReq] = useState(null);
  const [slotInputs, setSlotInputs] = useState([
    { date: "", time: "", mode: "ONLINE", contact_or_link: "", branch_address: "" },
  ]);
  const [scheduleNote, setScheduleNote] = useState("");

  const [interviews, setInterviews] = useState([]);
  const [interviewFilter, setInterviewFilter] = useState("ALL");
  const [unbookSlotObj, setUnbookSlotObj] = useState(null);
  const [unbookReason, setUnbookReason] = useState("Busy / Schedule Conflict");
  const [unbookNote, setUnbookNote] = useState("");
  const [postNotes, setPostNotes] = useState({});

  const [compSettings, setCompSettings] = useState({
    approved: false,
    accepting_requests: true,
    default_filters: {},
  });

  // ---------------- MENTORFOX ADMIN STATE ----------------
  const [adminTab, setAdminTab] = useState("QUEUE"); // QUEUE | COMPANIES_LOG
  const [queueFilter, setQueueFilter] = useState("TO_SEND"); // TO_SEND | ATTENTION | ALL
  const [adminData, setAdminData] = useState({
    to_send: [],
    attention: [],
    all_requests: [],
    companies: [],
    mentor_messages: [],
    activity_log: [],
  });
  const [relayItem, setRelayItem] = useState(null);
  const [relayEmailBody, setRelayEmailBody] = useState("");
  const [relaySendEmail, setRelaySendEmail] = useState(true);
  const [relayUpdateApp, setRelayUpdateApp] = useState(true);
  const [holdNote, setHoldNote] = useState("");

  const tomorrow = addDaysStr(1);
  const maxValidUntil = addDaysStr(180);

  const showToast = (message, type = "success") => {
    const id = Date.now();
    setToasts((prev) => [...prev, { id, message, type }]);
    setTimeout(() => setToasts((prev) => prev.filter((t) => t.id !== id)), 3500);
  };

  const authFetch = async (url, options = {}) => {
    const headers = { ...(options.headers || {}), Authorization: `Bearer ${token}` };
    const res = await fetch(url, { ...options, headers });
    if (res.status === 401) {
      logout();
      throw new Error("Session expired");
    }
    return res;
  };

  const saveSession = (data) => {
    localStorage.setItem("ip_token", data.token);
    localStorage.setItem("ip_user", JSON.stringify(data.user));
    setToken(data.token);
    setUser(data.user);
    setShowBell(false);
    if (data.user.role === "STUDENT") {
      setForm((prev) => ({ ...prev, full_name: data.user.name, email: data.user.email }));
    }
  };

  const logout = () => {
    localStorage.removeItem("ip_token");
    localStorage.removeItem("ip_user");
    setToken("");
    setUser(null);
  };

  const handleAuthSubmit = async (e) => {
    e.preventDefault();
    const endpoint = authMode === "LOGIN" ? "/auth/login" : "/auth/register";
    const res = await fetch(`${API}${endpoint}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(authForm),
    });
    const data = await res.json();
    if (!res.ok) return showToast(data.detail || "Authentication failed", "error");
    saveSession(data);
  };

  const quickDemoLogin = async (email) => {
    const res = await fetch(`${API}/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password: "1234" }),
    });
    const data = await res.json();
    if (res.ok) saveSession(data);
  };

  const loadNotifications = async () => {
    if (!token) return;
    const res = await authFetch(`${API}/auth/notifications`);
    if (res.ok) setNotifs(await res.json());
  };

  const loadStudentData = async () => {
    const [apps] = await Promise.all([
      authFetch(`${API}/student/applications`).then((r) => r.json()),
      loadNotifications(),
    ]);
    setMyApps(apps);
    authFetch(`${API}/student/stats`).then((r) => r.json()).then(setStudentStats).catch(() => {});
  };

  const loadCompanyData = async () => {
    const [poolRes, intRes, setRes] = await Promise.all([
      authFetch(`${API}/company/pool`).then((r) => r.json()),
      authFetch(`${API}/company/interviews`).then((r) => r.json()),
      authFetch(`${API}/company/settings`).then((r) => r.json()),
      loadNotifications(),
    ]);
    setPoolBlocked(poolRes.blocked_reason);
    setPoolRequests(poolRes.requests || []);
    setInterviews(intRes);
    setCompSettings(setRes);
    authFetch(`${API}/company/stats`).then((r) => r.json()).then(setCompanyStats).catch(() => {});
  };

  const loadAdminData = async () => {
    const [dash] = await Promise.all([
      authFetch(`${API}/mentorfox/dashboard`).then((r) => r.json()),
      loadNotifications(),
    ]);
    setAdminData(dash);
    authFetch(`${API}/mentorfox/stats`).then((r) => r.json()).then(setAdminStats).catch(() => {});
  };

  useEffect(() => {
    if (!user || !token) return;
    if (user.role === "STUDENT") {
      setForm((prev) => ({
        ...prev,
        full_name: prev.full_name || user.name,
        email: prev.email || user.email,
      }));
      loadStudentData();
    } else if (user.role === "COMPANY") {
      loadCompanyData();
    } else if (user.role === "MENTORFOX") {
      loadAdminData();
    }
  }, [user, token, studentTab, companyTab, adminTab]);

  useEffect(() => {
    document.body.classList.toggle("dark", darkMode);
    localStorage.setItem("ip_dark", darkMode);
  }, [darkMode]);

  const openProtectedPdf = async (prefix, filename) => {
    const res = await authFetch(`${API}/${prefix}/resume/${filename}`);
    if (!res.ok) return showToast("Could not load resume PDF.", "error");
    const blob = await res.blob();
    window.open(URL.createObjectURL(blob), "_blank");
  };

  const loadTimeline = async (appId) => {
    const res = await authFetch(`${API}/student/applications/${appId}/timeline`);
    if (res.ok) setTimelineData(await res.json());
  };

  const markNotifRead = async (id) => {
    await authFetch(`${API}/auth/notifications/${id}/read`, { method: "POST" });
    loadNotifications();
  };

  const markAllNotifsRead = async () => {
    await authFetch(`${API}/auth/notifications/read-all`, { method: "POST" });
    loadNotifications();
  };

  const deleteNotif = async (id) => {
    await authFetch(`${API}/auth/notifications/${id}`, { method: "DELETE" });
    loadNotifications();
  };

  const deleteAllNotifs = async () => {
    await authFetch(`${API}/auth/notifications`, { method: "DELETE" });
    loadNotifications();
  };

  // ---------------- STUDENT HANDLERS ----------------
  const handleResumeUpload = async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    setUploadMsg("Validating PDF & extracting details...");
    const fd = new FormData();
    fd.append("file", file);
    const res = await authFetch(`${API}/student/upload-resume`, { method: "POST", body: fd });
    const data = await res.json();
    if (!res.ok) return setUploadMsg(`Error: ${data.detail}`);

    setResumeFilename(data.resume_filename);
    const p = data.parsed_data || {};
    const flags = {};
    ["college", "phone", "department", "year_of_study", "skills", "portfolio_url"].forEach((k) => {
      if (p[k] && (!Array.isArray(p[k]) || p[k].length > 0)) flags[k] = true;
    });
    setAutoFilled(flags);
    setForm((prev) => ({
      ...prev,
      college: p.college || prev.college,
      phone: p.phone || prev.phone,
      department: p.department || prev.department,
      year_of_study: p.year_of_study || prev.year_of_study,
      skills: p.skills?.length ? p.skills : prev.skills,
      portfolio_url: p.portfolio_url || prev.portfolio_url,
    }));
    setUploadMsg(`Uploaded ${file.name} — read details from resume (editable before NEXT).`);
  };

  const handleNextStep = () => {
    if (!resumeFilename) return showToast("Upload your resume PDF first.", "error");
    const req = ["full_name", "email", "phone", "college", "department", "year_of_study"];
    if (req.some((k) => !form[k].trim())) return showToast("Complete all required fields on Step 1.", "error");
    setStep(2);
  };

  const handleStudentSubmit = async (e) => {
    e.preventDefault();
    if (!form.skills.length) return showToast("Add at least one skill.", "error");
    if (form.work_mode !== "REMOTE" && !form.location.trim()) return showToast("Location is required for On-site and Hybrid.", "error");
    if (!form.start_date) return showToast("Start date is required.", "error");
    if (!form.valid_until) return showToast("Valid-until date is required.", "error");

    const payload = {
      ...form,
      resume_filename: resumeFilename,
      pay_min: form.pay_min !== "" ? Number(form.pay_min) : null,
      pay_max: form.pay_max !== "" ? Number(form.pay_max) : null,
    };

    const res = await authFetch(`${API}/student/apply`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) return showToast(data.detail || "Submission failed", "error");

    showToast("Submitted! Your request is now in the MentorFox queue and company pool.");
    setStep(1);
    setStudentTab("DASHBOARD");
    loadStudentData();
  };

  const confirmSlotPick = async () => {
    if (!pickedSlotId) return showToast("Please select a slot first.", "error");
    const res = await authFetch(`${API}/student/slots/${pickedSlotId}/select`, { method: "POST" });
    const data = await res.json();
    if (!res.ok) return showToast(data.detail || "Failed to select slot", "error");
    showToast("Slot selected! Waiting for the company to confirm.");
    setSlotModalThread(null);
    setPickedSlotId(null);
    loadStudentData();
  };

  const saveNewExpiry = async () => {
    const res = await authFetch(`${API}/student/applications/${settingsApp.id}/expiry`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ valid_until: expiryInput }),
    });
    const data = await res.json();
    if (!res.ok) return showToast(data.detail || "Failed to update expiry", "error");
    showToast("Valid-until date updated!");
    setSettingsApp(null);
    loadStudentData();
  };

  const takeDownNow = async () => {
    if (!window.confirm("Take this request down from the company pool now?")) return;
    const res = await authFetch(`${API}/student/applications/${settingsApp.id}/withdraw`, { method: "POST" });
    if (res.ok) {
      showToast("Request withdrawn from pool.");
      setSettingsApp(null);
      loadStudentData();
    }
  };

  const sendMentorMessage = async () => {
    if (!mentorMsgBody.trim()) return showToast("Write a message first.", "error");
    const res = await authFetch(`${API}/student/mentor-message`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ application_id: settingsApp?.id || null, body: mentorMsgBody }),
    });
    if (res.ok) {
      showToast("Message sent to MentorFox!");
      setMentorMsgBody("");
      setSettingsApp(null);
    }
  };

  // ---------------- COMPANY HANDLERS ----------------
  const formatSlotDateTime = ({ date, time }) => {
    const dt = new Date(`${date}T${time}`);
    const d = dt.toLocaleDateString("en-US", { weekday: "short", day: "numeric", month: "short", year: "numeric" });
    const t = dt.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" });
    return `${d}, ${t}`;
  };

  const companySilentReject = async (appId) => {
    await authFetch(`${API}/company/requests/${appId}/reject`, { method: "POST" });
    setSelectedPoolReq(null);
    loadCompanyData();
  };

  const companyDirectAccept = async (appId) => {
    const res = await authFetch(`${API}/company/requests/${appId}/accept`, { method: "POST" });
    const data = await res.json();
    if (!res.ok) return showToast(data.detail || "Cannot accept", "error");
    showToast("Accept sent to MentorFox! MentorFox will inform the student.");
    setSelectedPoolReq(null);
    loadCompanyData();
  };

  const companySendSlots = async () => {
    const valid = slotInputs.filter((s) => s.date && s.time);
    if (!valid.length) return showToast("Add at least one future slot with date and time.", "error");
    const formatted = valid.map((s) => ({
      starts_at: formatSlotDateTime(s),
      mode: s.mode,
      contact_or_link: s.mode === "ONLINE" ? s.contact_or_link : null,
      branch_address: s.mode === "ONSITE" ? s.branch_address : null,
    }));

    const res = await authFetch(`${API}/company/requests/${scheduleModalReq.id}/schedule-slots`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ slots: formatted, company_note: scheduleNote }),
    });
    const data = await res.json();
    if (!res.ok) return showToast(data.detail || "Error sending slots", "error");

    showToast("Slots sent to MentorFox to relay to the student!");
    setScheduleModalReq(null);
    setSelectedPoolReq(null);
    setScheduleNote("");
    setSlotInputs([{ date: "", time: "", mode: "ONLINE", contact_or_link: "", branch_address: "" }]);
    loadCompanyData();
  };

  const companyConfirmSlot = async (slotId) => {
    const res = await authFetch(`${API}/company/slots/${slotId}/confirm`, { method: "POST" });
    if (res.ok) {
      showToast("Interview confirmed! Student contact details are now unlocked.");
      loadCompanyData();
    }
  };

  const companyUnbookSlot = async () => {
    const res = await authFetch(`${API}/company/slots/${unbookSlotObj.id}/unbook`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reason: unbookReason, note: unbookNote }),
    });
    if (res.ok) {
      showToast("Slot unbooked and student notified to pick another slot.");
      setUnbookSlotObj(null);
      setUnbookNote("");
      loadCompanyData();
    }
  };

  const companyPostInterview = async (threadId, decision) => {
    const res = await authFetch(`${API}/company/threads/${threadId}/post-interview`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ decision, note: postNotes[threadId] || "" }),
    });
    const data = await res.json();
    if (!res.ok) return showToast(data.detail || "Error", "error");
    showToast(`${decision} sent to MentorFox for final relay!`);
    loadCompanyData();
  };

  const saveCompanySettings = async () => {
    const res = await authFetch(`${API}/company/settings`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ accepting_requests: compSettings.accepting_requests }),
    });
    if (res.ok) showToast("Request settings saved!");
  };

  // ---------------- MENTORFOX ADMIN HANDLERS ----------------
  const openRelayModal = (item) => {
    setRelayItem(item);
    setRelayEmailBody(item.default_body);
    setRelaySendEmail(true);
    setRelayUpdateApp(true);
    setHoldNote("");
  };

  const adminSendAndUpdate = async () => {
    const res = await authFetch(`${API}/mentorfox/threads/${relayItem.thread_id}/send-update`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message_to_student: relayEmailBody,
        send_email: relaySendEmail,
        update_app: relayUpdateApp,
      }),
    });
    if (res.ok) {
      showToast("Relayed to student & updated My Applications!");
      setRelayItem(null);
      loadAdminData();
    }
  };

  const adminHold = async () => {
    if (!holdNote.trim()) return showToast("Enter a note/question for the company first.", "error");
    const res = await authFetch(`${API}/mentorfox/threads/${relayItem.thread_id}/hold`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ note_for_company: holdNote }),
    });
    if (res.ok) {
      showToast("Placed on hold and asked the company.");
      setRelayItem(null);
      loadAdminData();
    }
  };

  const adminNudge = async (appId) => {
    const res = await authFetch(`${API}/mentorfox/applications/${appId}/nudge`, { method: "POST" });
    const data = await res.json();
    if (res.ok) {
      showToast(data.message);
      loadAdminData();
    }
  };

  const adminNoMatch = async (appId) => {
    await authFetch(`${API}/mentorfox/applications/${appId}/no-match`, { method: "POST" });
    loadAdminData();
  };

  const adminToggleCompanyApproval = async (userId, approved) => {
    await authFetch(`${API}/mentorfox/companies/${userId}/approve?approved=${approved}`, { method: "POST" });
    loadAdminData();
  };

  const adminResolveMessage = async (msgId) => {
    await authFetch(`${API}/mentorfox/messages/${msgId}/resolve`, { method: "POST" });
    loadAdminData();
  };

  const tag = (f) => (autoFilled[f] ? <span className="badge auto">Auto</span> : null);

  // Filtered company pool
  const filteredPool = poolRequests.filter((r) => {
    if (poolFilters.skill && !r.skills.some((s) => s.toLowerCase().includes(poolFilters.skill.toLowerCase()))) return false;
    if (poolFilters.location && !(r.location || "").toLowerCase().includes(poolFilters.location.toLowerCase())) return false;
    if (poolFilters.work_mode && r.work_mode !== poolFilters.work_mode) return false;
    if (poolFilters.compensation && r.compensation !== poolFilters.compensation) return false;
    if (poolFilters.duration && r.duration !== poolFilters.duration) return false;
    if (poolFilters.pay_min && (r.pay_max || r.pay_min || 0) < Number(poolFilters.pay_min)) return false;
    if (poolFilters.expires_within) {
      const daysLeft = Math.ceil((new Date(r.valid_until) - new Date()) / 864e5);
      if (daysLeft > Number(poolFilters.expires_within)) return false;
    }
    return true;
  });

  // ================= SIGN IN SCREEN =================
  if (!user || !token) {
    return (
      <div className="container" style={{ maxWidth: "500px", marginTop: "40px" }}>
        <div className="card">
          <h2 style={{ marginTop: 0 }}>InternPortal v3 — Sign In</h2>
          <p className="hint">Student • MentorFox Admin • Company</p>

          <div className="nav-actions" style={{ marginBottom: "14px" }}>
            <button className={authMode === "LOGIN" ? "active" : ""} onClick={() => setAuthMode("LOGIN")}>Login</button>
            <button className={authMode === "REGISTER" ? "active" : ""} onClick={() => setAuthMode("REGISTER")}>Register</button>
          </div>

          <form onSubmit={handleAuthSubmit}>
            {authMode === "REGISTER" && (
              <>
                <label>Role *
                  <select value={authForm.role} onChange={(e) => setAuthForm({ ...authForm, role: e.target.value })}>
                    <option value="STUDENT">Student</option>
                    <option value="MENTORFOX">MentorFox Admin</option>
                    <option value="COMPANY">Company</option>
                  </select>
                </label>
                <label>{authForm.role === "COMPANY" ? "Company Name *" : "Full Name *"}
                  <input required value={authForm.name} onChange={(e) => setAuthForm({ ...authForm, name: e.target.value })} />
                </label>
              </>
            )}
            <label>Email *
              <input type="email" required value={authForm.email} onChange={(e) => setAuthForm({ ...authForm, email: e.target.value })} />
            </label>
            <label>Password *
              <input type="password" required value={authForm.password} onChange={(e) => setAuthForm({ ...authForm, password: e.target.value })} />
            </label>
            <button type="submit" className="primary" style={{ width: "100%", marginTop: "8px" }}>
              {authMode === "LOGIN" ? "Sign In" : "Create Account"}
            </button>
          </form>

          <hr style={{ margin: "18px 0" }} />
          <p className="hint" style={{ marginBottom: "8px" }}><strong>Demo Accounts (Password: 1234):</strong></p>
          <div className="nav-actions">
            <button type="button" onClick={() => quickDemoLogin("student@demo.com")}>Student</button>
            <button type="button" onClick={() => quickDemoLogin("mentorfox@demo.com")}>MentorFox Admin</button>
            <button type="button" onClick={() => quickDemoLogin("technova@company.com")}>TechNova (Approved)</button>
            <button type="button" onClick={() => quickDemoLogin("cloudpeak@company.com")}>CloudPeak (Approved)</button>
            <button type="button" onClick={() => quickDemoLogin("nexgen@company.com")}>NexGen (Pending)</button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="container">
      <div className="toast-container">
        {toasts.map((t) => (
          <div key={t.id} className={`toast toast-${t.type}`}>
            {t.message}
          </div>
        ))}
      </div>

      {/* TOP NAVIGATION BAR */}
      <header className="navbar">
        <div>
          <h2 style={{ margin: 0 }}>InternPortal</h2>
          <span className="hint">{user.name} <span className="role-pill">{user.role}</span></span>
        </div>
        <div className="nav-actions">
          {user.role === "STUDENT" && (
            <>
              <button className={studentTab === "APPLY" ? "active" : ""} onClick={() => setStudentTab("APPLY")}>Apply</button>
              <button className={studentTab === "DASHBOARD" ? "active" : ""} onClick={() => setStudentTab("DASHBOARD")}>My Apps</button>
            </>
          )}
          {user.role === "COMPANY" && (
            <>
              <button className={companyTab === "POOL" ? "active" : ""} onClick={() => { setCompanyTab("POOL"); setSelectedPoolReq(null); }}>Requests</button>
              <button className={companyTab === "INTERVIEWS" ? "active" : ""} onClick={() => setCompanyTab("INTERVIEWS")}>Interviews</button>
              <button className={companyTab === "SETTINGS" ? "active" : ""} onClick={() => setCompanyTab("SETTINGS")}>Settings</button>
            </>
          )}
          {user.role === "MENTORFOX" && (
            <>
              <button className={adminTab === "QUEUE" ? "active" : ""} onClick={() => setAdminTab("QUEUE")}>Queue</button>
              <button className={adminTab === "COMPANIES_LOG" ? "active" : ""} onClick={() => setAdminTab("COMPANIES_LOG")}>Companies & Activity</button>
            </>
          )}
          <button onClick={() => setDarkMode(!darkMode)}>{darkMode ? "Light" : "Dark"}</button>
          <button className="bell-btn" onClick={() => setShowBell(!showBell)}>
            <span className="bell-icon">&#128276;</span>
            {notifs.unread_count > 0 && <span className="bell-badge">{notifs.unread_count}</span>}
          </button>
          <button className="role-btn" onClick={logout}>Logout</button>
        </div>
      </header>

      {showBell && (
        <div className="card bell-box">
          <div className="between" style={{ marginBottom: "10px" }}>
            <h4 style={{ margin: 0 }}>Notifications</h4>
            <div className="nav-actions">
              {notifs.unread_count > 0 && <button onClick={markAllNotifsRead} style={{ fontSize: "12px", padding: "4px 10px" }}>Mark all read</button>}
              {notifs.notifications.length > 0 && <button className="danger" onClick={deleteAllNotifs} style={{ fontSize: "12px", padding: "4px 10px" }}>Clear all</button>}
            </div>
          </div>
          {notifs.notifications.length === 0 ? <p className="hint">No notifications yet.</p> : notifs.notifications.map((n) => (
            <div key={n.id} className={`notif-item-card ${n.is_read ? "notif-read" : ""}`}>
              <div className="between" style={{ alignItems: "flex-start" }}>
                <div style={{ flex: 1 }}>
                  <div style={{ display: "flex", gap: "6px", alignItems: "center", marginBottom: "4px" }}>
                    <span className="badge profile">{n.channel}</span>
                    <strong style={{ fontSize: "13px" }}>{n.title}</strong>
                  </div>
                  <p style={{ margin: "0 0 6px", fontSize: "13px", lineHeight: 1.4 }}>{n.message}</p>
                  <span className="notif-time">{n.created_at ? new Date(n.created_at).toLocaleString("en-US", { month: "short", day: "numeric", year: "numeric", hour: "numeric", minute: "2-digit" }) : ""}</span>
                </div>
                <div className="notif-actions">
                  {!n.is_read && <button onClick={() => markNotifRead(n.id)} title="Mark as read" className="notif-action-btn">&#10003;</button>}
                  <button onClick={() => deleteNotif(n.id)} title="Delete" className="notif-action-btn notif-delete-btn">&#10005;</button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* ==================== 1. STUDENT SCREENS (S1–S6) ==================== */}
      {user.role === "STUDENT" && studentTab === "APPLY" && (
        <div className="card">
          <div className="step-bar">
            <span className={step === 1 ? "step-active" : ""}>1. Resume & Info</span>
            <span>→</span>
            <span className={step === 2 ? "step-active" : ""}>2. Skills & Prefs</span>
          </div>

          {step === 1 ? (
            <div>
              <div className="upload-box">
                <label><strong>Upload Resume PDF (PDF only, max 5 MB) *</strong></label>
                <input type="file" accept="application/pdf" onChange={handleResumeUpload} />
                {uploadMsg && <p className="hint">{uploadMsg}</p>}
              </div>

              <h4>From Your Profile</h4>
              <div className="grid">
                <label>Full Name <span className="badge profile">Profile</span>
                  <input value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
                </label>
                <label>Email <span className="badge profile">Profile</span>
                  <input type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
                </label>
              </div>

              <h4>Read From Resume (Editable)</h4>
              <div className="grid">
                <label>College * {tag("college")}
                  <input value={form.college} onChange={(e) => setForm({ ...form, college: e.target.value })} />
                </label>
                <label>Phone * {tag("phone")}
                  <input value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
                </label>
                <label>Department * {tag("department")}
                  <input value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })} />
                </label>
                <label>Year of Study * {tag("year_of_study")}
                  <select value={form.year_of_study} onChange={(e) => setForm({ ...form, year_of_study: e.target.value })}>
                    <option value="">Select Year</option>
                    <option>1st Year</option>
                    <option>2nd Year</option>
                    <option>3rd Year</option>
                    <option>Final Year</option>
                  </select>
                </label>
              </div>
              <div className="right">
                <button className="primary" onClick={handleNextStep}>NEXT →</button>
              </div>
            </div>
          ) : (
            <form onSubmit={handleStudentSubmit}>
              <label><strong>Skills *</strong> {tag("skills")}</label>
              <div className="skill-row">
                <input placeholder="Type skill..." value={skillInput} onChange={(e) => setSkillInput(e.target.value)} />
                <button type="button" onClick={() => {
                  const s = skillInput.trim();
                  if (s && !form.skills.includes(s)) setForm({ ...form, skills: [...form.skills, s] });
                  setSkillInput("");
                }}>+ Add</button>
              </div>
              <div className="chips">
                {form.skills.map((s) => (
                  <span key={s} className="chip">{s} <b onClick={() => setForm({ ...form, skills: form.skills.filter((x) => x !== s) })}>×</b></span>
                ))}
              </div>

              <div className="grid">
                <label>Compensation *
                  <select value={form.compensation} onChange={(e) => setForm({ ...form, compensation: e.target.value })}>
                    <option value="ANY">Any</option>
                    <option value="PAID">Paid</option>
                    <option value="UNPAID">Unpaid</option>
                    <option value="NEGOTIABLE">Negotiable</option>
                  </select>
                </label>
                <label>Work Mode *
                  <select value={form.work_mode} onChange={(e) => setForm({ ...form, work_mode: e.target.value })}>
                    <option value="REMOTE">Remote</option>
                    <option value="ONSITE">On-site</option>
                    <option value="HYBRID">Hybrid</option>
                  </select>
                </label>
                <label>Location {form.work_mode === "REMOTE" ? "(Optional)" : "*"}
                  <input value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} placeholder="e.g. Chennai" />
                </label>
                <label>Start Date *
                  <input type="date" min={tomorrow} value={form.start_date} onChange={(e) => setForm({ ...form, start_date: e.target.value })} />
                </label>
              </div>

              <h4>Optional Info</h4>
              <div className="grid">
                <label>Monthly Pay Min (Rs)
                  <input type="number" min="0" value={form.pay_min} onChange={(e) => setForm({ ...form, pay_min: e.target.value })} placeholder="e.g. 10000" />
                </label>
                <label>Monthly Pay Max (Rs)
                  <input type="number" min="0" value={form.pay_max} onChange={(e) => setForm({ ...form, pay_max: e.target.value })} placeholder="e.g. 20000" />
                </label>
                <label>Duration
                  <select value={form.duration} onChange={(e) => setForm({ ...form, duration: e.target.value })}>
                    <option>Any</option>
                    <option>Up to 3 months</option>
                    <option>Up to 6 months</option>
                    <option>More than 6 months</option>
                  </select>
                </label>
                <label>Portfolio URL {tag("portfolio_url")}
                  <input value={form.portfolio_url} onChange={(e) => setForm({ ...form, portfolio_url: e.target.value })} placeholder="https://github.com/..." />
                </label>
              </div>

              <label>Note to MentorFox
                <textarea rows="2" value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} />
              </label>

              <label><strong>Application Valid Until *</strong> (Sent to MentorFox and opted-in companies; default 30 days)
                <input type="date" min={tomorrow} max={maxValidUntil} value={form.valid_until} onChange={(e) => setForm({ ...form, valid_until: e.target.value })} />
              </label>

              <div className="between">
                <button type="button" onClick={() => setStep(1)}>← BACK</button>
                <button type="submit" className="primary">SUBMIT</button>
              </div>
            </form>
          )}
        </div>
      )}

      {/* S3: MY APPLICATIONS */}
      {user.role === "STUDENT" && studentTab === "DASHBOARD" && (
        <div>
          {studentStats && (
            <div className="stats-row">
              <div className="stat-card"><div className="stat-num">{studentStats.total}</div><div className="stat-label">Total</div></div>
              <div className="stat-card stat-blue"><div className="stat-num">{studentStats.active}</div><div className="stat-label">Active</div></div>
              <div className="stat-card stat-green"><div className="stat-num">{studentStats.approved}</div><div className="stat-label">Approved</div></div>
              <div className="stat-card stat-purple"><div className="stat-num">{studentStats.interviews}</div><div className="stat-label">Interviews</div></div>
            </div>
          )}
          <h3>My Applications</h3>
          {myApps.length === 0 && <p>No applications submitted yet.</p>}
          {myApps.map((a) => {
            const daysLeft = Math.max(0, Math.ceil((new Date(a.valid_until) - new Date()) / 864e5));
            const isOpen = !["WITHDRAWN", "EXPIRED", "APPROVED", "REJECTED"].includes(a.status);
            return (
              <div key={a.id} className="card">
                <div className="between">
                  <div>
                    <strong>{a.compensation} / {a.work_mode}</strong> — {a.skills.slice(0, 4).join(", ")}
                    <p className="hint" style={{ margin: "4px 0 0" }}>
                      Valid until {a.valid_until} ({daysLeft} days left)
                    </p>
                  </div>
                  <span className={`status ${a.status}`}>{a.status}</span>
                </div>

                {a.status === "UNDER_REVIEW" && a.threads.length === 0 && (
                  <p className="hint">In MentorFox queue and opted-in company pool. No company response yet.</p>
                )}
                {a.status === "PROCESSING" && a.threads.length === 0 && (
                  <p className="hint">72 hours passed with no response yet — MentorFox is nudging companies.</p>
                )}

                {/* Per-company thread offers/states */}
                {a.threads.map((t) => {
                  const selectedSlot = t.slots.find((s) => s.state === "SELECTED");
                  const confirmedSlot = t.slots.find((s) => s.state === "CONFIRMED");
                  const cancelledSlots = t.slots.filter((s) => s.state === "CANCELLED");
                  const openSlots = t.slots.filter((s) => s.state === "OPEN");

                  return (
                    <div key={t.thread_id} className="slot-box">
                      <div className="between">
                        <strong>{t.company_name}</strong>
                        <span className="badge profile">{t.state}</span>
                      </div>

                      {cancelledSlots.map((cs) => (
                        <div key={cs.id} className="alert-amber" style={{ marginTop: "8px" }}>
                          <strong>COMPANY UNBOOKED:</strong> {t.company_name} cannot do {cs.starts_at} ({cs.cancel_reason}). Pick another slot below.
                        </div>
                      ))}

                      {t.state === "SLOTS_SENT" && openSlots.length > 0 && (
                        <div style={{ marginTop: "8px" }}>
                          <p className="hint">{t.company_name} sent {openSlots.length} interview slot(s):</p>
                          <button
                            className="primary"
                            onClick={() => {
                              setSlotModalThread(t);
                              setPickedSlotId(openSlots[0].id);
                            }}
                          >
                            CHOOSE A SLOT
                          </button>
                        </div>
                      )}

                      {t.state === "SLOT_PICKED" && selectedSlot && (
                        <div style={{ marginTop: "8px" }}>
                          <p className="hint">
                            <strong>WAITING FOR COMPANY:</strong> You picked {selectedSlot.starts_at} ({selectedSlot.mode}). {t.company_name} must confirm this slot.
                          </p>
                          {openSlots.length > 0 && (
                            <button onClick={() => { setSlotModalThread(t); setPickedSlotId(selectedSlot.id); }}>
                              CHANGE MY PICK
                            </button>
                          )}
                        </div>
                      )}

                      {t.state === "CONFIRMED" && confirmedSlot && (
                        <div style={{ marginTop: "8px" }}>
                          <p className="hint">
                            <strong>INTERVIEW_SCHEDULED:</strong> {confirmedSlot.starts_at} — {confirmedSlot.mode}
                            <br />
                            <strong>Details:</strong>{" "}
                            {confirmedSlot.mode === "ONLINE" ? confirmedSlot.contact_or_link : confirmedSlot.branch_address}
                          </p>
                        </div>
                      )}

                      {t.state === "FINAL_ACCEPTED" && (
                        <p className="hint" style={{ color: "#166534", fontWeight: 600 }}>
                          Accepted by {t.company_name}!
                        </p>
                      )}
                      {t.state === "FINAL_REJECTED" && (
                        <p className="hint" style={{ color: "#991b1b" }}>
                          Not selected after interview with {t.company_name}.
                        </p>
                      )}
                    </div>
                  );
                })}

                {isOpen && (
                  <div className="nav-actions" style={{ marginTop: "12px" }}>
                    <button onClick={() => { setTimelineApp(a); loadTimeline(a.id); }}>Timeline</button>
                    <button onClick={() => { setSettingsApp(a); setExpiryInput(a.valid_until); }}>
                      Edit expiry / Settings
                    </button>
                    <button className="danger" onClick={async () => {
                      if (!window.confirm("Take down this request from the pool?")) return;
                      await authFetch(`${API}/student/applications/${a.id}/withdraw`, { method: "POST" });
                      loadStudentData();
                    }}>
                      Take down
                    </button>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {/* S4: CHOOSE AN INTERVIEW SLOT MODAL */}
      {slotModalThread && (
        <div className="modal-backdrop">
          <div className="card modal-card">
            <h3>{slotModalThread.company_name} — Interview Slots</h3>
            <p className="hint">Sent via MentorFox. Pick one slot below:</p>
            {slotModalThread.slots
              .filter((s) => s.state === "OPEN" || s.state === "SELECTED")
              .map((s) => (
                <label key={s.id} className="radio-card">
                  <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                    <input
                      type="radio"
                      name="slotPick"
                      checked={pickedSlotId === s.id}
                      onChange={() => setPickedSlotId(s.id)}
                    />
                    <div>
                      <strong>{s.starts_at}</strong> [{s.mode}]
                      <div className="hint" style={{ margin: 0 }}>
                        {s.mode === "ONLINE"
                          ? "Contact/link given by company (revealed on confirmation)"
                          : `On-site: ${s.branch_address}`}
                      </div>
                    </div>
                  </div>
                </label>
              ))}
            <div className="between" style={{ marginTop: "14px" }}>
              <button onClick={() => setSlotModalThread(null)}>Cancel</button>
              <button className="primary" onClick={confirmSlotPick}>CONFIRM MY CHOICE</button>
            </div>
          </div>
        </div>
      )}

      {/* S6: APPLICATION SETTINGS (EXPIRY & MENTOR MESSAGE) MODAL */}
      {settingsApp && (
        <div className="modal-backdrop">
          <div className="card modal-card">
            <h3>Application Settings</h3>
            <label>Valid until (max 6 months ahead)
              <input type="date" min={tomorrow} max={maxValidUntil} value={expiryInput} onChange={(e) => setExpiryInput(e.target.value)} />
            </label>
            <div className="nav-actions" style={{ marginBottom: "10px" }}>
              <button type="button" onClick={() => setExpiryInput(addMonthsToDateStr(expiryInput, 1))}>+1 mo</button>
              <button type="button" onClick={() => setExpiryInput(addMonthsToDateStr(expiryInput, 2))}>+2 mo</button>
              <button type="button" className="primary" onClick={saveNewExpiry}>SAVE DATE</button>
            </div>
            <hr />
            <h4>Done early?</h4>
            <button type="button" className="danger" onClick={takeDownNow}>TAKE DOWN NOW</button>
            <p className="hint">Active interviews continue if you take it down.</p>
            <hr />
            <h4>Need something else?</h4>
            <textarea rows="3" placeholder="Message to my mentor..." value={mentorMsgBody} onChange={(e) => setMentorMsgBody(e.target.value)} style={{ width: "100%", boxSizing: "border-box" }} />
            <div className="between" style={{ marginTop: "10px" }}>
              <button type="button" onClick={() => setSettingsApp(null)}>Close</button>
              <button type="button" className="primary" onClick={sendMentorMessage}>SEND TO MENTOR</button>
            </div>
          </div>
        </div>
      )}

      {/* TIMELINE MODAL */}
      {timelineApp && (
        <div className="modal-backdrop">
          <div className="card modal-card">
            <h3>Activity Timeline — #{timelineApp.id}</h3>
            {timelineData.length === 0 ? <p className="hint">No activity recorded yet.</p> : (
              <div className="timeline">
                {timelineData.map((e) => (
                  <div key={e.id} className="timeline-item">
                    <div className="timeline-dot" />
                    <div className="timeline-content">
                      <div className="between">
                        <strong>{e.event}</strong>
                        <span className="badge profile">{e.actor_role}</span>
                      </div>
                      <p className="hint" style={{ margin: "4px 0 0" }}>{e.detail}</p>
                      <p className="hint" style={{ margin: "2px 0 0", fontSize: "11px" }}>{e.created_at ? new Date(e.created_at).toLocaleString() : ""}</p>
                    </div>
                  </div>
                ))}
              </div>
            )}
            <button style={{ marginTop: "12px" }} onClick={() => setTimelineApp(null)}>Close</button>
          </div>
        </div>
      )}

      {/* ==================== 2. COMPANY SCREENS (C1–C6) ==================== */}
      {user.role === "COMPANY" && companyTab === "SETTINGS" && (
        <div className="card">
          <h3>Request Settings (Opt In / Out)</h3>
          <p className="hint">
            Approval Status: <strong>{compSettings.approved ? "Approved by MentorFox" : "Pending MentorFox Approval"}</strong>
          </p>
          <label className="radio-card">
            <div style={{ display: "flex", gap: "10px", alignItems: "center" }}>
              <input
                type="radio"
                checked={compSettings.accepting_requests === true}
                onChange={() => setCompSettings({ ...compSettings, accepting_requests: true })}
              />
              <div>
                <strong>Open for internships</strong>
                <div className="hint" style={{ margin: 0 }}>Students' requests appear in your list.</div>
              </div>
            </div>
          </label>
          <label className="radio-card">
            <div style={{ display: "flex", gap: "10px", alignItems: "center" }}>
              <input
                type="radio"
                checked={compSettings.accepting_requests === false}
                onChange={() => setCompSettings({ ...compSettings, accepting_requests: false })}
              />
              <div>
                <strong>No internship openings</strong>
                <div className="hint" style={{ margin: 0 }}>Hides new requests. Interviews already in progress continue.</div>
              </div>
            </div>
          </label>
          <button className="primary" onClick={saveCompanySettings}>SAVE</button>
        </div>
      )}

      {user.role === "COMPANY" && companyTab === "POOL" && !selectedPoolReq && (
        <div className="card">
          {companyStats && (
            <div className="stats-row">
              <div className="stat-card"><div className="stat-num">{companyStats.pool_count}</div><div className="stat-label">In Pool</div></div>
              <div className="stat-card stat-blue"><div className="stat-num">{companyStats.active_interviews}</div><div className="stat-label">Interviews</div></div>
              <div className="stat-card stat-green"><div className="stat-num">{companyStats.accepted}</div><div className="stat-label">Accepted</div></div>
              <div className="stat-card stat-purple"><div className="stat-num">{companyStats.total_reviewed}</div><div className="stat-label">Reviewed</div></div>
            </div>
          )}
          <h3>Internship Requests Pool ({filteredPool.length})</h3>
          {poolBlocked === "PENDING_APPROVAL" && (
            <div className="alert-amber">Your company is awaiting MentorFox admin approval before pool requests become visible.</div>
          )}
          {poolBlocked === "OPTED_OUT" && (
            <div className="alert-amber">You switched to "No internship openings". Switch to "Open for internships" in Settings to view requests.</div>
          )}

          {!poolBlocked && (
            <>
              <div className="grid" style={{ gridTemplateColumns: "repeat(4, 1fr)" }}>
                <input placeholder="Skill (e.g. React)" value={poolFilters.skill} onChange={(e) => setPoolFilters({ ...poolFilters, skill: e.target.value })} />
                <input placeholder="Location" value={poolFilters.location} onChange={(e) => setPoolFilters({ ...poolFilters, location: e.target.value })} />
                <select value={poolFilters.work_mode} onChange={(e) => setPoolFilters({ ...poolFilters, work_mode: e.target.value })}>
                  <option value="">Work mode (All)</option>
                  <option value="REMOTE">Remote</option>
                  <option value="ONSITE">On-site</option>
                  <option value="HYBRID">Hybrid</option>
                </select>
                <select value={poolFilters.compensation} onChange={(e) => setPoolFilters({ ...poolFilters, compensation: e.target.value })}>
                  <option value="">Compensation (All)</option>
                  <option value="PAID">Paid</option>
                  <option value="UNPAID">Unpaid</option>
                  <option value="NEGOTIABLE">Negotiable</option>
                  <option value="ANY">Any</option>
                </select>
                <input type="number" placeholder="Pay Rs min" value={poolFilters.pay_min} onChange={(e) => setPoolFilters({ ...poolFilters, pay_min: e.target.value })} />
                <select value={poolFilters.duration} onChange={(e) => setPoolFilters({ ...poolFilters, duration: e.target.value })}>
                  <option value="">Duration (All)</option>
                  <option>Up to 3 months</option>
                  <option>Up to 6 months</option>
                  <option>More than 6 months</option>
                </select>
                <select value={poolFilters.expires_within} onChange={(e) => setPoolFilters({ ...poolFilters, expires_within: e.target.value })}>
                  <option value="">Expires within (Any)</option>
                  <option value="7">7 days</option>
                  <option value="14">14 days</option>
                  <option value="30">30 days</option>
                </select>
                <button onClick={() => setPoolFilters({ skill: "", location: "", work_mode: "", compensation: "", duration: "", pay_min: "", expires_within: "" })}>
                  CLEAR
                </button>
              </div>

              <p className="hint">Sorted by: expiring soonest</p>
              {filteredPool.map((r) => {
                const daysLeft = Math.max(0, Math.ceil((new Date(r.valid_until) - new Date()) / 864e5));
                return (
                  <div key={r.id} className="notif-item between">
                    <div>
                      <strong>{r.full_name}</strong> — {r.location || "Remote"} • {r.skills.join(", ")}
                      <div className="hint" style={{ margin: "2px 0 0" }}>
                        {r.compensation}/{r.work_mode} {r.pay_min ? `• Rs ${r.pay_min}-${r.pay_max || r.pay_min}` : ""} • Expires in {daysLeft} days ({r.thread_state})
                      </div>
                    </div>
                    <button onClick={() => setSelectedPoolReq(r)}>View →</button>
                  </div>
                );
              })}
            </>
          )}
        </div>
      )}

      {/* C3: REQUEST DETAIL & ACTIONS */}
      {user.role === "COMPANY" && companyTab === "POOL" && selectedPoolReq && (
        <div className="card">
          <button onClick={() => setSelectedPoolReq(null)}>← Back to requests</button>
          <h3>{selectedPoolReq.full_name} • {selectedPoolReq.compensation}/{selectedPoolReq.work_mode}</h3>
          <p>{selectedPoolReq.college} — {selectedPoolReq.department} ({selectedPoolReq.year_of_study})</p>
          <p><strong>Skills:</strong> {selectedPoolReq.skills.join(", ")}</p>
          <p>
            <strong>Preferences:</strong> Start {selectedPoolReq.start_date} • Location: {selectedPoolReq.location || "Remote"} • Valid until {selectedPoolReq.valid_until}
          </p>
          {selectedPoolReq.note && <p><strong>Note from student:</strong> {selectedPoolReq.note}</p>}

          <div className="nav-actions" style={{ marginBottom: "12px" }}>
            <button onClick={() => openProtectedPdf("company", selectedPoolReq.resume_filename)}>View PDF Resume</button>
            {selectedPoolReq.portfolio_url && (
              <a href={selectedPoolReq.portfolio_url} target="_blank" rel="noreferrer"><button type="button">Portfolio Link</button></a>
            )}
          </div>

          <div className="alert-amber">
            {selectedPoolReq.contact_unlocked ? (
              <span><strong>Contact Unlocked:</strong> {selectedPoolReq.email} • {selectedPoolReq.phone}</span>
            ) : (
              <span>Contact details (email & phone) unlock after Accept or a confirmed interview.</span>
            )}
          </div>

          <div className="nav-actions" style={{ marginTop: "14px" }}>
            <button className="danger" onClick={() => companySilentReject(selectedPoolReq.id)}>
              REJECT (Hidden from list)
            </button>
            <button
              disabled={selectedPoolReq.compensation === "PAID"}
              title={selectedPoolReq.compensation === "PAID" ? "Paid requests require an interview first" : ""}
              onClick={() => companyDirectAccept(selectedPoolReq.id)}
            >
              ACCEPT {selectedPoolReq.compensation === "PAID" ? "(Interview First)" : ""}
            </button>
            <button className="primary" onClick={() => setScheduleModalReq(selectedPoolReq)}>
              SCHEDULE INTERVIEW
            </button>
          </div>
        </div>
      )}

      {/* C4: SCHEDULE INTERVIEW MODAL */}
      {scheduleModalReq && (
        <div className="modal-backdrop">
          <div className="card modal-card" style={{ maxWidth: "680px" }}>
            <h3>Schedule Interview — {scheduleModalReq.full_name}</h3>
            <p className="hint">Add one or more future slots. Slots go to MentorFox first, who sends them to the student.</p>
            {slotInputs.map((s, idx) => (
              <div key={idx} className="slot-picker-row">
                <input type="date" min={tomorrow} value={s.date} onChange={(e) => {
                  const copy = [...slotInputs]; copy[idx].date = e.target.value; setSlotInputs(copy);
                }} />
                <input type="time" value={s.time} onChange={(e) => {
                  const copy = [...slotInputs]; copy[idx].time = e.target.value; setSlotInputs(copy);
                }} />
                <select value={s.mode} onChange={(e) => {
                  const copy = [...slotInputs]; copy[idx].mode = e.target.value; setSlotInputs(copy);
                }}>
                  <option value="ONLINE">Online</option>
                  <option value="ONSITE">On-site</option>
                </select>
                {s.mode === "ONLINE" ? (
                  <input placeholder="Meeting link or phone *" value={s.contact_or_link} onChange={(e) => {
                    const copy = [...slotInputs]; copy[idx].contact_or_link = e.target.value; setSlotInputs(copy);
                  }} />
                ) : (
                  <input placeholder="Branch address *" value={s.branch_address} onChange={(e) => {
                    const copy = [...slotInputs]; copy[idx].branch_address = e.target.value; setSlotInputs(copy);
                  }} />
                )}
              </div>
            ))}
            <button type="button" onClick={() => setSlotInputs([...slotInputs, { date: "", time: "", mode: "ONLINE", contact_or_link: "", branch_address: "" }])}>
              + ADD SLOT
            </button>
            <label style={{ marginTop: "10px" }}>Message to student (optional)
              <input value={scheduleNote} onChange={(e) => setScheduleNote(e.target.value)} />
            </label>
            <div className="between" style={{ marginTop: "12px" }}>
              <button onClick={() => setScheduleModalReq(null)}>CANCEL</button>
              <button className="primary" onClick={companySendSlots}>SEND SLOTS</button>
            </div>
          </div>
        </div>
      )}

      {/* C5 & C6: COMPANY INTERVIEWS DASHBOARD */}
      {user.role === "COMPANY" && companyTab === "INTERVIEWS" && (
        <div className="card">
          <h3>Interviews Dashboard</h3>
          <div className="nav-actions" style={{ marginBottom: "14px" }}>
            {["ALL", "SLOT_PICKED", "CONFIRMED", "SLOTS_SENT", "DONE"].map((f) => (
              <button key={f} className={interviewFilter === f ? "active" : ""} onClick={() => setInterviewFilter(f)}>
                {f}
              </button>
            ))}
          </div>

          {interviews
            .filter((t) => {
              if (interviewFilter === "ALL") return true;
              if (interviewFilter === "DONE") return t.state.startsWith("FINAL_");
              return t.state === interviewFilter;
            })
            .map((t) => {
              const picked = t.slots.find((s) => s.state === "SELECTED");
              const confirmed = t.slots.find((s) => s.state === "CONFIRMED");
              return (
                <div key={t.thread_id} className="slot-box">
                  <div className="between">
                    <strong>{t.full_name} ({t.compensation}/{t.work_mode})</strong>
                    <span className="badge profile">{t.state}</span>
                  </div>
                  {t.email && <p className="hint">Contact: {t.email} • {t.phone}</p>}

                  {t.state === "SLOT_PICKED" && picked && (
                    <div style={{ marginTop: "8px" }}>
                      <p>Student picked: <strong>{picked.starts_at} ({picked.mode})</strong></p>
                      <div className="nav-actions">
                        <button className="primary" onClick={() => companyConfirmSlot(picked.id)}>CONFIRM</button>
                        <button className="danger" onClick={() => setUnbookSlotObj(picked)}>UNBOOK</button>
                      </div>
                    </div>
                  )}

                  {t.state === "CONFIRMED" && confirmed && (
                    <div style={{ marginTop: "8px" }}>
                      <p>Confirmed: <strong>{confirmed.starts_at} ({confirmed.mode})</strong></p>
                      <div className="nav-actions" style={{ marginBottom: "10px" }}>
                        <button className="danger" onClick={() => setUnbookSlotObj(confirmed)}>UNBOOK</button>
                      </div>
                      <div className="skill-row">
                        <input
                          placeholder="After the interview note (optional)"
                          value={postNotes[t.thread_id] || ""}
                          onChange={(e) => setPostNotes({ ...postNotes, [t.thread_id]: e.target.value })}
                        />
                        <button className="primary" onClick={() => companyPostInterview(t.thread_id, "APPROVED")}>ACCEPT</button>
                        <button className="danger" onClick={() => companyPostInterview(t.thread_id, "REJECTED")}>REJECT</button>
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
        </div>
      )}

      {/* C6: UNBOOK MODAL */}
      {unbookSlotObj && (
        <div className="modal-backdrop">
          <div className="card modal-card">
            <h3>Unbook Slot — {unbookSlotObj.starts_at}</h3>
            <label>Reason *
              <select value={unbookReason} onChange={(e) => setUnbookReason(e.target.value)}>
                <option>Busy / Schedule Conflict</option>
                <option>Emergency</option>
                <option>Interviewer Unavailable</option>
                <option>Other</option>
              </select>
            </label>
            <label>Additional Note (optional)
              <input value={unbookNote} onChange={(e) => setUnbookNote(e.target.value)} />
            </label>
            <div className="between">
              <button onClick={() => setUnbookSlotObj(null)}>CANCEL</button>
              <button className="danger" onClick={companyUnbookSlot}>UNBOOK & NOTIFY</button>
            </div>
          </div>
        </div>
      )}

      {/* ==================== 3. MENTORFOX ADMIN SCREENS (M1–M3) ==================== */}
      {user.role === "MENTORFOX" && adminTab === "QUEUE" && (
        <div className="card">
          {adminStats && (
            <div className="stats-row">
              <div className="stat-card stat-amber"><div className="stat-num">{adminStats.to_send}</div><div className="stat-label">To Send</div></div>
              <div className="stat-card stat-red"><div className="stat-num">{adminStats.sla_breaches}</div><div className="stat-label">SLA Breaches</div></div>
              <div className="stat-card stat-blue"><div className="stat-num">{adminStats.total_active}</div><div className="stat-label">Active Apps</div></div>
              <div className="stat-card stat-purple"><div className="stat-num">{adminStats.pending_companies}</div><div className="stat-label">Pending Co.</div></div>
            </div>
          )}
          <h3>MentorFox Admin Queue</h3>
          <div className="nav-actions" style={{ marginBottom: "14px" }}>
            <button className={queueFilter === "TO_SEND" ? "active" : ""} onClick={() => setQueueFilter("TO_SEND")}>
              To Send ({adminData.to_send.length})
            </button>
            <button className={queueFilter === "ATTENTION" ? "active" : ""} onClick={() => setQueueFilter("ATTENTION")}>
              Attention ({adminData.attention.length})
            </button>
            <button className={queueFilter === "ALL" ? "active" : ""} onClick={() => setQueueFilter("ALL")}>
              All ({adminData.all_requests.length})
            </button>
          </div>

          {queueFilter === "TO_SEND" && (
            <div>
              {adminData.to_send.length === 0 && <p>No pending company responses to relay.</p>}
              {adminData.to_send.map((item) => (
                <div key={item.thread_id} className="notif-item between">
                  <div>
                    <strong>{item.event_label}</strong>
                    <div className="hint" style={{ margin: "2px 0 0" }}>
                      Student: {item.student_name} ({item.compensation}/{item.work_mode}) → Target Status: {item.target_status}
                    </div>
                  </div>
                  <button className="primary" onClick={() => openRelayModal(item)}>REVIEW & SEND</button>
                </div>
              ))}
            </div>
          )}

          {(queueFilter === "ATTENTION" || queueFilter === "ALL") && (
            <div>
              {(queueFilter === "ATTENTION" ? adminData.attention : adminData.all_requests).map((a) => (
                <div key={a.id} className="notif-item between">
                  <div>
                    <strong>#{a.id} {a.full_name}</strong> ({a.compensation}/{a.work_mode}) — <span className={`status ${a.status}`}>{a.status}</span>
                    <div className="hint" style={{ margin: "2px 0 0" }}>
                      SLA: {a.hrs_left > 0 ? `${a.hrs_left}h left` : "72h passed"} • Valid until {a.valid_until}
                    </div>
                  </div>
                  <div className="nav-actions">
                    <button onClick={() => openProtectedPdf("mentorfox", a.resume_filename)}>Resume</button>
                    <button onClick={() => adminNudge(a.id)}>NUDGE COMPANIES</button>
                    <button className="danger" onClick={() => adminNoMatch(a.id)}>NO MATCH</button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* M2: REVIEW & SEND RELAY MODAL */}
      {relayItem && (
        <div className="modal-backdrop">
          <div className="card modal-card" style={{ maxWidth: "620px" }}>
            <h3>Review & Send — {relayItem.event_label}</h3>
            {relayItem.slots.length > 0 && (
              <div style={{ marginBottom: "10px" }}>
                <strong>Offered Slots:</strong>
                {relayItem.slots.map((s) => (
                  <div key={s.id} className="hint">• {s.starts_at} ({s.mode}: {s.contact_or_link || s.branch_address})</div>
                ))}
              </div>
            )}
            <label>E-mail / Message to Student (Editable)
              <textarea rows="5" value={relayEmailBody} onChange={(e) => setRelayEmailBody(e.target.value)} />
            </label>
            <div className="nav-actions" style={{ marginBottom: "10px" }}>
              <label style={{ flexDirection: "row", alignItems: "center" }}>
                <input type="checkbox" checked={relaySendEmail} onChange={(e) => setRelaySendEmail(e.target.checked)} /> Send e-mail
              </label>
              <label style={{ flexDirection: "row", alignItems: "center" }}>
                <input type="checkbox" checked={relayUpdateApp} onChange={(e) => setRelayUpdateApp(e.target.checked)} /> Update My Applications ({relayItem.target_status})
              </label>
            </div>
            <div className="skill-row">
              <input placeholder="Question for company if holding..." value={holdNote} onChange={(e) => setHoldNote(e.target.value)} />
              <button type="button" onClick={adminHold}>HOLD</button>
            </div>
            <div className="between" style={{ marginTop: "12px" }}>
              <button onClick={() => setRelayItem(null)}>Cancel</button>
              <button className="primary" onClick={adminSendAndUpdate}>SEND & UPDATE</button>
            </div>
          </div>
        </div>
      )}

      {/* M3: COMPANIES, STUDENT MESSAGES & READ-ONLY ACTIVITY LOG */}
      {user.role === "MENTORFOX" && adminTab === "COMPANIES_LOG" && (
        <div>
          <div className="card">
            <h3>Companies Approval & Opt-In Status</h3>
            <table>
              <thead>
                <tr><th>Company</th><th>Email</th><th>Receiving</th><th>Approval</th><th>Action</th></tr>
              </thead>
              <tbody>
                {adminData.companies.map((c) => (
                  <tr key={c.user_id}>
                    <td>{c.name}</td>
                    <td>{c.email}</td>
                    <td>{c.accepting_requests ? "Open" : "Opted out"}</td>
                    <td>{c.approved ? "Approved" : "Pending"}</td>
                    <td>
                      {c.approved ? (
                        <button className="danger" onClick={() => adminToggleCompanyApproval(c.user_id, false)}>Revoke</button>
                      ) : (
                        <button className="primary" onClick={() => adminToggleCompanyApproval(c.user_id, true)}>APPROVE</button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="card">
            <h3>Student Mentor Messages</h3>
            {adminData.mentor_messages.length === 0 ? <p>No messages from students.</p> : adminData.mentor_messages.map((m) => (
              <div key={m.id} className="notif-item between">
                <div>
                  <strong>{m.student_name}</strong> {m.application_id ? `(Request #${m.application_id})` : ""}: {m.body}
                </div>
                {m.status === "OPEN" ? (
                  <button onClick={() => adminResolveMessage(m.id)}>Mark Resolved</button>
                ) : (
                  <span className="badge auto">RESOLVED</span>
                )}
              </div>
            ))}
          </div>

          <div className="card">
            <h3>Activity Log (Read-Only)</h3>
            {adminData.activity_log.map((l) => (
              <div key={l.id} className="notif-item">
                <span className="badge profile">{l.actor_role}</span> <strong>{l.event}</strong> (#{l.application_id}) — {l.detail}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}