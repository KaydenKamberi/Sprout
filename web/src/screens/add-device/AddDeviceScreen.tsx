import "./AddDeviceScreen.css";

export default function AddDeviceScreen() {
  return (
    <section className="screen">
      <h1>Add a stake</h1>
      <p>Claim a stake by entering the code printed in its box.</p>
      <p className="screen-note">{"Mock data: SPROUT-001 is already claimed by Basil."}</p>
      <p className="screen-note screen-note--placeholder">
        Placeholder screen: real content arrives in a later checkpoint.
      </p>
    </section>
  );
}
