import "./AccountScreen.css";

export default function AccountScreen() {
  return (
    <section className="screen">
      <h1>Account</h1>
      <p>Your account: email and time zone.</p>
      <p className="screen-note">{"Mock data: a@example.com, America/Los_Angeles."}</p>
      <p className="screen-note screen-note--placeholder">
        Placeholder screen: real content arrives in a later checkpoint.
      </p>
    </section>
  );
}
