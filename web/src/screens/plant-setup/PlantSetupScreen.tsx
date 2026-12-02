import "./PlantSetupScreen.css";

export default function PlantSetupScreen() {
  return (
    <section className="screen">
      <h1>Add a plant</h1>
      <p>Choose a species, pair a stake, and enter the calibration numbers.</p>
      <p className="screen-note">{"Mock species list: Basil, Holy basil, Thai basil."}</p>
      <p className="screen-note screen-note--placeholder">
        Placeholder screen: real content arrives in a later checkpoint.
      </p>
    </section>
  );
}
