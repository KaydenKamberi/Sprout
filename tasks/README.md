# Task cards

Every checkpoint gets one task card in this folder, named after the checkpoint:
`tasks/<checkpoint>.md`, for example `tasks/B3.md`.

Kayden writes the cards with Claude Code from the spec (`docs/Sprout Master Specification v3.md`),
in weekly batches, a week ahead of their due week. The owner reads the card and agrees to it
before their coding agent touches any code. The owner then makes a branch named after the
checkpoint (for example `b3-ingest`) and gives the card to their agent.

## The Status line: draft or ready

From batch 2 on, the **first line** of every card says either `Status: draft` or `Status: ready`.

- **`Status: draft`:** the card is written but not yet approved. **Don't start it.** Don't make its branch, and don't give it to a coding agent. Read it and raise questions on its pull request or in the team chat.
- **`Status: ready`:** Kayden has approved it and it may start, once the cards in its section 3, "Depends on", are merged.
- **Only Kayden changes `draft` to `ready`,** in a small pull request that changes only that line. Usually he does it once the card's "Depends on" are merged and its open Stop-and-ask questions have answers, or have placeholders the card says to use.
- A coding agent that is given a card whose first line says `Status: draft` stops and says so, instead of building it.

Batch-1 cards (B1 to B6, B16, B17, C1 to C3) have no Status line. They were approved when they merged.

## What a card holds (spec 3.9, step 1)

- The checkpoint and its "Done when".
- The spec sections it depends on, copied in, not linked.
- The files it may create or change.
- The test or gate that proves it.
- The standing rules below.

## Standing rules in every task card (spec 3.9)

- MySQL 8.4 only. Never use Replit's built-in database, SQLite or any other database.
- Never rename, remove or retype a field in section 8 or a column in section 9.
- Change only the files the card lists. Anything else needs a line in the pull request saying why.
- If this spec does not say, stop and ask in the pull request instead of inventing an answer.
