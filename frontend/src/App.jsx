import { useEffect, useState } from "react";
import "./App.css";
import StudentProfile from "./StudentProfile";
import AssistantChat from "./AssistantChat";
import CompanyDashboard from "./CompanyDashboard";
import SignupForms from "./SignupForms";

const API = "http://127.0.0.1:9110";

function App() {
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
  const [selectedJob, setSelectedJob] = useState(null);
  const [resumeFile, setResumeFile] = useState(null);

  function handleUnauthorized() {
    localStorage.removeItem("access_token");
    setLoggedIn(false);
    setApplications([]);
    setSelectedJob(null);
    setMessage("Your session expired. Please log in again.");
  }

  function handleLogout() {
    localStorage.removeItem("access_token");
    setLoggedIn(false);
    setApplications([]);
    setSelectedJob(null);
    setMessage("You have been logged out.");
  }

  async function loadJobs(query = "") {
    const response = await fetch(
      `${API}/jobs?page_size=20&q=${encodeURIComponent(query)}`
    );

    const data = await response.json();
    setJobs(data);
  }

  async function loadEvents() {
    const response = await fetch(`${API}/events?page_size=20`);
    const data = await response.json();
    setEvents(data);
  }

  async function loadApplications(
    token = localStorage.getItem("access_token")
  ) {
    if (!token) {
      return;
    }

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
      const data = await response.json();
      setApplications(data);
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
      setMessage(`Welcome, ${data.student.name}!`);

      await loadApplications(data.access_token);
    } catch {
      setMessage("Unable to connect to the backend.");
    }
  }

  async function viewDetails(jobId) {
    const response = await fetch(`${API}/jobs/${jobId}`);
    const data = await response.json();

    setSelectedJob(data);
    setResumeFile(null);
    setApplicationMessage("");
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

    if (!token) {
      return;
    }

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

      setLoggedIn(true);
      await loadApplications(token);
    }

    verifySession();
  }, []);

  return (
    <main className="app-shell">
      <nav className="top-nav">
        <h1>Handshake</h1>
        <span>Student Recruiting Platform</span>
      </nav>

      <section className="hero">
        <h2>Find your next opportunity</h2>
        <p>Discover jobs, events, and career opportunities.</p>
      </section>

      <section className="login-card">
        <h2>{loggedIn ? "You are logged in" : "Student Login"}</h2>

        {loggedIn && (
          <button className="logout-button" onClick={handleLogout}>
            Logout
          </button>
        )}

        {!loggedIn && (
          <form className="login-form" onSubmit={login}>
            <label>
              Student Email
              <input
                type="email"
                placeholder="student22@test.com"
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
              Login
            </button>
          </form>
        )}

        {message && <p className="message">{message}</p>}
      </section>

      {loggedIn && (
        <StudentProfile onUnauthorized={handleUnauthorized} />
      )}

      {loggedIn && (
        <AssistantChat onUnauthorized={handleUnauthorized} />
      )}

      <CompanyDashboard />

      <SignupForms />

      <section className="jobs-section">
        <div className="jobs-header">
          <h2>Available Jobs</h2>

          <div className="search-form">
            <input
              placeholder="Search jobs"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />

            <button
              className="search-button"
              onClick={() => loadJobs(search)}
            >
              Search
            </button>
          </div>
        </div>

        <div className="job-grid">
          {jobs.map((job) => (
            <article className="job-card" key={job.id}>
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

      <section className="applications-section">
        <h2>My Applications</h2>

        {!loggedIn && (
          <p>Log in to view your applications.</p>
        )}

        {loggedIn && applications.length === 0 && (
          <p>You have not submitted any applications yet.</p>
        )}

        <div className="application-grid">
          {applications.map((application) => (
            <article
              className="application-card"
              key={application.id}
            >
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

      <section className="events-section">
        <div className="events-header">
          <h2>Upcoming Events</h2>
          <p>Connect with companies and grow your career network.</p>
        </div>

        {eventMessage && (
          <p className="event-message">{eventMessage}</p>
        )}

        <div className="event-grid">
          {events.map((event) => (
            <article className="event-card" key={event.id}>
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
    </main>
  );
}

export default App;