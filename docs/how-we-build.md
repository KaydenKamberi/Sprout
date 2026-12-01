# How we build Sprout

This guide is for Eli, Ca'Marion and Megan. It shows how to build one checkpoint, from task card to merged code, using Mistral or Google AI Studio and the GitHub website. You won't need to type any commands.

Kayden is away on Monday 16 Nov, so everything you need to start is here.

## 1. The big picture

1. **The spec** (`docs/Sprout Master Specification v3.md`) says what to build.
2. **A task card** in the `tasks/` folder (for example `tasks/B3.md`) is the work order for one checkpoint.
3. **Your AI coding agent** writes the code from the card.
4. **GitHub Actions** tests every pull request automatically.
5. **A reviewer and a tester check it,** then it's merged into `main`.

A few words you'll see:

- **`main`:** the shared, finished version of the code.
- **Branch:** your own copy of the code, where you work without touching `main`.
- **Pull request (PR):** a request to add your branch's changes to `main`. It's where reviews, questions and test results live.
- **CI check:** an automatic test run on your pull request. Green means it passed; red means something failed.
- **Draft pull request:** a pull request marked "not finished yet". Everyone can see your progress and the checks still run, but it can't be merged until you press **Ready for review**.
- **Checkpoint:** a piece of the project from the spec, such as B3 or C1. Replit also uses the word "checkpoint" for its own save points; in this guide it always means a spec checkpoint.

## 2. This week's way of working

This week we use the simple flow in section 4: you, your agent and your pull request.

From **Monday 30 Nov** the team moves to an automated loop: a manager AI hands out task cards and retries failed tests for you. This guide will be updated then.

## 3. One-time setup

Your main coding tools are **Mistral** and **Google AI Studio**. Both connect to the repo and work on your branch. Replit is a backup only (section 3.4).

### 3.1 Accept the GitHub invite

1. Open the email from GitHub inviting you to **KaydenKamberi/Sprout** (or open the repo while signed in; GitHub shows the invite at the top).
2. Press **Accept invitation**. Without this you can't create branches or pull requests.

### 3.2 Connect Mistral or Google AI Studio to the repo

1. Connect at least one of them (both is fine) to the GitHub repo **KaydenKamberi/Sprout**:
   - **Mistral:** use its GitHub connector.
   - **Google AI Studio:** use its option to import or connect a GitHub repository.
2. Allow it to read the repo and push to branches. Button names can differ slightly between versions.
3. If you can't find the option, ask in the team chat.

### 3.3 MySQL only, and tests run on GitHub

1. **Sprout uses MySQL 8.4 only.** Never let any tool create its own database (PostgreSQL, Replit Database or SQLite).
2. Backend tests don't run inside your coding tool. They run on GitHub (GitHub Actions) every time a change is pushed to a pull request. That's normal.
3. Put this sentence in your first message to the agent every time: *"Do not create or use any other database, including a Replit database or SQLite. This project uses MySQL 8.4 only. Backend tests run in GitHub Actions."*

### 3.4 Backup: Replit

Use Replit only when you're stuck and want it to check everything at once.

1. In Replit choose **Create App**, then **Import from GitHub**, and pick **KaydenKamberi/Sprout**.
2. When Replit asks how to set up the import, choose **Leave it as imported**.
3. **Never let Replit create a database.** If it offers one, say no.
4. Work on your existing branch and pull request, exactly as in section 4. Replit credits are limited (about $20 each), so go back to Mistral or AI Studio once you're unstuck.

## 4. Building one checkpoint (the simple flow)

### a. Check you're ready

1. Open your task card in `tasks/`. Read section 3, **"Depends on"**.
2. On GitHub, open the **Pull requests** tab, then **Closed**, and check every card your card depends on is **merged**. If one isn't, pick a different card from the table in section 6, or ask in the team chat.

### b. Create your branch on the GitHub website

1. Open the repo on GitHub. Above the file list, press the branch menu (it says **main**).
2. Type the branch name **exactly** as the card's header says (for example `b3-ingest`).
3. Press **Create branch: b3-ingest from main**. It starts from the latest `main`, so it's up to date.
4. Check that the branch menu now shows your branch, not `main`.

### c. Give your agent the whole card

1. Open the task card and copy **all of it**, from the top line to the end. Don't summarise it.
2. Paste it into Mistral or Google AI Studio with a message like this:

   > "Build this task card exactly on the branch b3-ingest, and push your changes to that branch. Change only the files listed in its section 5. Follow its standing rules. Do not create or use any other database, including a Replit database or SQLite. If the card doesn't answer something, stop and tell me instead of guessing."

   Use your own branch name instead of `b3-ingest`.

### d. Open a draft pull request early

