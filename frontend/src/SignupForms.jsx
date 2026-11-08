import { useState } from "react";

const API = import.meta.env.VITE_API_URL || "";

function SignupForms() {
  const [type, setType] = useState("student");
  const [message, setMessage] = useState("");

  const [student, setStudent] = useState({
    name: "",
    email: "",
    password: "",
    college_name: "",
  });

  const [company, setCompany] = useState({
    name: "",
    email: "",
    password: "",
    location: "",
    description: "",
    contact_information: "",
  });

  function updateStudent(event) {
    setStudent({
      ...student,
      [event.target.name]: event.target.value,
    });
  }

  function updateCompany(event) {
    setCompany({
      ...company,
      [event.target.name]: event.target.value,
    });
  }

  async function submitStudentSignup(event) {
    event.preventDefault();
    setMessage("");

    const response = await fetch(`${API}/auth/student/signup`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(student),
    });

    const data = await response.json();

    if (!response.ok) {
      setMessage(data.detail || "Student signup failed.");
      return;
    }

    setMessage(
      "Student account created successfully. You can now log in."
    );

    setStudent({
      name: "",
      email: "",
      password: "",
      college_name: "",
    });
  }

  async function submitCompanySignup(event) {
    event.preventDefault();
    setMessage("");

    const response = await fetch(`${API}/auth/company/signup`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(company),
    });

    const data = await response.json();

    if (!response.ok) {
      setMessage(data.detail || "Company signup failed.");
      return;
    }

    setMessage(
      "Company account created successfully. You can now log in."
    );

    setCompany({
      name: "",
      email: "",
      password: "",
      location: "",
      description: "",
      contact_information: "",
    });
  }

  return (
    <section className="signup-section">
      <div className="signup-card">
        <h2>Create an Account</h2>

        <div className="signup-switcher">
          <button
            className={type === "student" ? "active-signup-tab" : ""}
            onClick={() => {
              setType("student");
              setMessage("");
            }}
          >
            Student Signup
          </button>

          <button
            className={type === "company" ? "active-signup-tab" : ""}
            onClick={() => {
              setType("company");
              setMessage("");
            }}
          >
            Company Signup
          </button>
        </div>

        {type === "student" && (
          <form className="signup-form" onSubmit={submitStudentSignup}>
            <label>
              Student Name
              <input
                name="name"
                value={student.name}
                onChange={updateStudent}
                required
              />
            </label>

            <label>
              Email
              <input
                type="email"
                name="email"
                value={student.email}
                onChange={updateStudent}
                required
              />
            </label>

            <label>
              Password
              <input
                type="password"
                name="password"
                value={student.password}
                onChange={updateStudent}
                minLength="8"
                required
              />
            </label>

            <label>
              College Name
              <input
                name="college_name"
                value={student.college_name}
                onChange={updateStudent}
                required
              />
            </label>

            <button className="signup-button" type="submit">
              Create Student Account
            </button>
          </form>
        )}

        {type === "company" && (
          <form className="signup-form" onSubmit={submitCompanySignup}>
            <label>
              Company Name
              <input
                name="name"
                value={company.name}
                onChange={updateCompany}
                required
              />
            </label>

            <label>
              Company Email
              <input
                type="email"
                name="email"
                value={company.email}
                onChange={updateCompany}
                required
              />
            </label>

            <label>
              Password
              <input
                type="password"
                name="password"
                value={company.password}
                onChange={updateCompany}
                minLength="8"
                required
              />
            </label>

            <label>
              Location
              <input
                name="location"
                value={company.location}
                onChange={updateCompany}
                required
              />
            </label>

            <label>
              Description
              <textarea
                name="description"
                value={company.description}
                onChange={updateCompany}
              />
            </label>

            <label>
              Contact Information
              <input
                name="contact_information"
                value={company.contact_information}
                onChange={updateCompany}
              />
            </label>

            <button className="signup-button" type="submit">
              Create Company Account
            </button>
          </form>
        )}

        {message && <p className="signup-message">{message}</p>}
      </div>
    </section>
  );
}

export default SignupForms;