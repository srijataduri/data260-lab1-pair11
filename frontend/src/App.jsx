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

  function renderLogin() {
  return (
    <section className="login-card">
      <div className="login-tabs">
        <button
          type="button"
          className={loginType === "student" ? "active-tab" : ""}
          onClick={() => {
            setLoginType("student");
            setMessage("");
          }}
        >
          Student Login
        </button>

        <button
          type="button"
          className={loginType === "company" ? "active-tab" : ""}
          onClick={() => {
            setLoginType("company");
            setMessage("");
          }}
        >
          Company Login
        </button>
      </div>

      {loginType === "student" && (
        <>
          <p className="eyebrow">For students</p>

          <h2>Student Login</h2>

          <p className="muted-text">
            Log in to apply for jobs, manage your profile, and register for
            events.
          </p>

          <form className="login-form" onSubmit={login}>
            <label>
              Student Email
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
                placeholder="StudentPass123"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                required
              />
            </label>

            <button className="login-button" type="submit">
              Student Login
            </button>
          </form>

          {message && <p className="message">{message}</p>}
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
    </section>
  );
}

  function renderSidebar() {
    if (companyLoggedIn) {
      return (
        <aside className="student-sidebar company-sidebar">
          <div className="sidebar-logo">H</div>

          <button
            className={
              activeView === "company" || activeView === "home"
                ? "sidebar-link active"
                : "sidebar-link"
            }
            onClick={() => goTo("company")}
          >
            ◉ Home
          </button>

          <button
            className={activeView === "company-jobs" ? "sidebar-link active" : "sidebar-link"}
            onClick={() => goTo("company-jobs")}
          >
            ▣ Manage Jobs
          </button>

          <button
            className={activeView === "company-events" ? "sidebar-link active" : "sidebar-link"}
            onClick={() => goTo("company-events")}
          >
            □ Manage Events
          </button>

          <hr />

          <button
            className={activeView === "company-applications" ? "sidebar-link active" : "sidebar-link"}
            onClick={() => goTo("company-applications")}
          >
            ✉ Applications
          </button>

          <button
            className={activeView === "company-students" ? "sidebar-link active" : "sidebar-link"}
            onClick={() => goTo("company-students")}
          >
            ◯ Search Students
          </button>

          <button
            className={activeView === "company-profile" ? "sidebar-link active" : "sidebar-link"}
            onClick={() => goTo("company-profile")}
          >
            ◇ Company Profile
          </button>

          <button className="sidebar-link logout-sidebar" onClick={handleLogout}>
            Logout
          </button>
        </aside>
      );
    }

    return (
      <aside className="student-sidebar">
        <div className="sidebar-logo">H</div>

        <button
          className={
            activeView === "home"
              ? "sidebar-link active"
              : "sidebar-link"
          }
          onClick={() => goTo("home")}
        >
          ◉ Home
        </button>

        <button
          className={
            activeView === "jobs"
              ? "sidebar-link active"
              : "sidebar-link"
          }
          onClick={() => goTo("jobs")}
        >
          ▣ Jobs
        </button>

        <button
          className="sidebar-link"
          onClick={() => goTo("profile")}
        >
          ◇ Career Center
        </button>

        <hr />

        <button
          className={
            activeView === "applications"
              ? "sidebar-link active"
              : "sidebar-link"
          }
          onClick={() => goTo("applications")}
        >
          ✉ Applications
        </button>

        <button
          className={
            activeView === "events"
              ? "sidebar-link active"
              : "sidebar-link"
          }
          onClick={() => goTo("events")}
        >
          □ Events
        </button>

        <button
          className={
            activeView === "profile"
              ? "sidebar-link active"
              : "sidebar-link"
          }
          onClick={() => goTo("profile")}
        >
          ◯ Profile
        </button>

        <button
          className={
            activeView === "assistant"
              ? "sidebar-link active"
              : "sidebar-link"
          }
          onClick={() => goTo("assistant")}
        >
          ✦ Assistant
        </button>

        <button
          className="sidebar-link logout-sidebar"
          onClick={handleLogout}
        >
          Logout
        </button>
      </aside>
    );
  }

  function renderJobs() {
    return (
      <section className="page-section jobs-section">
        <p className="eyebrow">Explore opportunities</p>

        <h2>Available Jobs</h2>

        <p className="muted-text">
          Search internships, full-time positions, and on-campus roles.
        </p>

        <div className="search-form large-search-form">
          <input
            placeholder="Search jobs by title, skill, or category"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />

          <button
            className="search-button"
            onClick={() => loadJobs(search)}
          >
            Search Jobs
          </button>
        </div>

        <div className="job-grid">
          {jobs.map((job) => (
            <article className="job-card" key={job.id}>
              <div className="card-label">Job opportunity</div>

              <h3>{job.title}</h3>

              <p>{job.description}</p>

              <p>
                <strong>Location:</strong> {job.location}
              </p>

              <p>
                <strong>Category:</strong> {job.category}
              </p>

              <p>
                <strong>Salary:</strong> ${job.salary}
              </p>

              <button
                className="details-button"
                onClick={() => viewDetails(job.id)}
              >
                View Details
              </button>
            </article>
          ))}
        </div>

        {selectedJob && (
          <div
            className="modal-overlay"
            onClick={() => setSelectedJob(null)}
          >
            <div
              className="job-modal"
              onClick={(event) => event.stopPropagation()}
            >
              <button
                className="close-button"
                onClick={() => setSelectedJob(null)}
              >
                X
              </button>

              <p className="eyebrow">Job details</p>

              <h2>{selectedJob.title}</h2>

              <p>{selectedJob.description}</p>

              <p>
                <strong>Location:</strong> {selectedJob.location}
              </p>

              <p>
                <strong>Category:</strong> {selectedJob.category}
              </p>

              <p>
                <strong>Salary:</strong> ${selectedJob.salary}
              </p>

              <p>
                <strong>Skills:</strong>{" "}
                {selectedJob.skills || "Not provided"}
              </p>

              <p>
                <strong>Deadline:</strong> {selectedJob.deadline}
              </p>

              <p>
                <strong>Remote:</strong>{" "}
                {selectedJob.is_remote ? "Yes" : "No"}
              </p>

              <hr />

              <h3>Apply for this job</h3>

              <input
                type="file"
                accept=".pdf,.doc,.docx"
                onChange={(event) =>
                  setResumeFile(event.target.files[0])
                }
              />

              <button
                className="apply-button"
                onClick={() => applyToJob(selectedJob.id)}
              >
                Submit Application
              </button>

              {applicationMessage && (
                <p className="application-message">
                  {applicationMessage}
                </p>
              )}
            </div>
          </div>
        )}
      </section>
    );
  }

  function renderApplications() {
    return (
      <section className="page-section applications-section">
        <p className="eyebrow">Your activity</p>

        <h2>My Applications</h2>

        {!isAuthenticated && (
          <p className="muted-text">
            Please log in to view your applications.
          </p>
        )}

        {isAuthenticated && applications.length === 0 && (
          <p className="muted-text">
            You have not submitted any applications yet.
          </p>
        )}

        <div className="application-grid">
          {applications.map((application) => (
            <article className="application-card" key={application.id}>
              <h3>Application #{application.id}</h3>

              <p>
                <strong>Job ID:</strong> {application.job_id}
              </p>

              <p>
                <strong>Status:</strong> {application.status}
              </p>

              <p>
                <strong>Applied:</strong> {application.applied_at}
              </p>
            </article>
          ))}
        </div>
      </section>
    );
  }

  function renderEvents() {
    return (
      <section className="page-section events-section">
        <p className="eyebrow">Connect with employers</p>

        <h2>Upcoming Events</h2>

        <p className="muted-text">
          Grow your career network through events and workshops.
        </p>

        {eventMessage && <p className="event-message">{eventMessage}</p>}

        <div className="event-grid">
          {events.map((event) => (
            <article className="event-card" key={event.id}>
              <div className="card-label">Career event</div>

              <h3>{event.name}</h3>

              <p>{event.description}</p>

              <p>
                <strong>Date:</strong> {event.event_date}
              </p>

              <p>
                <strong>Time:</strong> {event.event_time}
              </p>

              <p>
                <strong>Location:</strong> {event.location}
              </p>

              <p>
                <strong>Eligibility:</strong>{" "}
                {event.eligibility || "All students"}
              </p>

              <button
                className="register-button"
                onClick={() => registerForEvent(event.id)}
              >
                Register
              </button>
            </article>
          ))}
        </div>
      </section>
    );
  }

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
        <h1>Welcome back, {studentName}</h1>

        <section className="search-ready-card">
          <div>
            <h2>Get search-ready</h2>
            <p>
              Set up your profile to find the right opportunities.
            </p>
          </div>

          <div className="setup-checklist">
            <p>✓ Upload a resume</p>
            <p>○ Complete your profile</p>
            <p>○ Review your job search preferences</p>
          </div>
        </section>

        <section className="career-center-card">
          <div>
            <h2>San Jose State University Career Center</h2>
            <p>Get help from your career center</p>
          </div>

          <div className="career-actions">
            <button onClick={() => goTo("jobs")}>
              Browse Collections
            </button>

            <button onClick={() => goTo("events")}>
              Browse Events
            </button>

            <button onClick={() => goTo("profile")}>
              Browse Resources
            </button>
          </div>
        </section>

        <h2 className="dashboard-heading">Level up your skills</h2>

        <section className="skills-card">
          <div>
            <h2>Introducing AI Skills Studio</h2>
            <p>
              Build projects with AI to gain relevant experience for your
              career path.
            </p>
          </div>

          <button onClick={() => goTo("assistant")}>
            Start building
          </button>
        </section>
      </section>
    );
  }

  return (
    <section className="feature-strip">
      <article>
        <span className="feature-icon">01</span>
        <h3>Find relevant jobs</h3>
        <p>
          Search opportunities by title, category, location, and skills.
        </p>
        <button onClick={() => goTo("jobs")}>Explore Jobs</button>
      </article>

      <article>
        <span className="feature-icon">02</span>
        <h3>Build your network</h3>
        <p>
          Discover career events and connect with recruiting companies.
        </p>
        <button onClick={() => goTo("events")}>View Events</button>
      </article>

      <article>
        <span className="feature-icon">03</span>
        <h3>Manage your career</h3>
        <p>
          Keep your profile and applications organized in one place.
        </p>
        <button onClick={() => goTo("signup")}>Get Started</button>
      </article>
    </section>
  );
}

  function renderContent() {
    if (activeView === "home") return renderHome();

    if (activeView === "login") {
      return renderLogin();
    }

    if (activeView === "jobs") {
      return renderJobs();
    }

    if (activeView === "events") {
      return renderEvents();
    }

    if (activeView === "applications") {
      return renderApplications();
    }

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

    if (activeView === "signup") {
      return <SignupForms />;
    }

    return renderHome();
  }

  return (
    <main className="app-shell">
      {!isAuthenticated && (
        <nav className="top-nav">
          <button
            type="button"
            className="brand-button"
            onClick={() => goTo("home")}
          >
            Handshake
          </button>

          <div className="top-nav-links">
            <button
              type="button"
              className={activeView === "home" ? "active-nav" : ""}
              onClick={() => goTo("home")}
            >
              Home
            </button>

            <button
              type="button"
              onClick={() => goTo("jobs")}
            >
              Jobs
            </button>

            <button
              type="button"
              onClick={() => goTo("events")}
            >
              Events
            </button>

            <button
              type="button"
              className="nav-login-button"
              onClick={() => goTo("login")}
            >
              Login
            </button>

            <button
              type="button"
              className="nav-signup-button"
              onClick={() => goTo("signup")}
            >
              Sign up
            </button>
          </div>
        </nav>
      )}

      {!isAuthenticated && activeView === "home" && (
        <section className="hero redesigned-hero">
          <div className="hero-content">
            <p className="hero-kicker">DATA 260 · Pair 11</p>

            <h1>Find your next opportunity</h1>

            <p>
              Discover jobs, events, and career opportunities built for
              students and employers.
            </p>

            <div className="hero-actions">
              <button type="button" onClick={() => goTo("jobs")}>
                Explore Jobs
              </button>

              <button
                type="button"
                className="hero-light-button"
                onClick={() => goTo("company")}
              >
                For Companies
              </button>
            </div>
          </div>
        </section>
      )}

      {!isAuthenticated && activeView !== "home" && (
        <header className="page-banner">
          <p className="hero-kicker">Handshake career network</p>

          <h1>
            {activeView === "company"
              ? "Company Login"
              : activeView === "login"
              ? "Login"
              : activeView[0].toUpperCase() + activeView.slice(1)}
          </h1>
        </header>
      )}

      {isAuthenticated ? (
        <div className="student-app-layout">
          {renderSidebar()}

          <main className="student-main-content">
            <header className="student-page-header">
              <h2>
                {companyLoggedIn
                  ? {
                      company: "Home",
                      "company-jobs": "Manage Jobs",
                      "company-events": "Manage Events",
                      "company-applications": "Applications",
                      "company-students": "Search Students",
                      "company-profile": "Company Profile",
                    }[activeView] || "Home"
                  : activeView === "home"
                  ? "Home"
                  : activeView[0].toUpperCase() + activeView.slice(1)}
              </h2>

              <div className="student-avatar">
                {studentName.slice(0, 2).toUpperCase()}
              </div>
            </header>

            {renderContent()}
          </main>
        </div>
      ) : (
        <div className="page-content">{renderContent()}</div>
      )}
    </main>
  );
}

export default App;
