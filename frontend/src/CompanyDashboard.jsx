import { useEffect, useState } from "react";

const API = "http://127.0.0.1:9110";

function CompanyDashboard() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loggedIn, setLoggedIn] = useState(false);

  const [profile, setProfile] = useState(null);
  const [applications, setApplications] = useState([]);
  const [students, setStudents] = useState([]);

  const [message, setMessage] = useState("");
  const [studentMessage, setStudentMessage] = useState("");

  const [studentQuery, setStudentQuery] = useState("");
  const [studentCity, setStudentCity] = useState("");
  const [studentMajor, setStudentMajor] = useState("");
  const [studentSkill, setStudentSkill] = useState("");

  async function loadCompanyData(token) {
    const headers = {
      Authorization: `Bearer ${token}`,
    };

    const [profileResponse, applicationsResponse] = await Promise.all([
      fetch(`${API}/students/company/me/profile`, { headers }),
      fetch(`${API}/applications/company`, { headers }),
    ]);

    if (!profileResponse.ok || !applicationsResponse.ok) {
      throw new Error("Unable to load company data.");
    }

    setProfile(await profileResponse.json());
    setApplications(await applicationsResponse.json());
  }

  useEffect(() => {
    const token = localStorage.getItem("company_access_token");

    if (!token) {
      return;
    }

    loadCompanyData(token)
      .then(() => setLoggedIn(true))
      .catch(() => {
        localStorage.removeItem("company_access_token");
        setLoggedIn(false);
      });
  }, []);

  async function handleLogin(event) {
    event.preventDefault();
    setMessage("");

    try {
      const response = await fetch(`${API}/auth/company/login`, {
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

      localStorage.setItem("company_access_token", data.access_token);
      await loadCompanyData(data.access_token);

      setLoggedIn(true);
      setMessage("Company login successful.");
      setPassword("");
    } catch {
      setMessage("Unable to connect to the backend.");
    }
  }

  function handleLogout() {
    localStorage.removeItem("company_access_token");
    setLoggedIn(false);
    setProfile(null);
    setApplications([]);
    setStudents([]);
    setMessage("Company logged out.");
  }

  async function searchStudents(event) {
    event.preventDefault();
    setStudentMessage("");

    const token = localStorage.getItem("company_access_token");

    if (!token) {
      setStudentMessage("Please log in as a company first.");
      return;
    }

    const params = new URLSearchParams({
      page: "1",
      page_size: "20",
    });

    if (studentQuery.trim()) {
      params.set("q", studentQuery.trim());
    }

    if (studentCity.trim()) {
      params.set("city", studentCity.trim());
    }

    if (studentMajor.trim()) {
      params.set("major", studentMajor.trim());
    }

    if (studentSkill.trim()) {
      params.set("skill", studentSkill.trim());
    }

    try {
      const response = await fetch(`${API}/students?${params.toString()}`, {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });

      const data = await response.json();

      if (!response.ok) {
        setStudentMessage(data.detail || "Unable to search students.");
        return;
      }

      setStudents(data);

      if (data.length === 0) {
        setStudentMessage("No matching students found.");
      }
    } catch {
      setStudentMessage("Unable to connect to the backend.");
    }
  }

  function clearStudentSearch() {
    setStudentQuery("");
    setStudentCity("");
    setStudentMajor("");
    setStudentSkill("");
    setStudents([]);
    setStudentMessage("");
  }

  async function updateApplicationStatus(applicationId, status) {
    const token = localStorage.getItem("company_access_token");

    try {
      const response = await fetch(
        `${API}/applications/${applicationId}/status`,
        {
          method: "PATCH",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${token}`,
          },
          body: JSON.stringify({ status }),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        setMessage(data.detail || "Unable to update application status.");
        return;
      }

      setApplications((currentApplications) =>
        currentApplications.map((application) =>
          application.id === applicationId
            ? { ...application, status }
            : application
        )
      );

      setMessage(`Application ${applicationId} status updated.`);
    } catch {
      setMessage("Unable to connect to the backend.");
    }
  }

  function getStudentName(application) {
    return (
      application.student?.name ||
      application.student_name ||
      `Student ${application.student_id}`
    );
  }

  function getJobTitle(application) {
    return (
      application.job?.title ||
      application.job_title ||
      `Job ${application.job_id}`
    );
  }

  if (!loggedIn) {
    return (
      <section className="company-section">
        <div className="company-card">
          <h2>Company Login</h2>

          <p className="section-subtitle">
            Sign in to manage applicants and company information.
          </p>

          <form className="company-login-form" onSubmit={handleLogin}>
            <label>
              Company Email
              <input
                type="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                placeholder="company11@test.com"
                required
              />
            </label>

            <label>
              Password
              <input
                type="password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                placeholder="CompanyPass123"
                required
              />
            </label>

            <button type="submit" className="primary-button">
              Company Login
            </button>
          </form>

          {message && <p className="company-message">{message}</p>}
        </div>
      </section>
    );
  }

  return (
    <section className="company-section">
      <div className="company-header">
        <div>
          <p className="eyebrow">Company Portal</p>
          <h2>{profile?.name || "Company Dashboard"}</h2>
          <p className="section-subtitle">
            Manage applicants, company information, and student searches.
          </p>
        </div>

        <button className="logout-button" onClick={handleLogout}>
          Company Logout
        </button>
      </div>

      {message && <p className="company-message">{message}</p>}

      <div className="company-dashboard-grid">
        <div className="company-profile-card">
          <h3>Company Profile</h3>

          {profile ? (
            <div className="profile-details">
              <p>
                <strong>Name:</strong> {profile.name}
              </p>
              <p>
                <strong>Email:</strong> {profile.email}
              </p>
              <p>
                <strong>Location:</strong> {profile.location}
              </p>
              <p>
                <strong>Description:</strong>{" "}
                {profile.description || "Not provided"}
              </p>
              <p>
                <strong>Contact:</strong>{" "}
                {profile.contact_information || "Not provided"}
              </p>
            </div>
          ) : (
            <p>Loading company profile...</p>
          )}
        </div>

        <div className="company-applications-card">
          <h3>Applicants</h3>

          <p className="section-subtitle">
            {applications.length} application
            {applications.length === 1 ? "" : "s"} received
          </p>

          {applications.length === 0 ? (
            <p>No applications found.</p>
          ) : (
            <div className="company-application-list">
              {applications.map((application) => (
                <article
                  className="company-application-card"
                  key={application.id}
                >
                  <div>
                    <h4>{getStudentName(application)}</h4>

                    <p>
                      <strong>Job:</strong> {getJobTitle(application)}
                    </p>

                    <p>
                      <strong>Application ID:</strong> {application.id}
                    </p>

                    <p>
                      <strong>Current status:</strong>{" "}
                      {application.status}
                    </p>
                  </div>

                  <label className="status-control">
                    Update status
                    <select
                      value={application.status}
                      onChange={(event) =>
                        updateApplicationStatus(
                          application.id,
                          event.target.value
                        )
                      }
                    >
                      <option value="Pending">Pending</option>
                      <option value="Reviewed">Reviewed</option>
                      <option value="Accepted">Accepted</option>
                      <option value="Rejected">Rejected</option>
                    </select>
                  </label>
                </article>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="student-search-card">
        <h3>Search Students</h3>

        <form className="student-search-form" onSubmit={searchStudents}>
          <input
            placeholder="Name, major, skill, or keyword"
            value={studentQuery}
            onChange={(event) => setStudentQuery(event.target.value)}
          />

          <input
            placeholder="City"
            value={studentCity}
            onChange={(event) => setStudentCity(event.target.value)}
          />

          <input
            placeholder="Major"
            value={studentMajor}
            onChange={(event) => setStudentMajor(event.target.value)}
          />

          <input
            placeholder="Skill"
            value={studentSkill}
            onChange={(event) => setStudentSkill(event.target.value)}
          />

          <div className="student-search-actions">
            <button className="primary-button" type="submit">
              Search Students
            </button>

            <button
              className="secondary-button"
              type="button"
              onClick={clearStudentSearch}
            >
              Clear
            </button>
          </div>
        </form>

        {studentMessage && (
          <p className="company-message">{studentMessage}</p>
        )}

        <div className="student-result-grid">
          {students.map((student) => (
            <article className="student-result-card" key={student.id}>
              <h4>{student.name}</h4>

              <p>
                <strong>Email:</strong> {student.email}
              </p>

              <p>
                <strong>College:</strong> {student.college_name}
              </p>

              <p>
                <strong>Location:</strong>{" "}
                {student.city || "Not provided"}
              </p>

              <p>
                <strong>Major:</strong>{" "}
                {student.major || "Not provided"}
              </p>

              <p>
                <strong>Skills:</strong>{" "}
                {student.skillset || "Not provided"}
              </p>

              <p>
                <strong>Graduation year:</strong>{" "}
                {student.graduation_year || "Not provided"}
              </p>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}

export default CompanyDashboard;