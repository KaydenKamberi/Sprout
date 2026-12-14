import "./DevicesScreen.css";
export default function DevicesScreen() {
  return (
    <section className="screen">
      <h1>Devices</h1>
      <p className="screen-subtitle">
        The account's stakes: which plant each waters, last seen, rename,
        reassign, retire with undo, sensor replaced.
      </p>
      <div className="block"><span className="ph-chip">Stake list goes here</span></div>
    </section>
  );
}
