# Decision Fitness Matrix

Fill this in **per decision**, not per dataset. The people who own the decision own its evidence standard. The values in the PSPS example are illustrative for a fictional utility; replace them with your organization's policy.

## Template

| Decision | Consequential? | Evidence it needs | Max age for THIS decision | Advisory window (informational only) | If not fit, who owns it | Protected people check? |
|---|---|---|---|---|---|---|
| | yes / no | | | n/a for consequential | named role | yes / no |

## Worked example: wildfire PSPS (fictional West End Utilities; from `examples/psps/policy.json`)

| Decision | Consequential? | Evidence it needs | Max age for THIS decision | Advisory window | If not fit, who owns it | Protected people check? |
|---|---|---|---|---|---|---|
| De-energization recommendation draft | yes | live weather | 30 min | not allowed | PSPS Incident Commander | no |
| Medical-baseline customer notification draft | yes | live weather · customer file · medical-baseline program | 60 min · 24 h · 24 h | not allowed | Customer Comms Lead (protected status: Medical Baseline Coordinator) | yes |
| Situation brief for the operations room | no | live weather | 60 min | up to 4 h, marked not for action | PSPS Incident Commander | no |

## Worked example: heat advisory home care (fictional; from `examples/heat_outreach/policy.json`)

| Decision | Consequential? | Evidence it needs | Max age for THIS decision | Advisory window | If not fit, who owns it | Protected people check? |
|---|---|---|---|---|---|---|
| Cooling-dependent client welfare call list | yes | heat observations · client list · care plans | 60 min · 48 h · 7 days | not allowed | Care Coordination Lead (protected status: Clinical Supervisor) | yes |
| Daily heat brief for care staff | no | heat observations | 2 h | up to 6 h, marked not for action | Care Coordination Lead | no |

## Questions to settle with the decision owner
1. If this decision is made on evidence of exactly the max age, would you defend it after an incident?
2. What does the owner do with a refusal at 2 a.m.? If the answer is "nothing", the routing is wrong.
3. Which people does this decision affect who must never be guessed about?
