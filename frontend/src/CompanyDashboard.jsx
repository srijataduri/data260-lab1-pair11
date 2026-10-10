import { useState } from "react";

const API = "http://127.0.0.1:9110";

function CompanyDashboard() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loggedIn, setLoggedIn] = useState(false);

  const [profile, setProfile] = useState(null);
  const [applications, setApplications] = useState([]);
  const [message, setMessage] = useState("");

  async function companyLogin(event) {
    event.preventDefault();
    setMessage("");

    const response = await fetch(`${API}/auth/company/login`, {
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
      setMessage(data.detail || "Company login failed.");
      return;
    }

    localStorage.setItem("company_access_token", data.access_token);
    setLoggedIn(true);
    setMessage(`Welcome, ${data.company.name}!`);

    await loadCompanyData(data.access_token);
  }

  async function loadCompanyData(token) {
    const profileResponse = await fetch(
      `${API}/students/company/me/profile`,
      {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      }
    );

    if (profileResponse.status === 401) {
      logout();
      return;
    }

    if (profileResponse.ok) {
      const profileData = await profileResponse.json();
      setProfile(profileData);
    }

    const applicationsResponse = await fetch(
      `${API}/applications/company`,
      {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      }
    );

    if (applicationsResponse.status === 401) {
      logout();
      return;
    }

    if (applicationsResponse.ok) {
      const applicationsData = await applicationsResponse.json();
      setApplications(applicationsData);
    }
  }

  async function updateStatus(applicationId, status) {
    const token = localStorage.getItem("company_access_token");

    const response = await fetch(
      `${API}/applications/${applicationId}/status`,
      {
        method: "PATCH",
        headers: {
          Authorization: `Bearer ${token}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ status }),
      }
    );

    const data = await response.json();

    if (response.status === 401) {
      logout();
      return;
    }

    if (!response.ok) {
      setMessage(data.detail || "Status update failed.");
      return;
    }

    setApplications((currentApplications) =>
      currentApplications.map((application) =>
        application.id === applicationId
          ? { ...application, status: data.status }
          : application
      )
    );

    setMessage(`Application ${applicationId} updated.`);
  }

  function logout() {
    localStorage.removeItem("company_access_token");
    setLoggedIn(false);
    setProfile(null);
    setApplications([]);
    setMessage("Company logged out.");
  }

  return (
    <section className="company-section">
      <h2>Company Dashboard</h2>

      {!loggedIn && (
        <form className="company-login-form" onSubmit={companyLogin}>
          <input
            type="email"
            placeholder="Company email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            required
          />

          <input
            type="password"
            placeholder="Company password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            required
          />

          <button type="submit">Company Login</button>
        </form>
      )}

      {message && <p className="company-message">{message}</p>}

      {loggedIn && (
        <>
          <button onClick={logout}>Company Logout</button>

          {profile && (
            <div className="company-profile-card">
              <h3>{profile.name}</h3>
              <p>
                <strong>Email:</strong> {profile.email}
              </p>
              <p>
                <strong>Location:</strong> {profile.location}
              </p>
              <p>
                <strong>Description:</strong> {profile.description}
              </p>
              <p>
                <strong>Contact:</strong> {profile.contact_information}
              </p>
            </div>
          )}

          <h3>Job Applicants</h3>

          {applications.length === 0 && (
            <p>No applications found for your jobs.</p>
          )}

          <div className="company-application-grid">
            {applications.map((application) => (
              <article
                className="company-application-card"
                key={application.id}
              >
                <h4>Application #{application.id}</h4>

                <p>
                  <strong>Student ID:</strong>{" "}
                  {application.student_id}
                </p>

                <p>
                  <strong>Job ID:</strong> {application.job_id}
                </p>

                <p>
                  <strong>Current status:</strong>{" "}
                  {application.status}
                </p>

                <select
                  value={application.status}
                  onChange={(event) =>
                    updateStatus(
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
              </article>
            ))}
          </div>
        </>
      )}
    </section>
  );
}

export default CompanyDashboard;