Open it as soon as the agent has pushed its first change (GitHub needs at least one change on the branch). Then everyone can see your progress, and the checks run on every push.

1. On the GitHub website, open the repo. A yellow banner says your branch had recent pushes: press **Compare & pull request**.
   - No banner? Open **Pull requests**, then **New pull request**, and pick your branch.
2. Check the top says **base: main** and **compare: your branch**.
3. **Title:** the checkpoint ID first, exactly as in the card's header (for example `B3: Ingest endpoint`).
4. **Description:** say what you're building in a few sentences, and list any questions (step i).
5. Press the arrow next to **Create pull request**, choose **Create draft pull request**, then press it.

### e. Pick the right tool

1. **Mistral or Google AI Studio** builds the checkpoint, answers questions and makes fixes.
2. **Replit** is a backup only (section 3.4), for when you're stuck and want it to check everything at once.

### f. Never copy code by hand out of a chat window

1. The agent edits the files in the repo directly and pushes them to your branch.
2. If a chat answer contains code, give the answer to your connected agent and let it make the change. Don't paste code into files yourself.

### g. Watch the CI checks

1. Scroll to the bottom of your pull request. There are three checks: **server**, **web** and **firmware**. They take a minute or two.
2. **Green tick:** all tests passed.
3. **Red cross:** one failed. Then:
   1. Press **Details** next to the red check.
   2. Open the step with the red mark and find the error.
   3. Copy the **exact** error text, not a summary.
   4. Give it to your agent: *"This test failed in GitHub Actions. Fix it without changing files outside the card's list."*
   5. Have the agent push the fix **to the same branch**. The checks run again by themselves.
   6. Repeat until everything is green.
4. **Your branch is behind `main`** (GitHub shows an **Update branch** button): press it, then tell your agent to get the latest version of your branch before it changes anything else.

### h. Mark the pull request ready

1. When the card is built and the checks finish (step g), copy the test results into the description:
   - press **Details** on a check and copy the test summary lines;
   - edit the description with the **...** menu, then **Edit**.
2. Update the description so it says what you built.
3. Press **Ready for review** near the bottom of the pull request.

### i. When the card or the spec doesn't answer something

1. Don't let the agent guess.
2. Write the question on your pull request:
   - open the **Conversation** tab;
   - type it in the comment box at the bottom;
   - say which card and which step it's about.
3. Each card's section 9, **"Stop and ask"**, lists the questions already known. If yours is one of them, use the card's suggested placeholder only if the card says to, and say so in the pull request.
4. Keep working on another part of the card while you wait.

### j. Review, test and merge

1. **The tester checks it** once the checks are green and the pull request is marked ready. The tester is never the person who built it.
   - Frontend: Ca'Marion tests Megan's checkpoints (spec 3.7), and the other frontend person reviews any change to the shared files (`web/src/api/types.ts`, `web/src/components/`).
   - Other cards: the tester is agreed on the pull request.
2. **Megan witnesses any gate** (a "G" test in the spec) the checkpoint touches.
3. **Kayden reviews each pull request with Claude Code** (spec 3.9 step 4): against the task card, against sections 8 and 9, and by running the tests.
   - **If it is mergeable, he merges it** into `main`.
   - **Otherwise he writes the problems up as a GitHub issue that tags the owner,** and the owner fixes them **on the same branch**. The pull request stays open, and the next push re-runs the checks. When it's fixed, Kayden reviews it again.
4. **Nobody merges their own pull request.**

## 5. The standing rules

Copied word for word from spec 3.9. They're in every task card too.

- MySQL 8.4 only. Never use Replit's built-in database, SQLite or any other database.
- Never rename, remove or retype a field in section 8 or a column in section 9.
- Change only the files the card lists. Anything else needs a line in the pull request saying why.
- If this spec does not say, stop and ask in the pull request instead of inventing an answer.

## 6. Who builds what this week

| Card | Owner | Due (week of) | Depends on |
| --- | --- | --- | --- |
| [B1](../tasks/B1.md) Database schema | Kayden | 9 Nov | Nothing |
| [B2](../tasks/B2.md) Data simulator | Kayden | 9 Nov | B1 |
| [B4](../tasks/B4.md) Device key auth | Eli | 16 Nov | B1 |
| [B17](../tasks/B17.md) Provisioning tools | Eli | 16 Nov | B1 to start; merges after B4 (the USB tool waits for answers to its questions) |
| [B3](../tasks/B3.md) Ingest endpoint | Eli | 16 Nov | B1, B2, B4 |
| [B6](../tasks/B6.md) Read endpoints | Eli | 30 Nov | B1, B4 |
| [B5](../tasks/B5.md) Config reply | Eli | 30 Nov | B3, B4 |
| [B16](../tasks/B16.md) Live server on Oracle Cloud | Kayden | 30 Nov | The Oracle machine; B1 to load species; B3 and B4 before a real stake posts |
| [C1](../tasks/C1.md) Dashboard shell | Ca'Marion | 16 Nov | Nothing |
| [C2](../tasks/C2.md) Live data | Ca'Marion | 30 Nov | C1, B6 (and B16 for the live server) |
| [C3](../tasks/C3.md) The chart | Ca'Marion | 30 Nov | C1, C2 |

