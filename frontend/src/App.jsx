import { useEffect, useState } from "react";
import { useDispatch } from "react-redux";
import "./App.css";
import { newConversation } from "./features/assistant/assistantSlice";
import StudentProfile from "./StudentProfile";
import AssistantChat from "./AssistantChat";
import CompanyDashboard from "./CompanyDashboard";
import SignupForms from "./SignupForms";
 
const API = import.meta.env.VITE_API_URL || "";
 
function App() {
  const dispatch = useDispatch();
  const [activeView, setActiveView] = useState("home");
  const [loginType, setLoginType] = useState("student");
  const [jobs, setJobs] = useState([]);
  const [events, setEvents] = useState([]);
  const [applications, setApplications] = useState([]);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [search, setSearch] = useState("");
  const [message, setMessage] = useState("");
  const [eventMessage, setEventMessage] = useState("");
  const [applicationMessage, setApplicationMessage] = useState("");
  const [loggedIn, setLoggedIn] = useState(false);
  const [companyLoggedIn, setCompanyLoggedIn] = useState(
    Boolean(localStorage.getItem("company_access_token"))
  );
  const isAuthenticated = loggedIn || companyLoggedIn;
  const [studentName, setStudentName] = useState("Student");
  const [selectedJob, setSelectedJob] = useState(null);
  const [resumeFile, setResumeFile] = useState(null);
  const [jobFilter, setJobFilter] = useState("All"); // chip filter on Jobs page
  const [appFilter, setAppFilter] = useState("All"); // chip filter on Applications page
 
  function goTo(view) {
    setActiveView(view);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }
 
  function handleUnauthorized() {
    localStorage.removeItem("access_token");
    dispatch(newConversation());   // Lab 2: the next student must not see this chat
    setLoggedIn(false);
    setApplications([]);
    setSelectedJob(null);
    setMessage("Your session expired. Please log in again.");
    goTo("home");
  }
 
  function handleLogout() {
    localStorage.removeItem("access_token");
    localStorage.removeItem("company_access_token");
    dispatch(newConversation());   // Lab 2: the next student must not see this chat
    setLoggedIn(false);
    setCompanyLoggedIn(false);
    setApplications([]);
    setSelectedJob(null);
    setStudentName("Student");
    setMessage("You have been logged out.");
    goTo("home");
  }
 
  async function loadJobs(query = "") {
    try {
      const response = await fetch(
        `${API}/jobs?page_size=20&q=${encodeURIComponent(query)}`
      );
 
      if (!response.ok) {
        throw new Error("Unable to load jobs");
      }
 
      setJobs(await response.json());
    } catch {
      setMessage("Unable to connect to the backend.");
    }
  }
 
  async function loadEvents() {
    try {
      const response = await fetch(`${API}/events?page_size=20`);
 
      if (!response.ok) {
        throw new Error("Unable to load events");
      }
 
      setEvents(await response.json());
    } catch {
      setEventMessage("Unable to load events.");
    }
  }
 
  async function loadApplications(
    token = localStorage.getItem("access_token")
  ) {
    if (!token) return;
 
    const response = await fetch(`${API}/applications/me`, {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });
 
    if (response.status === 401) {
      handleUnauthorized();
      return;
    }
 
    if (response.ok) {
      setApplications(await response.json());
    }
  }
 
  async function login(event) {
    event.preventDefault();
    setMessage("");
 
    try {
      const response = await fetch(`${API}/auth/student/login`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          email: email.trim(),
          password,
        }),
      });
 
      const data = await response.json();
 
      if (!response.ok) {
        setMessage(data.detail || "Invalid email or password.");
        return;
      }
 
      localStorage.setItem("access_token", data.access_token);
      setLoggedIn(true);
      setStudentName(data.student?.name || "Student");
      setMessage(`Welcome, ${data.student.name}!`);
 
      await loadApplications(data.access_token);
 
      // Home remains the logged-in dashboard.
      goTo("home");
    } catch {
      setMessage("Unable to connect to the backend.");
    }
  }
 
  async function viewDetails(jobId) {
    try {
      const response = await fetch(`${API}/jobs/${jobId}`);
 
      if (!response.ok) {
        throw new Error("Unable to load job details");
      }
 
      setSelectedJob(await response.json());
      setResumeFile(null);
      setApplicationMessage("");
    } catch {
      setApplicationMessage("Unable to load job details.");
    }
  }
 
  async function applyToJob(jobId) {
    const token = localStorage.getItem("access_token");
 
    if (!token) {
      setApplicationMessage("Please log in before applying.");
      return;
    }
 
    if (!resumeFile) {
      setApplicationMessage("Please select a resume file first.");
      return;
    }
 
    const formData = new FormData();
    formData.append("resume", resumeFile);
 
    const response = await fetch(`${API}/applications/jobs/${jobId}`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
      },
      body: formData,
    });
 
    if (response.status === 401) {
      handleUnauthorized();
      setApplicationMessage("Your session expired. Please log in again.");
      return;
    }
 
    const data = await response.json();
 
    if (!response.ok) {
      setApplicationMessage(data.detail || "Application failed.");
      return;
    }
 
    setApplicationMessage(
      `Application submitted successfully. Application ID: ${data.id}`
    );
 
    await loadApplications(token);
  }
 
  async function registerForEvent(eventId) {
    const token = localStorage.getItem("access_token");
 
    if (!token) {
      setEventMessage("Please log in before registering for an event.");
      return;
    }
 
    const response = await fetch(`${API}/events/${eventId}/register`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });
 
    if (response.status === 401) {
      handleUnauthorized();
      setEventMessage("Your session expired. Please log in again.");
      return;
    }
 
    const data = await response.json();
 
    if (!response.ok) {
      setEventMessage(data.detail || "Registration failed.");
      return;
    }
 
    setEventMessage(`Successfully registered for event ${data.event_id}!`);
  }
 
  useEffect(() => {
    loadJobs();
    loadEvents();
 
    const token = localStorage.getItem("access_token");
 
    if (!token) return;
 
    async function verifySession() {
      const response = await fetch(`${API}/students/me/profile`, {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });
 
      if (!response.ok) {
        handleUnauthorized();
        return;
      }
 
      const profile = await response.json();
 
      setLoggedIn(true);
      setStudentName(profile.name || "Student");
 
      await loadApplications(token);
    }
 
    verifySession();
  }, []);
 
  /* ---------- Small helpers for the Handshake look ---------- */
 
  const initials = (text = "") =>
    text
      .split(" ")
      .filter(Boolean)
      .map((word) => word[0])
      .join("")
      .slice(0, 2)
      .toUpperCase() || "?";
 
  const formatMoney = (salary) =>
    salary === null || salary === undefined || salary === ""
      ? "Pay not listed"
      : `$${Number(salary).toLocaleString()}`;
 
  const formatDate = (value) => {
    if (!value) return "";
    const date = new Date(value);
    return Number.isNaN(date.getTime())
      ? value
      : date.toLocaleDateString("en-US", {
          month: "short",
          day: "numeric",
          year: "numeric",
          // "2026-12-15" (date only) must be read as UTC, otherwise it shows a day early
          timeZone: /^\d{4}-\d{2}-\d{2}$/.test(value) ? "UTC" : undefined,
        });
  };
 
  const dateTile = (value) => {
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return { month: "", day: "" };
    return {
      month: date.toLocaleDateString("en-US", { month: "short", timeZone: "UTC" }).toUpperCase(),
      day: date.getUTCDate(),
    };
  };
 
  /* ---------- Public pages ---------- */
 
  function renderLogin() {
    return (
      <section className="auth-wrap">
        <div className="login-card">
          <div className="auth-logo">H</div>
 
          <div className="login-tabs">
            <button
              type="button"
              className={loginType === "student" ? "active-tab" : ""}
              onClick={() => {
                setLoginType("student");
                setMessage("");
              }}
            >
              Student
            </button>
 
            <button
              type="button"
              className={loginType === "company" ? "active-tab" : ""}
              onClick={() => {
                setLoginType("company");
                setMessage("");
              }}
            >
              Employer
            </button>
          </div>
 
          {loginType === "student" && (
            <>
              <h2>Log in to Handshake</h2>
              <p className="muted-text">
                Apply for jobs, manage your profile, and register for events.
              </p>
 
              <form className="login-form" onSubmit={login}>
                <label>
                  Email
                  <input
                    type="email"
                    placeholder="student0001@pair11.test"
                    value={email}
                    onChange={(event) => setEmail(event.target.value)}
                    required
                  />
                </label>
 
                <label>
                  Password
                  <input
                    type="password"
                    placeholder="Password"
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                    required
                  />
                </label>
 
                <button className="login-button" type="submit">
                  Continue
                </button>
              </form>
 
              {message && <p className="message">{message}</p>}
 
              <p className="auth-switch">
                New here?{" "}
                <button type="button" className="link-button" onClick={() => goTo("signup")}>
                  Create an account
                </button>
              </p>
            </>
          )}
 
          {loginType === "company" && (
            <div className="company-login-wrapper">
              <CompanyDashboard
                activeSection="company-home"
                onLogin={() => {
                  setCompanyLoggedIn(true);
                  setLoginType("company");
                  goTo("company");
                }}
                onLogout={() => {
                  setCompanyLoggedIn(false);
                  goTo("home");
                }}
              />
            </div>
          )}
        </div>
      </section>
    );
  }
 
  /* ---------- Sidebar ---------- */
 
  function sidebarLink(view, label, icon, isActive) {
    const active = isActive ?? activeView === view;
    return (
      <button
        key={view}
        type="button"
        className={active ? "sidebar-link active" : "sidebar-link"}
        onClick={() => goTo(view)}
      >
        <span className="sidebar-icon" aria-hidden="true">{icon}</span>
        {label}
      </button>
    );
  }
 
  function renderSidebar() {
    if (companyLoggedIn) {
      return (
        <aside className="student-sidebar company-sidebar">
          <div className="sidebar-profile">
            <div className="sidebar-avatar">CO</div>
            <div>
              <strong>Company</strong>
              <span>Employer</span>
            </div>
          </div>
 
          {sidebarLink("company", "Dashboard", "⌂", activeView === "company" || activeView === "home")}
          {sidebarLink("company-jobs", "Manage Jobs", "▤")}
          {sidebarLink("company-events", "Manage Events", "▦")}
          {sidebarLink("company-applications", "Applications", "✉")}
          {sidebarLink("company-students", "Students", "☺")}
          {sidebarLink("company-profile", "Company Profile", "◎")}
 
          <p className="sidebar-footer">Pair 11 · DATA 260</p>
        </aside>
      );
    }
 
    return (
      <aside className="student-sidebar">
        <div className="sidebar-profile">
          <div className="sidebar-avatar">{initials(studentName)}</div>
          <div>
            <strong>{studentName}</strong>
            <span>San José State University</span>
          </div>
        </div>
 
        {sidebarLink("home", "Home", "⌂")}
        {sidebarLink("jobs", "Jobs", "▤")}
        {sidebarLink("applications", "Applications", "✉")}
        {sidebarLink("events", "Events", "▦")}
        {sidebarLink("assistant", "AI Assistant", "✦")}
        {sidebarLink("profile", "Profile", "◎")}
 
        <p className="sidebar-footer">Pair 11 · DATA 260</p>
      </aside>
    );
  }
 
  /* ---------- Jobs (list on the left, details on the right) ---------- */
 
  function renderJobs() {
    const categories = [...new Set(jobs.map((job) => job.category).filter(Boolean))];
 
    const visibleJobs = jobs.filter((job) => {
      if (jobFilter === "All") return true;
      if (jobFilter === "Remote") return job.is_remote;
      if (jobFilter === "On-site") return !job.is_remote;
      return job.category === jobFilter;
    });
 
    return (
      <section className="page-section jobs-section">
        <div className="page-title-row">
          <h2>Jobs</h2>
        </div>
 
        <form
          className="search-form"
          onSubmit={(event) => {
            event.preventDefault();
            loadJobs(search);
          }}
        >
          <input
            placeholder="Search by job title, skill, or category"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
          <button className="search-button" type="submit">
            Search
          </button>
        </form>
 
        <div className="filter-chips">
          {["All", "Remote", "On-site", ...categories].map((filter) => (
            <button
              key={filter}
              type="button"
              className={jobFilter === filter ? "chip active" : "chip"}
              onClick={() => setJobFilter(filter)}
            >
              {filter}
            </button>
          ))}
        </div>
 
        <p className="result-count">{visibleJobs.length} jobs</p>
 
        {visibleJobs.length === 0 ? (
          <div className="empty-state">No jobs match your search.</div>
        ) : (
          <div className={selectedJob ? "jobs-split has-detail" : "jobs-split"}>
            <div className="job-list">
              {visibleJobs.map((job) => (
                <article
                  key={job.id}
                  className={selectedJob?.id === job.id ? "job-row selected" : "job-row"}
                  onClick={() => viewDetails(job.id)}
                >
                  <div className="logo-tile">{(job.title || "?")[0]}</div>
 
                  <div className="job-row-body">
                    <h3>{job.title}</h3>
                    <p className="job-row-meta">
                      {formatMoney(job.salary)} · {job.is_remote ? "Remote" : "On-site"} ·{" "}
                      {job.location}
                    </p>
                    <p className="job-row-sub">
                      {job.category}
                      {job.deadline && ` · apply by ${formatDate(job.deadline)}`}
                    </p>
                  </div>
                </article>
              ))}
            </div>
 
            {selectedJob && (
              <aside className="job-detail">
                <button
                  className="close-button"
                  type="button"
                  onClick={() => setSelectedJob(null)}
                  aria-label="Close job details"
                >
                  ✕
                </button>
 
                <div className="logo-tile large">{(selectedJob.title || "?")[0]}</div>
                <h2>{selectedJob.title}</h2>
                <p className="job-row-meta">
                  {selectedJob.location} · {selectedJob.is_remote ? "Remote friendly" : "On-site"}
                </p>
 
                <div className="detail-facts">
                  <div>
                    <span>Pay</span>
                    <strong>{formatMoney(selectedJob.salary)}</strong>
                  </div>
                  <div>
                    <span>Category</span>
                    <strong>{selectedJob.category}</strong>
                  </div>
                  <div>
                    <span>Deadline</span>
                    <strong>{formatDate(selectedJob.deadline)}</strong>
                  </div>
                  <div>
                    <span>Skills</span>
                    <strong>{selectedJob.skills || "Not provided"}</strong>
                  </div>
                </div>
 
                <h3>About the job</h3>
                <p className="detail-description">{selectedJob.description}</p>
 
                <div className="apply-box">
                  <h3>Apply for this job</h3>
                  <label className="file-label">
                    Attach your resume
                    <input
                      type="file"
                      accept=".pdf,.doc,.docx"
                      onChange={(event) => setResumeFile(event.target.files[0])}
                    />
                  </label>
 
                  <button
                    className="apply-button"
                    type="button"
                    onClick={() => applyToJob(selectedJob.id)}
                  >
                    Submit Application
                  </button>
 
                  {applicationMessage && (
                    <p className="application-message">{applicationMessage}</p>
                  )}
                </div>
              </aside>
            )}
          </div>
        )}
      </section>
    );
  }
 
  /* ---------- Applications ---------- */
 
  function renderApplications() {
    const statuses = ["All", "Pending", "Reviewed", "Accepted", "Rejected"];
    const visible = applications.filter(
      (application) => appFilter === "All" || application.status === appFilter
    );
 
    return (
      <section className="page-section applications-section">
        <div className="page-title-row">
          <h2>My applications</h2>
        </div>
 
        <div className="filter-chips">
          {statuses.map((status) => (
            <button
              key={status}
              type="button"
              className={appFilter === status ? "chip active" : "chip"}
              onClick={() => setAppFilter(status)}
            >
              {status}
            </button>
          ))}
        </div>
 
        {!isAuthenticated && (
          <div className="empty-state">Please log in to view your applications.</div>
        )}
 
        {isAuthenticated && visible.length === 0 && (
          <div className="empty-state">No applications here yet.</div>
        )}
 
        <div className="job-list">
          {visible.map((application) => {
            const job = jobs.find((item) => item.id === application.job_id);
            return (
              <article className="job-row static" key={application.id}>
                <div className="logo-tile">{(job?.title || "J")[0]}</div>
 
                <div className="job-row-body">
                  <h3>{job?.title || `Job #${application.job_id}`}</h3>
                  <p className="job-row-meta">
                    Application #{application.id} · Applied {formatDate(application.applied_at)}
                  </p>
                </div>
 
                <span className={`status-badge status-${(application.status || "").toLowerCase()}`}>
                  {application.status}
                </span>
              </article>
            );
          })}
        </div>
      </section>
    );
  }
 
  /* ---------- Events ---------- */
 
  function renderEvents() {
    return (
      <section className="page-section events-section">
        <div className="page-title-row">
          <h2>Events</h2>
        </div>
        <p className="muted-text">Career fairs, info sessions and workshops.</p>
 
        {eventMessage && <p className="event-message">{eventMessage}</p>}
 
        {events.length === 0 && <div className="empty-state">No upcoming events.</div>}
 
        <div className="job-list">
          {events.map((event) => {
            const tile = dateTile(event.event_date);
            return (
              <article className="job-row static event-row" key={event.id}>
                <div className="date-tile">
                  <span>{tile.month}</span>
                  <strong>{tile.day}</strong>
                </div>
 
                <div className="job-row-body">
                  <h3>{event.name}</h3>
                  <p className="job-row-meta">
                    {formatDate(event.event_date)} at {event.event_time} · {event.location}
                  </p>
                  <p className="job-row-sub">
                    {event.eligibility || "All students"} · {event.description}
                  </p>
                </div>
 
                <button
                  className="register-button"
                  type="button"
                  onClick={() => registerForEvent(event.id)}
                >
                  Register
                </button>
              </article>
            );
          })}
        </div>
      </section>
    );
  }
 
  /* ---------- Home ---------- */
 
  function renderHome() {
    if (companyLoggedIn) {
      return (
        <CompanyDashboard
          activeSection={activeView}
          onLogin={() => setCompanyLoggedIn(true)}
          onLogout={() => {
            setCompanyLoggedIn(false);
            goTo("home");
          }}
        />
      );
    }
 
    if (loggedIn) {
      return (
        <section className="student-dashboard-home">
          <h1>Welcome back, {studentName.split(" ")[0]}</h1>
 
          <section className="search-ready-card">
            <div>
              <h2>Get search-ready</h2>
              <p>Set up your profile to find the right opportunities.</p>
            </div>
 
            <div className="setup-checklist">
              <p className="done">✓ Upload a resume</p>
              <p>○ Complete your profile</p>
              <p>○ Review your job search preferences</p>
              <button type="button" onClick={() => goTo("profile")}>
                Go to profile
              </button>
            </div>
          </section>
 
          <div className="section-head">
            <h2>Jobs for you</h2>
            <button type="button" className="link-button" onClick={() => goTo("jobs")}>
              See all
            </button>
          </div>
 
          <div className="mini-card-grid">
            {jobs.slice(0, 4).map((job) => (
              <article
                key={job.id}
                className="mini-card"
                onClick={() => {
                  goTo("jobs");
                  viewDetails(job.id);
                }}
              >
                <div className="logo-tile">{(job.title || "?")[0]}</div>
                <h3>{job.title}</h3>
                <p>{job.location}</p>
                <span className="tag">{job.is_remote ? "Remote" : job.category}</span>
              </article>
            ))}
          </div>
 
          <div className="section-head">
            <h2>Upcoming events</h2>
            <button type="button" className="link-button" onClick={() => goTo("events")}>
              See all
            </button>
          </div>
 
          <div className="mini-card-grid">
            {events.slice(0, 4).map((event) => {
              const tile = dateTile(event.event_date);
              return (
                <article key={event.id} className="mini-card" onClick={() => goTo("events")}>
                  <div className="date-tile small">
                    <span>{tile.month}</span>
                    <strong>{tile.day}</strong>
                  </div>
                  <h3>{event.name}</h3>
                  <p>{event.location}</p>
                </article>
              );
            })}
          </div>
 
          <section className="career-center-card">
            <div>
              <h2>San José State University Career Center</h2>
              <p>Get help from your career center</p>
            </div>
 
            <div className="career-actions">
              <button type="button" onClick={() => goTo("jobs")}>Browse Jobs</button>
              <button type="button" onClick={() => goTo("events")}>Browse Events</button>
              <button type="button" onClick={() => goTo("profile")}>Resources</button>
            </div>
          </section>
 
          <section className="skills-card">
            <div>
              <h2>Ask the AI Assistant</h2>
              <p>Find jobs and events that fit you, just by asking.</p>
            </div>
 
            <button type="button" onClick={() => goTo("assistant")}>
              Start chatting
            </button>
          </section>
        </section>
      );
    }
 
    // Logged-out landing page (below the hero)
    return (
      <section className="feature-strip">
        <article>
          <span className="feature-icon">01</span>
          <h3>Find relevant jobs</h3>
          <p>Search opportunities by title, category, location, and skills.</p>
          <button type="button" onClick={() => goTo("jobs")}>Explore Jobs</button>
        </article>
 
        <article>
          <span className="feature-icon">02</span>
          <h3>Build your network</h3>
          <p>Discover career events and connect with recruiting companies.</p>
          <button type="button" onClick={() => goTo("events")}>View Events</button>
        </article>
 
        <article>
          <span className="feature-icon">03</span>
          <h3>Manage your career</h3>
          <p>Keep your profile and applications organized in one place.</p>
          <button type="button" onClick={() => goTo("signup")}>Get Started</button>
        </article>
      </section>
    );
  }
 
  function renderContent() {
    if (activeView === "home") return renderHome();
    if (activeView === "login") return renderLogin();
    if (activeView === "jobs") return renderJobs();
    if (activeView === "events") return renderEvents();
    if (activeView === "applications") return renderApplications();
 
    if (activeView === "profile") {
      return <StudentProfile onUnauthorized={handleUnauthorized} />;
    }
 
    if (activeView === "assistant") {
      return <AssistantChat onUnauthorized={handleUnauthorized} />;
    }
 
    if (
      [
        "company",
        "company-jobs",
        "company-events",
        "company-applications",
        "company-students",
        "company-profile",
      ].includes(activeView)
    ) {
      return (
        <CompanyDashboard
          activeSection={activeView}
          onLogin={() => setCompanyLoggedIn(true)}
          onLogout={() => {
            setCompanyLoggedIn(false);
            goTo("home");
          }}
        />
      );
    }
 
    if (activeView === "signup") return <SignupForms />;
 
    return renderHome();
  }
 
  /* ---------- Page frame ---------- */
 
  const brand = (
    <button type="button" className="brand-button" onClick={() => goTo("home")}>
      Handshake <span>Pair 11</span>
    </button>
  );
 
  return (
    <div className="app-shell">
      {isAuthenticated ? (
        <>
          <header className="top-bar">
            {brand}
 
            <div className="top-bar-right">
              <span className="top-bar-name">
                {companyLoggedIn ? "Employer" : studentName}
              </span>
              <button type="button" className="signout-button" onClick={handleLogout}>
                Sign out
              </button>
            </div>
          </header>
 
          <div className="student-app-layout">
            {renderSidebar()}
            <main className="student-main-content">{renderContent()}</main>
          </div>
        </>
      ) : (
        <>
          <header className={activeView === "home" ? "top-nav over-hero" : "top-nav"}>
            {brand}
 
            <nav className="top-nav-center">
              <button
                type="button"
                className={activeView === "jobs" ? "active-nav" : ""}
                onClick={() => goTo("jobs")}
              >
                Students
              </button>
              <button
                type="button"
                className={activeView === "events" ? "active-nav" : ""}
                onClick={() => goTo("events")}
              >
                Events
              </button>
              <button
                type="button"
                onClick={() => {
                  setLoginType("company");
                  goTo("login");
                }}
              >
                Employers
              </button>
            </nav>
 
            <div className="top-nav-links">
              <button
                type="button"
                className="nav-login-button"
                onClick={() => {
                  setLoginType("student");
                  goTo("login");
                }}
              >
                Log in
              </button>
              <button type="button" className="nav-signup-button" onClick={() => goTo("signup")}>
                Sign up
              </button>
            </div>
          </header>
 
          {activeView === "home" && (
            <section className="hero">
              <div className="hero-content">
                <p className="hero-kicker">Pair 11 · San José · Santa Clara · Mountain View</p>
                <h1>
                  Land your next
                  <br />
                  opportunity
                </h1>
                <p>Find jobs, connect with employers, and register for events.</p>
 
                <form
                  className="hero-search"
                  onSubmit={(event) => {
                    event.preventDefault();
                    loadJobs(search);
                    goTo("jobs");
                  }}
                >
                  <input
                    placeholder="Search jobs by title or skill"
                    value={search}
                    onChange={(event) => setSearch(event.target.value)}
                  />
                  <button type="submit">Go</button>
                </form>
              </div>
            </section>
          )}
 
          <main className={activeView === "login" ? "page-content auth-page" : "page-content"}>
            {renderContent()}
          </main>
        </>
      )}
    </div>
  );
}
 
export default App;
 
