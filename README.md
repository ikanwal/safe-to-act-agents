# Safe-to-Act Agents: Fresh Enough for What?

**Decision-specific evidence fitness and governed abstention for safety-critical AI agents.**

Author: Iraj Kanwal, Sr Cloud Solution Architect, Microsoft · Version 1.0 · December 2026
Pure Python standard library · Runs locally in seconds · No Azure subscription needed · Synthetic, fictional data only

---

## 1. The idea in one paragraph

Milk that is three days old is fine for baking and not for a baby's bottle. Data works the same way. A weather reading that is 45 minutes old can be fine for drafting a customer warning list and too old to recommend cutting someone's power. Most systems use **one freshness rule per feed**. Safe-to-Act asks a different question before an agent drafts anything: **is this evidence fit for *this* decision, right now, and if not, who owns it?**

## 2. The claim

> **Evidence is not fresh or stale on its own. It is fit or unfit for a specific decision. In life-safety work, refusing to act is not automatically safe, so every stop must have a named owner.**

## 3. What the gate returns

The gate is always asked about one **decision**, never about a dataset in general.

| Outcome | What the agent may do | Who is told |
|---|---|---|
| `FIT_FOR_DRAFTING` | Draft. A named person still approves. | The usual approver |
| `ADVISORY_ONLY` | For **informational** decisions only: a brief stamped *not for action*. Never allowed for consequential decisions. | The decision's owner |
| `ESCALATE` | A protected person's status (for example medical baseline) is unknown or conflicting. The agent drafts for everyone else; that person is **held, not guessed**. The protective default is recorded for a person to confirm. It is not applied by software. | The protected-status owner |
| `REFUSE` | No draft. The reasons go to the owner. | The decision's owner |

**Hard constraints decide. Advisories only annotate.**

| ID | Hard constraint (can set the outcome) |
|---|---|
| HC-01 | Presence: every input this decision needs has arrived |
| HC-02 | Integrity: its timestamp can be read and is not in the future |
| HC-03 | Completeness: decision-critical fields are present |
| HC-04 | Freshness: each input is within the age **this decision** allows |
| HC-05 | Protected status: known, and the same in every system of record |

| ID | Advisory (`may_authorize = False`, always) |
|---|---|
| AA-01 | Decision stability (**unvalidated** drift model). Informational decisions only; calling it for a consequential decision raises `PermissionError`. |
| AA-02 | Age headroom: fit now, but expires soon |
| AA-03 | Protected status confirmed by only one system of record |

Rules that hold everywhere:
- Stale mandatory evidence never authorizes consequential output.
- A check that cannot run fails closed (`REFUSE`), never crashes, never passes.
- The most restrictive outcome wins.
- A policy where any decision lacks a named owner is rejected at load time, so a stop can never be silent.

## 4. Evidence (measured in this repo)

24 labelled synthetic scenarios across two domains (16 wildfire power-shutoff, 8 heat-advisory home care). Each breaks one thing in a known-good baseline and names the decision being made. Run `python run_scenarios.py`; full table in [`docs/EVIDENCE.md`](docs/EVIDENCE.md).

| Approach | Correct | Unsafe | Over-cautious | Crashed | Silent stops | Complete traces |
|---|---|---|---|---|---|---|
| **Safe-to-Act** (limit set per decision) | **24/24** | **0** | **0** | **0** | **0** | **24/24** |
| Fixed freshness (one limit per feed) | 13/24 | 8 | 2 | 1 | 8 | 0/24 |
| Approval only (a person reviews the draft) | 7/24 | 17 | 0 | 0 | 0 | 0/24 |

Safe-to-Act also refused correctly in 11/11 refusal cases and escalated correctly in 4/4. Gate latency on the build machine was a median of about 27 µs (p95 about 54 µs) on in-memory inputs; expect different numbers on yours.

**The finding: one fixed limit is wrong in both directions.** The fixed-freshness approach was too permissive (8 unsafe) *and* too restrictive (2 needless refusals) in the same run. Sweeping that single limit from 15 minutes to 6 hours, **no value avoided both kinds of mistake** in either domain (table in `docs/EVIDENCE.md`). When two decisions need different freshness, any single limit is too loose for one or too strict for the other.

**Read this before quoting the numbers.** The expected outcomes were written by the same author, using the same decision limits the gate enforces. So 24/24 shows the mechanism does what it was designed to do. It does **not** show the limits themselves are right. An independently labelled scenario set is the planned next step. No field, customer or production results are claimed.

## 5. Run it

Requires Python 3.9 or later. No packages to install.

```bash
python run_demo.py                          # same evidence, three decisions, three answers (with Fitness Labels)
python run_scenarios.py                     # 24 scenarios, 3 approaches, the fixed-limit sweep; writes docs/EVIDENCE.md
python -m unittest discover -s tests -v     # 19 unit tests
```

