import "./AccountScreen.css";
import { useState } from "react";

export default function AccountScreen() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [saved, setSaved] = useState(false);

  function handleSave(event: React.FormEvent) {
    event.preventDefault();
    setSaved(true);
  }

  return (
    <div className="screen">
      <h1>Account</h1>
      <p className="screen-subtitle">Your email and password.</p>
      <div className="block">
        <form className="account-form" onSubmit={handleSave}>
          <div className="form-field">
            <label className="form-label" htmlFor="account-email">
              Email
            </label>
            <input
              id="account-email"
              className="form-input"
              type="email"
              value={email}
              onChange={(event) => {
                setEmail(event.target.value);
                setSaved(false);
              }}
            />
          </div>
          <div className="form-field">
            <label className="form-label" htmlFor="account-password">
              Password
            </label>
            <input
              id="account-password"
              className="form-input"
              type="password"
              value={password}
              onChange={(event) => {
                setPassword(event.target.value);
                setSaved(false);
              }}
            />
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
