# Autopilot and the Weakest Link: design

Date: 21 Dec 2026. Status: DRAFT, awaiting approval. Nothing is built.

## Why

The championship judges how an agent reasons, plans, uses tools and takes
action. SANAD's agents work, but each is started by its own command and the
office screen plays a scripted event stream. One goal should set the team to
work, and what the screen shows should be what happened.

Feature freeze: 27 Dec 2026. The user is working to a 4 Jan 2027 submission.

## Goals

1. One goal in; a cited brief or an honest refusal out.
2. Every step chosen for a stated reason and logged.
3. No page is read without a person's approval.
4. Every published answer is challenged first, at its weakest link.
5. Any run can be replayed with no model call.

## Non-goals

Portfolio optimisation, share-price data, price targets, buy or sell
instructions, news, more companies, more office visuals.

## Anti-goals

- A model supplying or calculating a number.
- Client data reaching a model.
- A staged event presented as a real one.

## Approaches

| | Trade-off |
|---|---|
| A. Fixed sequence | Free and reliable, but a script rather than an agent |
| **B. Model chooses, code controls (recommended)** | Real decisions inside hard limits; costs a few model calls a run |
| C. Model with free use of tools | Could bypass the citation and budget rules; rejected |

A remains as the fallback when the model fails or its call cap is reached. The
log says which one chose each step.

## How a run works

The model sees the goal, the analyses available, the refusals, the reading
plan's cost and the steps so far. It returns one action and a one-sentence
reason. Code validates the action before running it.

| Action | Uses | Rule |
|---|---|---|
| `analyse` | `router` | no model call |
| `plan_reading` | `gaps`, `scout` | no model call |
| `request_pages` | `filings`, `ingest` | stops for a person's yes or no |
| `challenge` | Weakest Link (new) | required before `write_brief` |
| `write_brief` | `brief`, `publish_gate` | gate must allow it |
| `stop` | - | must state what is missing |

Limits: 8 decisions a run. An invalid action is refused, logged and counted.
Two invalid actions in a row hand over to the fixed sequence.

## The Weakest Link

A *sanad* is a chain of transmission, judged by its weakest link. This agent
applies that to SANAD's own answer: where is this chain weakest, and how much
would have to change before the conclusion did?

Code finds and measures the candidates. None is invented by the model.

| Weakness | On today's evidence |
|---|---|
| Rests on a contestable choice | Aldar net debt/EBITDA is 0.49x or 0.98x, depending on the hybrid notes |
| Not current | ENBD headroom is at 31 Dec 2025; a 30 Sep 2026 filing exists without the figures |
| All figures from one page | DIB's rebuilt ratio rests on page 204 alone |
| Rests on a lower-authority document | uses the existing authority ranking |

**Break point.** Where a cited limit exists, code calculates how far the
figures must move to reach it. ENBD's total capital ratio is 16.6% against a
14.57% minimum, so risk-weighted assets could grow about 13.9% with capital
unchanged before the ratio reached the floor. Where no limit has been cited,
such as for Aldar, the brief says there is none. It does not invent one.

The break point is saved with the brief and checked against the next filing.

The order of weaknesses is fixed in code: contestable choice, not current,
lower authority, single page. No model call is needed.

## Budgets

- Page budget: unchanged, 45 of 100 spent. Autopilot charges the same ledger.
- Decision calls: a separate ledger capped at 40 in total, failing closed like
  the page budget. PROPOSED; needs the user's agreement.

## Log and replay

Each run writes JSON Lines to `data/runs/autopilot/`: time, step, who chose
it, action, reason, result, calls spent. Replay prints a saved run and is
always labelled as a replay. The live office screen is a separate, later piece
that will read this same file.

## Code

- `sanad/agents/autopilot.py`: the loop, action validation, fallback, log
- `sanad/agents/weakest.py`: weaknesses and break points
- `sanad/calc/bank.py`: break-point arithmetic
- `sanad/agents/brief.py`: a "Weakest link" section
- `sanad/cli.py`: `sanad auto "<goal>" --subject enbd`, and `--replay <run>`
- `tests/test_data_boundary.py`: `autopilot` added to the permitted model
  callers, still barred from importing the client store

Tests use `FakeModel`, so they spend nothing. They cover: approval required
before reading, refusal of an invalid action, handover to the fixed sequence,
the 8-step and 40-call limits, no brief without a challenge, and exact replay.

## Known limit

No filing on disk lets the full "gap, read, answer" loop succeed: every reading
plan proposes 0 pages. Demonstrating it needs a new filing. Emaar's must be
downloaded by hand, and may still lack the required figures.

## Later, if time allows before the freeze

1. Limits page for a fictional client, from the existing 12 rules. Code only.
2. Recorded human approval, with a written reason for any override.

## Originality

Two student reports were read for general ideas. No text, code, layout, case or
data from them is used.
