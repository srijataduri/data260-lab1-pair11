import { useEffect, useState } from "react";

const API = import.meta.env.VITE_API_URL || "";

function StudentProfile({ onUnauthorized }) {
  const [profile, setProfile] = useState({
    name: "",
    college_name: "",
    city: "",
    state: "",
    country: "",
    career_objective: "",
    degree: "",
    major: "",
    graduation_year: "",
    cgpa: "",
    experience: "",
    phone: "",
    skillset: "",
  });

  const [message, setMessage] = useState("");

  useEffect(() => {
    loadProfile();
  }, []);

  async function loadProfile() {
    const token = localStorage.getItem("access_token");

    const response = await fetch(`${API}/students/me/profile`, {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    if (response.status === 401) {
      onUnauthorized();
      return;
    }

    if (!response.ok) {
      setMessage("Unable to load profile.");
      return;
    }

    setProfile(await response.json());
  }

  function updateField(event) {
    setProfile((currentProfile) => ({
      ...currentProfile,
      [event.target.name]: event.target.value,
    }));
  }

  async function saveProfile(event) {
    event.preventDefault();
    setMessage("");

    const token = localStorage.getItem("access_token");

    const response = await fetch(`${API}/students/me/profile`, {
      method: "PUT",
      headers: {
        Authorization: `Bearer ${token}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        ...profile,
        graduation_year: profile.graduation_year
          ? Number(profile.graduation_year)
          : null,
        cgpa: profile.cgpa ? Number(profile.cgpa) : null,
      }),
    });

    if (response.status === 401) {
      onUnauthorized();
      return;
    }

    const data = await response.json();

    if (!response.ok) {
      setMessage(data.detail || "Profile update failed.");
      return;
    }

    setProfile(data);
    setMessage("Profile updated successfully.");
  }

  return (
    <section className="profile-section">
      <div className="profile-heading">
        <p className="eyebrow">Student account</p>
        <h2>My Student Profile</h2>
        <p className="profile-intro">
          Keep your information updated so companies can find the right match.
        </p>
      </div>

      <form className="profile-form" onSubmit={saveProfile}>
        <label>
          Name
          <input name="name" value={profile.name || ""} onChange={updateField} />
        </label>

        <label>
          College name
          <input
            name="college_name"
            value={profile.college_name || ""}
            onChange={updateField}
          />
        </label>

        <label>
          City
          <input name="city" value={profile.city || ""} onChange={updateField} />
        </label>

        <label>
          State
          <input name="state" value={profile.state || ""} onChange={updateField} />
        </label>

        <label>
          Country
          <input
            name="country"
            value={profile.country || ""}
            onChange={updateField}
          />
        </label>

        <label>
          Degree
          <input name="degree" value={profile.degree || ""} onChange={updateField} />
        </label>

        <label>
          Major
          <input name="major" value={profile.major || ""} onChange={updateField} />
        </label>

        <label>
          Graduation year
          <input
            name="graduation_year"
            type="number"
            value={profile.graduation_year || ""}
            onChange={updateField}
          />
        </label>

        <label>
          CGPA
          <input
            name="cgpa"
            type="number"
            step="0.01"
            min="0"
            max="4"
            value={profile.cgpa || ""}
            onChange={updateField}
          />
        </label>

        <label>
          Phone
          <input name="phone" value={profile.phone || ""} onChange={updateField} />
        </label>

        <label>
          Skills
          <input
            name="skillset"
            value={profile.skillset || ""}
            onChange={updateField}
          />
        </label>

        <label className="profile-wide-field">
          Career objective
          <textarea
            name="career_objective"
            value={profile.career_objective || ""}
            onChange={updateField}
            rows="4"
          />
        </label>

        <label className="profile-wide-field">
          Experience
          <textarea
            name="experience"
            value={profile.experience || ""}
            onChange={updateField}
            rows="4"
          />
        </label>

        <button type="submit" className="primary-button profile-save-button">
          Save Profile
        </button>
      </form>

      {message && <p className="profile-message">{message}</p>}
    </section>
  );
}

export default StudentProfile;
