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

// The "on this page" links, from helpContent so the titles stay in one place.
function TableOfContents({ sections }: { sections: HelpSection[] }) {
  return (
    <nav className="help-toc" aria-label="On this page">
      <span className="help-toc-title">On this page</span>
      <ul>
        {sections.map((section) => (
          <li key={section.id}>
            <a href={`#${section.id}`}>{section.title}</a>
          </li>
        ))}
      </ul>
    </nav>
  );
}

// --- Screen ---
// C15 (part 1): the Help page (spec 3.7, 13.1). All text comes from
// helpContent.ts, so help.test.ts can check it without a browser. Styles are
// screen-specific in HelpScreen.css; shared classes and theme variables come
// from index.css, so light and dark mode both work.
export default function HelpScreen() {
  const [alertQuery, setAlertQuery] = useState("");
  const shownAlerts = alertHelp.filter((alert) =>
    matchesAlertQuery(alert, alertQuery),
  );

  return (
    <section className="screen">
      <h1>Help</h1>
      <p className="screen-subtitle">
        What the alerts mean, the refill routine, how the sync window works,
        and answers to common questions.
      </p>

      <TableOfContents sections={helpSections} />

      <div className="block" id="alerts">
        <h2>What the alerts mean</h2>
        <p className="help-note">
          An alert appears on the plant's page while the problem is happening.
          Here is what each one means and what to do about it.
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
      </div>

      <div className="block" id="refill">
        <h2>The refill routine</h2>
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
      </div>

      <div className="block" id="sync">
        <h2>How the sync window works</h2>
        <ul className="help-facts">
          {syncFacts.map((fact) => (
            <li key={fact}>{fact}</li>
          ))}
        </ul>
      </div>

      <div className="block" id="questions">
        <h2>Common questions</h2>
        <dl className="help-questions">
          {commonQuestions.map((qa) => (
            <div key={qa.question} className="help-question">
              <dt>{qa.question}</dt>
              <dd>{qa.answer}</dd>
            </div>
          ))}
        </dl>
      </div>
    </section>
  );
}