Megan has no task card this week. Her design checkpoints (D1, D3, D4 and D6) don't need a coding tool. She reviews changes to the shared web files and witnesses gates.

**Eli's order this week:**

1. **First, B4 and B17.** Both need B1 merged. B17 uses B4's key-hashing helper, so merge B4 before B17.
2. **Then B3 and B6,** once B1 and B2 are merged (B3 also needs B4).
3. **B5 comes after B3.**

Remember the limit of two open branches at a time.

### Batch 2 (weeks of 30 Nov and 7 Dec)

Every batch-2 card starts with a line `Status: draft`. **Only start a card once Kayden has changed that line to `Status: ready`** (see `tasks/README.md`).

| Card | Owner | Due (week of) | Depends on |
| --- | --- | --- | --- |
| [B8](../tasks/B8.md) Claim and plant setup | Eli | 7 Dec | B6 and B17 merged (B1 and B4 already are) |
| [B9](../tasks/B9.md) Water now and refill | Eli | 7 Dec | B6; B3 and B5 for the round trip to the stake; B16 for the hourly job |
| [B10](../tasks/B10.md) Alerts engine | Eli | 7 Dec | The rules can start now (B1); B6, B5 and B16 to finish; B9 for Refill |
| [C4](../tasks/C4.md) Claim and plant setup | Ca'Marion | 7 Dec | C1 and C2; B8 and B6 to use the real server |
| [C5](../tasks/C5.md) Stat cards | Ca'Marion | 7 Dec | C1 and C2; B6 for real data |
| [C7](../tasks/C7.md) Water now and refill | Ca'Marion | 7 Dec | C1 and C2; B9 and B6 to use the real server |
| [A3](../tasks/A3.md) Sensors reading | Kayden | 9 Nov | A17 (supervision) before soldering the header pins |
| [A4](../tasks/A4.md) Battery sensing | Kayden | 16 Nov | A3's header pins; the 3.3 V stop finishes in A8 |
| [A5](../tasks/A5.md) Pump driver | Kayden | 16 Nov | A3's header pins |
| [A6](../tasks/A6.md) Pump calibrated | Kayden | 16 Nov | A5 |
| [A7](../tasks/A7.md) Float switch | Kayden | 16 Nov | A5; the float switch part |
| [A8](../tasks/A8.md) Control logic | Kayden | 30 Nov | Six sub-steps: A8.1 can start now; A8.2 needs A3 to A7; A8.6 needs B3, B5, B16 and B17 |
| [A9a](../tasks/A9a.md) First reading stored | Kayden | 30 Nov | B16 (hostname Q19), B3, B5, B17; A3 and A4 |
| [A9b](../tasks/A9b.md) Posting to the server | Kayden | 30 Nov | A8.3 to A8.6, A9a, B3, B16 |
| [A10](../tasks/A10.md) Soldered permanent build | Kayden | 30 Nov | Every bench gate (G3 to G14) on the breadboard; A17; Q6 and Q18; G8 |
| [A11](../tasks/A11.md) Enclosure sealed | Kayden | 30 Nov | Design's enclosure drawing (D6); the Q27 parts; A10 |
| [A12](../tasks/A12.md) Sleep current | Kayden | 30 Nov | G8: the breadboard (A3 to A7); G23: A10 and A11 |
| [A13](../tasks/A13.md) 72-hour soil run | Kayden | 7 Dec (Mon 7 – Thu 10 Dec) | A8 to A12, A9a, A9b; B16, B3, B5; calibration entered (B8 and C4, or by hand); Megan monitors (D9) |

**Eli's order for batch 2:** B8 and B9 first (both need B6), then B10 (it needs B5, B16 and B9). The alert rules in B10 can be written earlier, because they need only the tables.

**Ca'Marion's order for batch 2:** C4, C5 and C7 all build on C1 and C2. C5 only reads, so it is the easiest to start with. C4 and C7 change data, so read their "which server" rule before pressing buttons on the live server, and **never during the G20 soil test, 7 to 10 Dec**.

## 7. When you're stuck

1. Write the question in your pull request, or in the team chat if you don't have a pull request yet.
2. Say **which card** and **which step** (for example "B3, step g").
3. Paste the **exact** error text, not a description of it.
