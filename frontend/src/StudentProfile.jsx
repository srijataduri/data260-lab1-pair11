import { useEffect, useState } from "react";

const API = import.meta.env.VITE_API_URL || "";

const emptyProfile = {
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
};

function StudentProfile({ onUnauthorized }) {
  const [profile, setProfile] = useState(emptyProfile);
  const [draftProfile, setDraftProfile] = useState(emptyProfile);
  const [isEditing, setIsEditing] = useState(false);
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

    const data = await response.json();
    setProfile(data);
    setDraftProfile(data);
  }

  function updateField(event) {
    const { name, value } = event.target;

    setDraftProfile((currentProfile) => ({
      ...currentProfile,
      [name]: value,
    }));
  }

  function startEditing() {
    setDraftProfile(profile);
    setMessage("");
    setIsEditing(true);
  }

  function cancelEditing() {
    setDraftProfile(profile);
    setMessage("");
    setIsEditing(false);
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
        ...draftProfile,
        graduation_year: draftProfile.graduation_year
          ? Number(draftProfile.graduation_year)
          : null,
        cgpa: draftProfile.cgpa ? Number(draftProfile.cgpa) : null,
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
    setDraftProfile(data);
    setIsEditing(false);
    setMessage("Profile updated successfully.");
  }

  function displayValue(value) {
    return value || "Not provided";
  }

  function renderField(label, name, type = "text") {
    return (
      <label className="profile-edit-field">
        {label}
        <input
          name={name}
          type={type}
          value={draftProfile[name] || ""}
          onChange={updateField}
        />
      </label>
    );
  }

  return (
    <section className="profile-section">
      <div className="profile-heading profile-heading-row">
        <div>
          <p className="eyebrow">Student account</p>
          <h2>My Student Profile</h2>
          <p className="profile-intro">
            View your information and update it whenever needed.
          </p>
        </div>

        {!isEditing && (
          <button
            type="button"
            className="profile-edit-button"
            onClick={startEditing}
          >
            Edit Profile
          </button>
        )}
      </div>

      {!isEditing ? (
        <div className="profile-card">
          <div className="profile-card-header">
            <div className="profile-avatar">
              {(profile.name || "S").charAt(0).toUpperCase()}
            </div>

            <div>
              <h3>{displayValue(profile.name)}</h3>
              <p>{displayValue(profile.college_name)}</p>
            </div>
          </div>

          <div className="profile-details-grid">
            <div className="profile-detail">
              <span>Location</span>
              <strong>
                {[profile.city, profile.state, profile.country]
                  .filter(Boolean)
                  .join(", ") || "Not provided"}
              </strong>
            </div>

            <div className="profile-detail">
              <span>Degree</span>
              <strong>{displayValue(profile.degree)}</strong>
            </div>

            <div className="profile-detail">
              <span>Major</span>
              <strong>{displayValue(profile.major)}</strong>
            </div>

            <div className="profile-detail">
              <span>Graduation year</span>
              <strong>{displayValue(profile.graduation_year)}</strong>
            </div>

            <div className="profile-detail">
              <span>CGPA</span>
              <strong>{displayValue(profile.cgpa)}</strong>
            </div>

            <div className="profile-detail">
              <span>Phone</span>
              <strong>{displayValue(profile.phone)}</strong>
            </div>

            <div className="profile-detail">
              <span>Skills</span>
              <strong>{displayValue(profile.skillset)}</strong>
            </div>
          </div>

          <div className="profile-long-details">
            <div>
              <span>Career objective</span>
              <p>{displayValue(profile.career_objective)}</p>
            </div>

            <div>
              <span>Experience</span>
              <p>{displayValue(profile.experience)}</p>
            </div>
          </div>
        </div>
      ) : (
        <form className="profile-form profile-edit-card" onSubmit={saveProfile}>
          {renderField("Name", "name")}
          {renderField("College name", "college_name")}
          {renderField("City", "city")}
          {renderField("State", "state")}
          {renderField("Country", "country")}
          {renderField("Degree", "degree")}
          {renderField("Major", "major")}
          {renderField("Graduation year", "graduation_year", "number")}
          {renderField("CGPA", "cgpa", "number")}
          {renderField("Phone", "phone")}
          {renderField("Skills", "skillset")}

          <label className="profile-wide-field">
            Career objective
            <textarea
              name="career_objective"
              value={draftProfile.career_objective || ""}
              onChange={updateField}
              rows="4"
            />
          </label>

          <label className="profile-wide-field">
            Experience
            <textarea
              name="experience"
              value={draftProfile.experience || ""}
              onChange={updateField}
              rows="4"
            />
          </label>

          <div className="profile-form-actions">
            <button
              type="button"
              className="profile-cancel-button"
              onClick={cancelEditing}
            >
              Cancel
            </button>

            <button type="submit" className="primary-button">
              Save Changes
            </button>
          </div>
        </form>
      )}

      {message && <p className="profile-message">{message}</p>}
    </section>
  );
}

export default StudentProfile;