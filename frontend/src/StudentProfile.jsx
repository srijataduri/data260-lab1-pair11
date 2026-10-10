import { useEffect, useState } from "react";

const API = "http://127.0.0.1:9110";

function StudentProfile() {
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
    profile_picture_url: "",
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

    if (!response.ok) {
      setMessage("Unable to load profile.");
      return;
    }

    const data = await response.json();
    setProfile(data);
  }

  function updateField(event) {
    setProfile({
      ...profile,
      [event.target.name]: event.target.value,
    });
  }

  async function saveProfile(event) {
    event.preventDefault();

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
      <h2>My Student Profile</h2>

      <form className="profile-form" onSubmit={saveProfile}>
        <input
          name="name"
          placeholder="Name"
          value={profile.name || ""}
          onChange={updateField}
        />

        <input
          name="college_name"
          placeholder="College name"
          value={profile.college_name || ""}
          onChange={updateField}
        />

        <input
          name="city"
          placeholder="City"
          value={profile.city || ""}
          onChange={updateField}
        />

        <input
          name="state"
          placeholder="State"
          value={profile.state || ""}
          onChange={updateField}
        />

        <input
          name="country"
          placeholder="Country"
          value={profile.country || ""}
          onChange={updateField}
        />

        <input
          name="degree"
          placeholder="Degree"
          value={profile.degree || ""}
          onChange={updateField}
        />

        <input
          name="major"
          placeholder="Major"
          value={profile.major || ""}
          onChange={updateField}
        />

        <input
          name="graduation_year"
          type="number"
          placeholder="Graduation year"
          value={profile.graduation_year || ""}
          onChange={updateField}
        />

        <input
          name="cgpa"
          type="number"
          step="0.01"
          min="0"
          max="4"
          placeholder="CGPA"
          value={profile.cgpa || ""}
          onChange={updateField}
        />

        <input
          name="phone"
          placeholder="Phone"
          value={profile.phone || ""}
          onChange={updateField}
        />

        <input
          name="skillset"
          placeholder="Skills"
          value={profile.skillset || ""}
          onChange={updateField}
        />

        <textarea
          name="career_objective"
          placeholder="Career objective"
          value={profile.career_objective || ""}
          onChange={updateField}
        />

        <textarea
          name="experience"
          placeholder="Experience"
          value={profile.experience || ""}
          onChange={updateField}
        />

        <button type="submit">Save Profile</button>
      </form>

      {message && <p className="profile-message">{message}</p>}
    </section>
  );
}

export default StudentProfile;