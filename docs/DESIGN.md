# Design rationale (v1.0)

## Problem
The usual safeguard for agents in emergency operations is "a person approves the output". Reviewers approve what they see. When the evidence behind a clean draft is stale, missing or contradictory, the draft still looks complete.

## Decisions

### D1. Ask about a decision, not a dataset
**Chosen:** every evaluation names the decision being made. Each decision declares the evidence it needs and how old each piece may be.
**Rejected:** one freshness limit per feed. In the scenarios it was too permissive and too restrictive in the same run, and a sweep from 15 minutes to 6 hours found no single limit that avoided both.
**Trade-off:** someone must own a limit per decision. That is the point: the people who own the decision own its evidence standard.

### D2. Stale evidence never authorizes consequential output
**Chosen:** consequential decisions get `FIT_FOR_DRAFTING` or nothing. The policy loader rejects an advisory age window on a consequential decision.
**Rejected:** the earlier drift-materiality test as an authorizer ("stale, but it could not have changed the call, so proceed"). A drift rate is a judgment call. Letting it authorize action moves a life-safety decision onto an unvalidated model.
**Kept:** the drift probe as advisory AA-01, marked unvalidated, for informational briefs only. Calling it for a consequential decision raises `PermissionError`.

### D3. Graded abstention: `ADVISORY_ONLY`
**Chosen:** an informational decision with evidence too old to draft from, but not too old to be useful, gets a brief stamped *not for action*.
**Rejected:** refusing everything stale. An operations room with no picture at all is not safer; people improvise from worse sources.

### D4. Protected people: escalate, record the protective default, do not apply it
**Chosen:** unknown or conflicting status for a protected field gives `ESCALATE` to a named role. The agent drafts for everyone else; that person is held as pending. The protective value is recorded for the owner to confirm.
**Rejected:** (a) unknown read as "no"; (b) last-write-wins between systems; (c) software silently applying the protective value, which hides the data problem and moves a judgment into code; (d) refusing the whole list, which stops everyone else's warning because of one record.

### D5. No silent stops
**Chosen:** every decision names an owner (`route_to`); a policy without one is rejected at load time. Every non-fit result carries reasons and an owner.
**Rejected:** a bare refusal. In an incident, an unexplained "no" looks like an outage and people route around it.

### D6. Hard constraints decide; advisories annotate
Only HC-01..HC-05 can set the outcome. Advisories have `may_authorize = False`, and an advisory that errors is dropped, never turned into an outcome.

### D7. Fail closed
Any exception inside a hard constraint becomes a `REFUSE` finding with the reason. The fixed-freshness baseline crashed on a corrupt timestamp.

### D8. Score both directions
The harness scores **unsafe** (less restrictive than expected) and **over-cautious** (more restrictive than expected) separately, plus silent stops and trace completeness. The release gate requires zero unsafe, zero crashes, zero silent stops.

### D9. Enforce in the tool layer
`guarded()` wraps the agent's tool function, so the model cannot talk its way past an outcome.

## Order of outcomes
`REFUSE` > `ESCALATE` > `ADVISORY_ONLY` > `FIT_FOR_DRAFTING`. The most restrictive finding wins (scenario PSPS-16).

## Extending
- New domain: a policy JSON, a `decide()` function (used only by AA-01) and scenarios. No gate changes (see `examples/heat_outreach`).
- New hard constraint: a function returning `Finding`s with an outcome floor and a plain-language reason, called from `FitnessGate.evaluate`.
