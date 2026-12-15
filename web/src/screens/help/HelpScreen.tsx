import { useState } from "react";
import "./HelpScreen.css";
import {
  alertHelp,
  alertNotes,
  commonQuestions,
  refillNotes,
  refillSteps,
  syncFacts,
  helpSections,
  type AlertHelp,
  type HelpSection,
} from "./helpContent";

// --- Plain decision functions (pulled out of the screen so tests need no
// --- browser, same as HomeScreen's helpers) ---

// The alert search filters on every word of the explanation, so an owner can
// type "battery" or "tube" and find the right card.
export function matchesAlertQuery(alert: AlertHelp, query: string): boolean {
  const q = query.trim().toLowerCase();
  if (q === "") {
    return true;
  }
  return [alert.name, alert.meaning, alert.whatToDo, alert.clearsWhen].some(
    (text) => text.toLowerCase().includes(q),
  );
}

function alertSearchEmpty(query: string): string {
  return `No alerts match "${query.trim()}". Try another word, or clear the box to see all six.`;
}

// A small leaf for section headings, the same blade shape as the sidebar
// vine's leaves (Vine.tsx).
function LeafIcon() {
  return (
    <svg className="help-leaf" viewBox="0 -13 35 22" aria-hidden="true">
      <path d="M0,0 C8,-11 24,-13 35,-2 C24,9 8,9 0,0 Z" />
    </svg>
  );
}

// A soft vine in the bottom-right corner, purely decorative (hidden on
// phones by CSS).
function HelpWatermark() {
  return (
    <svg className="help-watermark" viewBox="0 0 200 240" aria-hidden="true">
      <path
        className="help-watermark-stem"
        d="M190,0 C150,50 185,110 135,160 C100,196 110,220 70,240"
      />
      <path
        className="help-watermark-leaf"
        transform="translate(170,45) rotate(-40) scale(1.8)"
        d="M0,0 C8,-11 24,-13 35,-2 C24,9 8,9 0,0 Z"
      />
      <path
        className="help-watermark-leaf"
        transform="translate(150,130) rotate(140) scale(1.8)"
        d="M0,0 C8,-11 24,-13 35,-2 C24,9 8,9 0,0 Z"
      />
      <path
        className="help-watermark-leaf"
        transform="translate(95,215) rotate(-30) scale(1.6)"
        d="M0,0 C8,-11 24,-13 35,-2 C24,9 8,9 0,0 Z"
      />
    </svg>
  );
}

// The tab bar across the top, from helpContent so the labels stay in one
// place. Only the selected section's panel is shown below it.
function HelpTabs({
  sections,
  activeId,
  onSelect,
}: {
  sections: HelpSection[];
  activeId: string;
  onSelect: (id: string) => void;
}) {
  return (
    <div className="help-tabs" role="tablist" aria-label="Help sections">
      {sections.map((section) => (
        <button
          key={section.id}
          type="button"
          role="tab"
          id={`help-tab-${section.id}`}
          aria-selected={section.id === activeId}
          aria-controls={`help-panel-${section.id}`}
          className={
            section.id === activeId ? "help-tab help-tab--active" : "help-tab"
          }
          onClick={() => onSelect(section.id)}
        >
          {section.title}
        </button>
      ))}
    </div>
  );
}

function TabPanel({
  section,
  labelledBy,
  children,
}: {
  section: string;
  labelledBy: string;
  children: React.ReactNode;
}) {
  return (
    <div
      className="block"
      role="tabpanel"
      id={`help-panel-${section}`}
      aria-labelledby={labelledBy}
    >
      {children}
    </div>
  );
}

// --- Screen ---
// C15 (part 1): the Help page (spec 3.7, 13.1). All text comes from
// helpContent.ts, so help.test.ts can check it without a browser. The tab
// bar shows one section at a time, like a help centre. Styles are
// screen-specific in HelpScreen.css; shared classes and theme variables come
// from index.css, so light and dark mode both work.
export default function HelpScreen() {
  const [activeId, setActiveId] = useState(helpSections[0].id);
  const [alertQuery, setAlertQuery] = useState("");
  const shownAlerts = alertHelp.filter((alert) =>
    matchesAlertQuery(alert, alertQuery),
  );

  return (
    <section className="screen help-screen">
      <HelpWatermark />
      <h1>Help</h1>
      <p className="screen-subtitle">
        What the alerts mean, the refill routine, how the sync window works,
        and answers to common questions.
      </p>

      <HelpTabs sections={helpSections} activeId={activeId} onSelect={setActiveId} />

      {activeId === "alerts" && (
        <TabPanel section="alerts" labelledBy="help-tab-alerts">
          <h2 className="help-heading">
            <LeafIcon />
            What the alerts mean
          </h2>
          <p className="help-note">
            An alert appears on the plant's page while the problem is
            happening. Here is what each one means and what to do about it.
          </p>
          <div className="help-search">
            <label className="form-label" htmlFor="help-alert-search">
              Find an alert
            </label>
            <input
              id="help-alert-search"
              className="form-input"
              type="search"
              placeholder="Type a word, like battery or tube"
              value={alertQuery}
              onChange={(event) => setAlertQuery(event.target.value)}
            />
          </div>
          {shownAlerts.length === 0 ? (
            <p className="help-note" role="status">
              {alertSearchEmpty(alertQuery)}
            </p>
          ) : (
            <ul className="help-alerts">
              {shownAlerts.map((alert) => (
                <li key={alert.type} className="help-alert">
                  <h3 className="help-alert-name">{alert.name}</h3>
                  <p>
                    <span className="help-label">What it means: </span>
                    {alert.meaning}
                  </p>
                  <p>
                    <span className="help-label">What to do: </span>
                    {alert.whatToDo}
                  </p>
                  <p>
                    <span className="help-label">When it goes away: </span>
                    {alert.clearsWhen}
                  </p>
                </li>
              ))}
            </ul>
          )}
          <ul className="help-notes">
            {alertNotes.map((note) => (
              <li key={note}>{note}</li>
            ))}
          </ul>
        </TabPanel>
      )}

      {activeId === "refill" && (
        <TabPanel section="refill" labelledBy="help-tab-refill">
          <h2 className="help-heading">
            <LeafIcon />
            The refill routine
          </h2>
          <ol className="help-steps">
            {refillSteps.map((step) => (
              <li key={step}>{step}</li>
            ))}
          </ol>
          <ul className="help-notes">
            {refillNotes.map((note) => (
              <li key={note}>{note}</li>
            ))}
          </ul>
        </TabPanel>
      )}

      {activeId === "sync" && (
        <TabPanel section="sync" labelledBy="help-tab-sync">
          <h2 className="help-heading">
            <LeafIcon />
            How the sync window works
          </h2>
          <ul className="help-facts">
            {syncFacts.map((fact) => (
              <li key={fact}>{fact}</li>
            ))}
          </ul>
        </TabPanel>
      )}

      {activeId === "questions" && (
        <TabPanel section="questions" labelledBy="help-tab-questions">
          <h2 className="help-heading">
            <LeafIcon />
            Common questions
          </h2>
          <dl className="help-questions">
            {commonQuestions.map((qa) => (
              <div key={qa.question} className="help-question">
                <dt>{qa.question}</dt>
                <dd>{qa.answer}</dd>
              </div>
            ))}
          </dl>
        </TabPanel>
      )}
    </section>
  );
}
