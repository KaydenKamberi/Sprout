import "./HomeScreen.css";

export default function HomeScreen() {
  return (
    <section className="screen">
      <h1>Home</h1>
      <p>Your plants at a glance: status, latest soil moisture index, and open alerts.</p>
      <p className="screen-note">{"Mock data: Basil (ok) and Mint (no_data)."}</p>
      <p className="screen-note screen-note--placeholder">
        Placeholder screen: real content arrives in a later checkpoint.
      </p>
    </section>
  );
}