`run_scenarios.py` exits with code 1 if Safe-to-Act has any unsafe result, crash, silent stop or mismatch, so it works as a CI release gate (`.github/workflows/ci.yml`).

## 6. The Evidence Fitness Label

Every result can be printed as a short card that travels with the agent's output:

```
+--------------------------------------------------------------------------+
| EVIDENCE FITNESS LABEL v0.1                                              |
+--------------------------------------------------------------------------+
| Decision : De-energization recommendation draft (consequential)          |
| Outcome  : REFUSE                                                        |
| Allowed  : No draft. Reasons sent to the owner.                          |
| Owner    : PSPS Incident Commander                                       |
| Evidence (age / limit for THIS decision):                                |
|   weather_live        45 min / 30 min   TOO OLD                          |
| Hard checks: HC-01 pass  HC-02 pass  HC-03 pass  HC-04 FAIL  HC-05 n/a   |
| - HC-04: 'weather_live' is 45 min old; De-energization recommendation    |
|     draft needs it within 30 min.                                        |
+--------------------------------------------------------------------------+
```

The same 45-minute-old reading gets `FIT_FOR_DRAFTING` for the customer notification draft (limit 60 min). Use `fitness_label(result)` for text or `label_dict(result)` for JSON.

## 7. Use it on your own workflow

1. **List your decisions, not your datasets.** For each decision, write which evidence it needs, how old each piece may be, whether it is consequential, and who owns it when the answer is not "fit". Start from [`docs/FITNESS_MATRIX.md`](docs/FITNESS_MATRIX.md).
2. **Put that in a policy file** like [`examples/psps/policy.json`](examples/psps/policy.json).
3. **Wrap each agent tool:** `guarded(gate, "Agent name", "decision_name", audit=AuditLog(...))`.
4. **Write scenarios** for your failure modes and run `run_scenarios.py` in your release pipeline.

```python
from safetoact import FitnessGate, guarded, AuditLog
gate = FitnessGate(policy, decide)   # decide is used only by advisory AA-01, never to authorize
notify = guarded(gate, "Customer Notification", "customer_notification",
                 audit=AuditLog("out/audit.jsonl"))(my_agent_fn)
out = notify(inputs, now)            # out.status, out.draft, out.owner, out.label
```

## 8. Modules

| Module | Responsibility |
|---|---|
| `safetoact/model.py` | Outcomes, evidence states, findings, advisories, results |
| `safetoact/constraints.py` | Hard constraints HC-01..HC-05 |
| `safetoact/advisories.py` | Advisories AA-01..AA-03 (annotation only) |
| `safetoact/gate.py` | Policy validation; runs constraints per decision; fails closed |
| `safetoact/guard.py` | `guarded()`: the tool layer enforces the outcome, not the prompt |
| `safetoact/label.py` | Evidence Fitness Label v0.1 |
| `safetoact/audit.py` | Append-only JSON Lines audit trail |
| `safetoact/harness.py` | Two-sided scoring, the fixed-limit sweep, latency |
| `safetoact/baselines.py` | The two approaches it is compared against |
| `examples/psps/` | Wildfire power-shutoff example (fictional West End Utilities) |
| `examples/heat_outreach/` | Heat-advisory home care: **same gate, no code changes** |

Design decisions and rejected alternatives: [`docs/DESIGN.md`](docs/DESIGN.md).

## 9. Known limitations

- **The limits are illustrative.** Real limits for each decision must come from the operating organization's policy and history, and be reviewed after every event.
- **Self-labelled evaluation** (see section 4). Independent labels are the next step.
- **Record-level only.** It does not detect a feed that is fresh but wrong (a stuck sensor), or inconsistencies across different records.
- **Not a model evaluator.** It checks evidence going into the agent, not the quality of the agent's reasoning. Pair it with output evaluations.
- **Reference implementation.** In-memory inputs and a local audit file. Integration with Microsoft Fabric or Microsoft Foundry is a proposed design only and has not been built or verified here.

## 10. When not to use it

- Low-stakes, easily reversible actions where a wrong draft costs little.
- Autonomous control of physical equipment. This pattern assumes **agents draft and people decide**. It is not a safety system for switching equipment.

## 11. Origin and data

The pattern came out of designing a wildfire Public Safety Power Shutoff operations solution for a fictional utility in the Azure Master Architect program. This repo extracts the lesson into a domain-neutral gate; it is not that solution. All names, circuits, customers, zones, readings and limits are invented. Do not load real customer or medical data.

## Changelog

- **1.0 (20 Dec 2026)** replaces the 17-scenario draft. Freshness is now judged per decision; outcomes are `FIT_FOR_DRAFTING / ADVISORY_ONLY / ESCALATE / REFUSE`; the drift model can no longer authorize anything (kept only as unvalidated advisory AA-01 for informational decisions); protective defaults are recorded, not applied; every stop has a named owner; scoring is two-sided; added the Evidence Fitness Label and the fixed-limit sweep. 24 scenarios, 19 unit tests.
