import { useEffect, useState } from "react";

const API = "http://127.0.0.1:9110";

const emptyJob = {
  title: "",
  posting_date: "",
  deadline: "",
  location: "",
  salary: "",
  description: "",
  category: "Internship",
  skills: "",
  is_remote: false,
};

function CompanyDashboard() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loggedIn, setLoggedIn] = useState(false);

  const [profile, setProfile] = useState(null);
  const [applications, setApplications] = useState([]);
  const [students, setStudents] = useState([]);
  const [jobs, setJobs] = useState([]);

  const [message, setMessage] = useState("");
  const [studentMessage, setStudentMessage] = useState("");
  const [jobMessage, setJobMessage] = useState("");

  const [studentQuery, setStudentQuery] = useState("");
  const [studentCity, setStudentCity] = useState("");
  const [studentMajor, setStudentMajor] = useState("");
  const [studentSkill, setStudentSkill] = useState("");

  const [jobForm, setJobForm] = useState(emptyJob);
  const [editingJobId, setEditingJobId] = useState(null);

  async function loadCompanyData(token) {
    const headers = {
      Authorization: `Bearer ${token}`,
    };

    const [
      profileResponse,
      applicationsResponse,
      jobsResponse,
    ] = await Promise.all([
      fetch(`${API}/students/company/me/profile`, { headers }),
      fetch(`${API}/applications/company`, { headers }),
      fetch(`${API}/jobs/company`, { headers }),
    ]);

    if (
      !profileResponse.ok ||
      !applicationsResponse.ok ||
      !jobsResponse.ok
    ) {
      throw new Error("Unable to load company data.");
    }

    setProfile(await profileResponse.json());
    setApplications(await applicationsResponse.json());
    setJobs(await jobsResponse.json());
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
    setJobs([]);
    setMessage("Company logged out.");
  }

  async function searchStudents(event) {
    event.preventDefault();
    setStudentMessage("");

    const token = localStorage.getItem("company_access_token");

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
      const response = await fetch(`${API}/students?${params}`, {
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

  function handleJobChange(event) {
    const { name, value, type, checked } = event.target;

    setJobForm((currentJob) => ({
      ...currentJob,
      [name]: type === "checkbox" ? checked : value,
    }));
  }

  function resetJobForm() {
    setJobForm(emptyJob);
    setEditingJobId(null);
  }

  function editJob(job) {
    setEditingJobId(job.id);

    setJobForm({
      title: job.title || "",
      posting_date: job.posting_date || "",
      deadline: job.deadline || "",
      location: job.location || "",
      salary: job.salary || "",
      description: job.description || "",
      category: job.category || "Internship",
      skills: job.skills || "",
      is_remote: Boolean(job.is_remote),
    });

    window.scrollTo({
      top: document.body.scrollHeight,
      behavior: "smooth",
    });
  }

  async function saveJob(event) {
    event.preventDefault();
    setJobMessage("");

    const token = localStorage.getItem("company_access_token");

    const payload = {
      title: jobForm.title,
      posting_date: jobForm.posting_date || null,
      deadline: jobForm.deadline,
      location: jobForm.location,
      salary: jobForm.salary ? Number(jobForm.salary) : null,
      description: jobForm.description,
      category: jobForm.category,
      skills: jobForm.skills || null,
      is_remote: jobForm.is_remote,
    };

    try {
      const url = editingJobId
        ? `${API}/jobs/${editingJobId}`
        : `${API}/jobs`;

      const response = await fetch(url, {
        method: editingJobId ? "PUT" : "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify(payload),
      });

      const data = await response.json();

      if (!response.ok) {
        setJobMessage(data.detail || "Unable to save job.");
        return;
      }

      if (editingJobId) {
        setJobs((currentJobs) =>
          currentJobs.map((job) =>
            job.id === editingJobId ? data : job
          )
        );
        setJobMessage("Job updated successfully.");
      } else {
        setJobs((currentJobs) => [data, ...currentJobs]);
        setJobMessage("Job created successfully.");
      }

      resetJobForm();
    } catch {
      setJobMessage("Unable to connect to the backend.");
    }
  }

  async function deleteJob(jobId) {
    const shouldDelete = window.confirm(
      "Are you sure you want to delete this job?"
    );

    if (!shouldDelete) {
      return;
    }

    const token = localStorage.getItem("company_access_token");

    try {
      const response = await fetch(`${API}/jobs/${jobId}`, {
        method: "DELETE",
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });

      const data = await response.json();

      if (!response.ok) {
        setJobMessage(data.detail || "Unable to delete job.");
        return;
      }

      setJobs((currentJobs) =>
        currentJobs.filter((job) => job.id !== jobId)
      );

      setJobMessage("Job deleted successfully.");
    } catch {
      setJobMessage("Unable to connect to the backend.");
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
            Sign in to manage applicants, jobs, and company information.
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
            Manage jobs, applicants, company information, and students.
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

      <div className="company-management-card">
        <h3>Manage Jobs</h3>

        <p className="section-subtitle">
          Create, update, and delete jobs for your company.
        </p>

        {jobMessage && <p className="company-message">{jobMessage}</p>}

        <form className="job-management-form" onSubmit={saveJob}>
          <label>
            Job title
            <input
              name="title"
              value={jobForm.title}
              onChange={handleJobChange}
              placeholder="Data Analyst Internship"
              required
            />
          </label>

          <label>
            Posting date
            <input
              type="date"
              name="posting_date"
              value={jobForm.posting_date}
              onChange={handleJobChange}
            />
          </label>

          <label>
            Deadline
            <input
              type="date"
              name="deadline"
              value={jobForm.deadline}
              onChange={handleJobChange}
              required
            />
          </label>

          <label>
            Location
            <input
              name="location"
              value={jobForm.location}
              onChange={handleJobChange}
              placeholder="Santa Clara"
              required
            />
          </label>

          <label>
            Salary
            <input
              type="number"
              name="salary"
              value={jobForm.salary}
              onChange={handleJobChange}
              placeholder="85000"
              min="0"
            />
          </label>

          <label>
            Category
            <select
              name="category"
              value={jobForm.category}
              onChange={handleJobChange}
              required
            >
              <option value="Full Time">Full Time</option>
              <option value="Part Time">Part Time</option>
              <option value="On Campus">On Campus</option>
              <option value="Internship">Internship</option>
            </select>
          </label>

          <label>
            Skills
            <input
              name="skills"
              value={jobForm.skills}
              onChange={handleJobChange}
              placeholder="Python, SQL"
            />
          </label>

          <label className="checkbox-label">
            <input
              type="checkbox"
              name="is_remote"
              checked={jobForm.is_remote}
              onChange={handleJobChange}
            />
            Remote position
          </label>

          <label className="full-width-field">
            Description
            <textarea
              name="description"
              value={jobForm.description}
              onChange={handleJobChange}
              placeholder="Describe the responsibilities and qualifications."
              rows="4"
              required
            />
          </label>

          <div className="job-form-actions">
            <button type="submit" className="primary-button">
              {editingJobId ? "Update Job" : "Create Job"}
            </button>

            {editingJobId && (
              <button
                type="button"
                className="secondary-button"
                onClick={resetJobForm}
              >
                Cancel Edit
              </button>
            )}
          </div>
        </form>

        <h4 className="managed-jobs-heading">Your Jobs</h4>

        {jobs.length === 0 ? (
          <p>No jobs posted yet.</p>
        ) : (
          <div className="managed-job-grid">
            {jobs.map((job) => (
              <article className="managed-job-card" key={job.id}>
                <h4>{job.title}</h4>

                <p>
                  <strong>Category:</strong> {job.category}
                </p>

                <p>
                  <strong>Location:</strong> {job.location}
                </p>

                <p>
                  <strong>Deadline:</strong> {job.deadline}
                </p>

                <p>
                  <strong>Salary:</strong>{" "}
                  {job.salary ? `$${job.salary}` : "Not provided"}
                </p>

                <div className="job-card-actions">
                  <button
                    className="secondary-button"
                    onClick={() => editJob(job)}
                  >
                    Edit
                  </button>

                  <button
                    className="danger-button"
                    onClick={() => deleteJob(job.id)}
                  >
                    Delete
                  </button>
                </div>
              </article>
            ))}
          </div>
        )}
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