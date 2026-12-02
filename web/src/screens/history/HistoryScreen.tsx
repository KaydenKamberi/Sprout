import "./HistoryScreen.css";

export default function HistoryScreen() {
  return (
    <section className="screen">
      <h1>Watering history</h1>
      <p>When the pump ran for this plant and how the soil moisture index responded.</p>
      <p className="screen-note">{"Mock data: 4 recorded waterings, 3 in the last 7 days."}</p>
      <p className="screen-note screen-note--placeholder">
        Placeholder screen: real content arrives in a later checkpoint.
      </p>
    </section>
  );
}
