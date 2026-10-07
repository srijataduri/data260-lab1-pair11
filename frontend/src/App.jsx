import { useEffect, useState } from "react";
import "./App.css";

const API = "http://127.0.0.1:9110";

function App() {
  const [jobs, setJobs] = useState([]);
  const [events, setEvents] = useState([]);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [search, setSearch] = useState("");
  const [message, setMessage] = useState("");
  const [eventMessage, setEventMessage] = useState("");
  const [loggedIn, setLoggedIn] = useState(false);
  const [selectedJob, setSelectedJob] = useState(null);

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

  async function login(event) {
    event.preventDefault();
    setMessage("");

    const response = await fetch(`${API}/auth/student/login`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        email,
        password,
      }),
    });

    const data = await response.json();

    if (!response.ok) {
      setMessage(data.detail || "Login failed");
      return;
    }

    localStorage.setItem("access_token", data.access_token);
    setLoggedIn(true);
    setMessage(`Welcome, ${data.student.name}!`);
  }

  async function viewDetails(jobId) {
    const response = await fetch(`${API}/jobs/${jobId}`);
    const data = await response.json();
    setSelectedJob(data);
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

    const data = await response.json();

    if (!response.ok) {
      setEventMessage(data.detail || "Registration failed");
      return;
    }

    setEventMessage(
      `Successfully registered for event ${data.event_id}!`
    );
  }

  useEffect(() => {
    loadJobs();
    loadEvents();
  }, []);

  return (
    <main>
      <nav>
        <h1>Handshake</h1>
        <span>Student Recruiting Platform</span>
      </nav>

      <section className="hero">
        <h2>Find your next opportunity</h2>
        <p>Discover jobs, events, and career opportunities.</p>
      </section>

      <section className="login-card">
        <h2>{loggedIn ? "You are logged in" : "Student Login"}</h2>

        {!loggedIn && (
          <form onSubmit={login}>
            <input
              type="email"
              placeholder="Email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              required
            />

            <input
              type="password"
              placeholder="Password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
            />

            <button type="submit">Login</button>
          </form>
        )}

        {message && <p className="message">{message}</p>}
      </section>

      <section className="jobs-section">
        <div className="jobs-header">
          <h2>Available Jobs</h2>

          <div>
            <input
              placeholder="Search jobs"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />

            <button onClick={() => loadJobs(search)}>Search</button>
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

              <button onClick={() => viewDetails(job.id)}>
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
            </div>
          </div>
        )}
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

              <button onClick={() => registerForEvent(event.id)}>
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