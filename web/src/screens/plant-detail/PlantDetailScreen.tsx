import "./PlantDetailScreen.css";

export default function PlantDetailScreen() {
  return (
    <section className="screen">
      <h1>Plant detail</h1>
      <p>Live view for one plant: the 14-day chart, stat cards, water now, and the learning model.</p>
      <p className="screen-note">{"Mock data: Basil with stake SPROUT-001, soil moisture index 50.4."}</p>
      <p className="screen-note screen-note--placeholder">
        Placeholder screen: real content arrives in a later checkpoint.
      </p>
    </section>
  );
}
