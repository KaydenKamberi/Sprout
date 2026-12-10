import type { AlertType } from "../../api/types";

// C15 (part 1): the Help page's text lives here as plain data, so
// help.test.ts can check every alert is explained without a browser.
// The wording is written for the plant's owner, not for engineers.

// The page's sections, used by the "on this page" links at the top. The id
// must match the id on the section in HelpScreen.tsx.
export interface HelpSection {
  id: string;
  title: string;
}

export const helpSections: HelpSection[] = [
  { id: "alerts", title: "What the alerts mean" },
  { id: "refill", title: "The refill routine" },
  { id: "sync", title: "How the sync window works" },
  { id: "questions", title: "Common questions" },
];

export interface AlertHelp {
  type: AlertType;
  name: string;
  meaning: string;
  whatToDo: string;
  clearsWhen: string;
}

// Spec 10.4: one entry per alert. There is at most one alert of each type
// per plant.
export const alertHelp: AlertHelp[] = [
  {
    type: "low_water",
    name: "Water jar is low",
    meaning:
      "The float switch in the jar has read low twice in a row, or the app's estimate says 80% of the jar has been pumped out.",
    whatToDo:
      "Refill the jar with water, then press Refill on the plant's page (see the refill routine below).",
    clearsWhen:
      "You press Refill and the next reading shows the float switch is back in the water.",
  },
  {
    type: "low_battery",
    name: "Stake battery is low",
    meaning: "The battery has been under 3.5 volts in the two latest readings.",
    whatToDo: "Charge the stake through its USB-C port.",
    clearsWhen: "A reading comes in at 3.6 volts or more.",
  },
  {
    type: "low_light",
    name: "Plant needs more light",
    meaning:
      "For three full days in a row, the plant got fewer bright hours (2,000 lux or more) than its species needs.",
    whatToDo: "Move the plant somewhere brighter.",
    clearsWhen: "Any full day gets enough light.",
  },
  {
    type: "device_offline",
    name: "Stake has not synced",
    meaning:
      "More than 30 weekday hours have passed since the stake last synced with the server.",
    whatToDo:
      "Check the stake is near a known WiFi network, or press its button to sync now. One alert over a holiday is normal: dismiss it.",
    clearsWhen: "The stake uploads again, or the stake is retired.",
  },
  {
    type: "failed_delivery",
    name: "Watering did not reach the soil",
    meaning:
      "The last two waterings both failed: the soil moisture did not rise afterwards.",
    whatToDo:
      "Check the tube is not kinked or blocked, the intake filter is clean, and the jar has water.",
    clearsWhen: "The next watering works.",
  },
  {
    type: "pump_shortfall",
    name: "Pump cannot deliver the full dose",
    meaning:
      "This plant's target dose needs more than 15 seconds of pumping, which the pump cannot do in one go.",
    whatToDo: "Lower the target millilitres for this plant.",
    clearsWhen:
      "The target is lowered, or the pump rate is recalibrated, so the dose fits.",
  },
];

// Good to know, once, at the top of the alerts section (spec 10.4):
// - Dismissing an alert hides it until it clears; it comes back if it rises
//   again.
// - There is at most one alert of each type per plant.
// - The offline banner on a plant's page is the same device_offline alert.
export const alertNotes: string[] = [
  "Dismissing an alert only hides it until it clears. If the same problem comes back, the alert comes back too.",
  "There is at most one alert of each type per plant.",
  "The offline banner on a plant's page is the same \"stake has not synced\" alert.",
];

// The refill routine (spec 6.5, 6.9, 10.4), as numbered steps.
export const refillSteps: string[] = [
  "Fill the jar with water. Rinse it first if it is due: about once a month.",
  "Put the jar back with the pump at the bottom and the tube's highest point above the water line.",
  "Press Refill on the plant's page. The app estimates how much water has been pumped, but it cannot see you refilling, so Refill resets that estimate to full.",
  "Wait for the stake's next sync. The low-water alert clears once the next reading shows the float switch is back in the water.",
];

export const refillNotes: string[] = [
  "The pump will never run while the jar is low, even if you press Water now: the float switch blocks it.",
  "If a stake is retired, Refill is disabled until it is un-retired on the Devices page.",
];

// How the sync window works (spec 7.4, 10.4).
export const syncFacts: string[] = [
  "The stake sleeps to save battery. It connects once a day, between 11:30 and 12:40, when it can see a known WiFi network.",
  "So the page shows new readings about once a day, not live. That is normal.",
  "Pressing the stake's button takes a fresh reading and syncs straight away.",
  "There is no sync-now button in the app, because a sleeping stake cannot hear the server. That is also why Water now is a queued request: it happens at the stake's next sync.",
  "Weekend readings arrive on Monday, so a quiet weekend does not mean a problem and does not raise an offline alert.",
];

export interface HelpQuestion {
  question: string;
  answer: string;
}

export const commonQuestions: HelpQuestion[] = [
  {
    question: "Why didn't my plant water when I pressed Water now?",
    answer:
      "The request waits for the stake's next daily sync. Press the stake's button if you want it to sync and water right away.",
  },
  {
    question: "Why does it say Refill when the jar looks fine?",
    answer:
      "The app estimates how much water has been pumped, while the float switch only sees the water level near the bottom. If the estimate and the float switch disagree, trust your eyes and press Refill to reset the estimate.",
  },
  {
    question: "What does retiring a stake do?",
    answer:
      "It is a pause, not a delete: the stake stops watering and is excluded from alerts, and you can undo it on the Devices page.",
  },
  {
    question: "Why does the moisture number jump after recalibrating?",
    answer:
      "Recalibrating teaches the stake what dry and wet soil read like on your plant, so readings after it are on a new scale. It settles as new readings come in.",
  },
];
