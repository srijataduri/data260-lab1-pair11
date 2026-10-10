import { useEffect, useState } from "react";

const API = "http://127.0.0.1:9110";

function CompanyDashboard() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loggedIn, setLoggedIn] = useState(false);

  const [profile, setProfile] = useState(null);
  const [applications, setApplications] = useState([]);
  const [message, setMessage] = useState("");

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

    const profileData = await profileResponse.json();
    const applicationsData = await applicationsResponse.json();

    setProfile(profileData);
    setApplications(applicationsData);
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
    } catch (error) {
      setMessage(error.message || "Unable to connect to the backend.");
    }
  }

  function handleLogout() {
    localStorage.removeItem("company_access_token");
    setLoggedIn(false);
    setProfile(null);
    setApplications([]);
    setMessage("Company logged out.");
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
            Manage your company profile and review student applications.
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
          <div className="applications-heading">
            <div>
              <h3>Applicants</h3>
              <p className="section-subtitle">
                {applications.length} application
                {applications.length === 1 ? "" : "s"} received
              </p>
            </div>
          </div>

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
    </section>
  );
}

export default CompanyDashboard;