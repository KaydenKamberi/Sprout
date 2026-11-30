import { useState } from "react";

const PLANT_CHOICES = ["Basil", "Sunflower", "Strawberry plant"] as const;

export default function AccountScreen() {
  const [username, setUsername] = useState("plant_parent");
  const [bio, setBio] = useState("I love watching things grow.");
  const [plant, setPlant] = useState<string>(PLANT_CHOICES[0]);
  const [saved, setSaved] = useState(false);

  function handleSave(event: React.FormEvent) {
    event.preventDefault();
    setSaved(true);
  }

  return (
    <div className="screen">
      <h1>Account</h1>
      <p className="screen-subtitle">Username, bio and your chosen plant.</p>
      <div className="block">
        <form className="account-form" onSubmit={handleSave}>
          <div className="form-field">
            <label className="form-label" htmlFor="account-username">
              Username
            </label>
            <input
              id="account-username"
              className="form-input"
              type="text"
              value={username}
              maxLength={32}
              onChange={(event) => {
                setUsername(event.target.value);
                setSaved(false);
              }}
            />
          </div>
          <div className="form-field">
            <label className="form-label" htmlFor="account-bio">
              Bio
            </label>
            <textarea
              id="account-bio"
              className="form-input form-textarea"
              value={bio}
              maxLength={160}
              rows={4}
              onChange={(event) => {
                setBio(event.target.value);
                setSaved(false);
              }}
            />
            <span className="form-hint">{bio.length}/160 characters</span>
          </div>
          <div className="form-field">
            <label className="form-label" htmlFor="account-plant">
              Your plant
            </label>
            <select
              id="account-plant"
              className="form-input form-select"
              value={plant}
              onChange={(event) => {
                setPlant(event.target.value);
                setSaved(false);
              }}
            >
              {PLANT_CHOICES.map((choice) => (
                <option key={choice} value={choice}>
                  {choice}
                </option>
              ))}
            </select>
          </div>
          <div className="form-actions">
            <button className="form-save" type="submit">
              Save changes
            </button>
            {saved && <span className="form-saved">Saved</span>}
          </div>
        </form>
      </div>
    </div>
  );
}
