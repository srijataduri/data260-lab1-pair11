import { useEffect, useState } from "react";
import "./App.css";

const API = "http://127.0.0.1:9110";

function App() {
  const [jobs, setJobs] = useState([]);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [search, setSearch] = useState("");
  const [message, setMessage] = useState("");
  const [loggedIn, setLoggedIn] = useState(false);

  async function loadJobs(query = "") {
    const response = await fetch(
      `${API}/jobs?page_size=20&q=${encodeURIComponent(query)}`
    );
    const data = await response.json();
    setJobs(data);
  }

  async function login(event) {
    event.preventDefault();
    setMessage("");

    const response = await fetch(`${API}/auth/student/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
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

  useEffect(() => {
    loadJobs();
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
              <p><strong>Location:</strong> {job.location}</p>
              <p><strong>Category:</strong> {job.category}</p>
              <p><strong>Salary:</strong> ${job.salary}</p>
              <button>View Details</button>
            </article>
          ))}
        </div>
      </section>
    </main>
  );
}

export default App;