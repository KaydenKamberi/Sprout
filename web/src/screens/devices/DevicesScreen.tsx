import "./DevicesScreen.css";

export default function DevicesScreen() {
  return (
    <section className="screen">
      <h1>Devices</h1>
      <p>Every stake on the account: name, serial, firmware, and when it was last seen.</p>
      <p className="screen-note">{"Mock data: Kitchen stake (SPROUT-001)."}</p>
      <p className="screen-note screen-note--placeholder">
        Placeholder screen: real content arrives in a later checkpoint.
      </p>
    </section>
  );
}
