import "./DiagnosisHistoryScreen.css";
export default function DiagnosisHistoryScreen() {
  return (
    <section className="screen">
      <h1>Diagnosis history</h1>
      <p className="screen-subtitle">Past photos and results, newest first.</p>
      <div className="block"><span className="ph-chip">Past diagnoses go here</span></div>
    </section>
  );
}
