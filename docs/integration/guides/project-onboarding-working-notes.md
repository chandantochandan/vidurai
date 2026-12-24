# Project onboarding working notes — iKhalsa PILOT-01 and Ṛtavāṇī PILOT-03

This is a raw implementation record, not a reusable public guide.

## Accepted baseline and human decision record

- Integration baseline: `490d947f7f213a2d3a66e1f0100621296d9b962f` (DRAG-03).
- The supplied founder acceptance was recorded as Vidurai governed `decision_delta` evidence for LIVE-01 task `c03a42ab-057e-4147-bbaf-370323fbbb40` / implementation `73887633408bf8f6b798a2e341a7376f68b2b76a`, and DRAG-03 implementation `490d947f7f213a2d3a66e1f0100621296d9b962f`.
- This is human acceptance only. Merge, push, and release remain unauthorised.

## Verified iKhalsa inputs

| Item | Verified value |
| --- | --- |
| Canonical scope | `ikhalsa` |
| Display identity | iKhalsa |
| Repository | `/Users/chandan/Developer/iKhalsa` |
| Remote | `git@github.com:chandantochandan/iKhalsa.git` |
| Branch / HEAD | `main` / `965ebedf1ac187ade73c3fd211d9d01f1220f1e4` |
| Android application ID | `org.ikhalsa.reader` |

## Mapping decisions

1. Retain `ikhalsa` as the canonical scope, rather than deriving a second identity from Git remote or Android package ID.
2. Register only evidence-backed aliases: `iKhalsa` and the canonical checkout path.
3. Supersede the existing minimal project contract instead of creating a competing project identity.
4. Put content integrity and authority boundaries in project-relevant constraints so executor, reviewer, and research capsules all carry the necessary context without model-specific routing.
5. Promote a first-class Current Accepted State rather than treating repository commits as acceptance.
6. Do not create a task, session, work report, review, merge, push, or release artifact for onboarding.

## Native MCP proof

Temporary read-only Codex-compatible clients successfully:

- resolved `ikhalsa` and its absolute checkout alias to the same Project Operating Contract;
- retrieved Current Accepted State version 1;
- observed `no_approved_task` through both task read and executor assignment;
- retrieved executor, reviewer, and research context capsules;
- acknowledged an executor baseline and resumed with an unchanged delta.

The validation deliberately did not grant any mutation, report-work, report-review, or administrative permission.

## Future `vidurai init` candidates

- Detect Git identity and Android package/application ID.
- Propose, but do not silently apply, aliases and a project contract skeleton.
- Generate a state template that labels repository evidence separately from founder acceptance.
- Create role-bound read-only validation clients or run an equivalent internal check.
- Export a portable capsule after explicit user selection of role.
- Ensure every project-scoped read endpoint resolves registered aliases.
- Discover an Android Studio bundled JBR/JDK, check `JAVA_HOME` compatibility,
  and report the project Gradle Java requirement. This remains a future
  onboarding automation candidate; do not implement `vidurai init` automation
  from this note.

## PILOT-02 demonstrated workflow examples

### Approved task to executor assignment

An explicitly founder-approved task was stored with bounded scope, eight acceptance criteria, explicit exclusions, and an implementation-executor role. Terra then received it through `get_my_assignment`, not a manually assembled project prompt. The first assignment was full; an acknowledged resume was delta.

### Claim versus evidence

The executor claimed a blocked completion, not a passing build: static flow/isolation/content evidence passed, while `./gradlew :app:assembleDebug` failed before Gradle started because Java was unavailable. The completion claim listed no changed files or commit, preserved unresolved content/authenticity boundaries, and produced no claim-vs-evidence gap.

### Work Completion, Reviewer, DRAG, and founder packet

The native chain was Work Completion Capsule → Reviewer Capsule → reviewer report → founder handoff. Sol returned `needs_change` because runtime validation was blocked. DRAG recorded one low-severity context-repetition false positive: a delta resume shared the acknowledged baseline. The founder packet requests only a JDK/toolchain decision and later revalidation; it does not imply content or release approval.

---

## PILOT-03: Ṛtavāṇī re-onboarding working notes

### Verified inputs

| Item | Verified value |
| --- | --- |
| Canonical scope | `ritavaani` |
| Canonical repository | `/Users/chandan/Developer/ऋतवाणी` |
| Remote | `https://github.com/chandantochandan/ritavaani.git` |
| Branch / HEAD | `master` / `ade6afb9f331f1467a6e7a2b6c6a3c9510dda2f9` |
| Android application ID | `com.ritavaani.app` |
| Public repository-visible app name | `Vedarth` |
| Project Operating Contract | v7 |
| Current Accepted State | v2 |

### Reuse and change rules demonstrated

1. Start by reading existing first-class contract/state and role contexts; do
   not recreate a project because a new pilot begins.
2. Resolve both the symbolic scope and actual canonical root through the native
   client before registering an alias. Do not preserve spelling guesses.
3. Retain existing founder-confirmed content/release/task boundaries. Repository
   inspection can add explicitly labelled implementation observations only.
4. Supersede a contract only for an evidenced gap. PILOT-03 v7 surfaced
   existing mission/public identity to research context and recorded that the
   old absolute-path issue had been resolved by PILOT-FIX-01.
5. Use a Current Accepted State version only for operational state. PILOT-03 v2
   adds mission and labelled repository observation without asserting founder
   implementation acceptance.
6. Do not create a task, session, handoff, review, merge, push, or release for
   an onboarding-only validation.

### Comparative onboarding matrix

| Step | iKhalsa result | Ṛtavāṇī result | Universal? | Automatable? | Founder decision? | Security sensitive? | Public standard candidate? |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Repository discovery | Git/Android identity captured | Git/Android identity captured | Yes | SAFE TO AUTO-DETECT | No | No | Yes |
| Identity | Canonical `ikhalsa` retained | Canonical `ritavaani` retained | Yes | AUTO-DETECT + HUMAN CONFIRM | Yes | No | Yes |
| Aliases | Registered and tested | Existing mapping verified; none added | Yes | AUTO-DETECT + HUMAN CONFIRM | No | No | Yes |
| Project contract | Minimal contract enriched | v6 reused; v7 bounded update | Yes | AUTO-DETECT + HUMAN CONFIRM | Yes | Yes | Yes |
| Current Accepted State | v1 created | v1 reused; v2 labelled update | Yes | AUTO-DETECT + HUMAN CONFIRM | Yes | Yes | Yes |
| Agent roles | Generic least-privilege roles used | Same roles/context boundaries used | Yes | SAFE TO AUTO-DETECT | No | Yes | Yes |
| MCP client | Temporary read-only validation clients | Existing read-only `codex-local` validated | Yes | AUTO-DETECT + HUMAN CONFIRM | No | Yes | Yes |
| Baseline / delta | Full then unchanged delta | Full then unchanged delta | Yes | SAFE TO AUTO-DETECT | No | No | Yes |
| Portable export | Research Markdown generated | Research Markdown generated | Yes | AUTO-DETECT + HUMAN CONFIRM | No | No | Yes |
| JDK/toolchain discovery | Android Studio JBR later located | Same JBR observed | Yes | SAFE TO AUTO-DETECT | No | No | Yes |
| Task creation | Explicit founder PILOT-02 decision required | No approved task exists | Yes | MUST REMAIN HUMAN DECISION | Yes | Yes | Yes |
| Handoff | Native execution/review chain exercised | Not instantiated without a task | Yes | AUTO-DETECT + HUMAN CONFIRM | No | Yes | Yes |
| Human acceptance | Founder decision separate from review | Not applicable; no task | Yes | MUST REMAIN HUMAN DECISION | Yes | Yes | Yes |

### Future `vidurai init` candidates

| Candidate | Classification | Boundary |
| --- | --- | --- |
| Git root, remote, branch, HEAD discovery | SAFE TO AUTO-DETECT | Present as evidence, not acceptance |
| Android package/name and architecture inventory | SAFE TO AUTO-DETECT | Repository observation only |
| Canonical root and aliases | AUTO-DETECT + HUMAN CONFIRM | Never create duplicate aliases from spelling guesses |
| Project-contract skeleton | AUTO-DETECT + HUMAN CONFIRM | Founder/content/authority fields require confirmation |
| Current-state skeleton | AUTO-DETECT + HUMAN CONFIRM | Repository activity cannot fill acceptance/release/task fields |
| Role-contract availability / least privilege check | SAFE TO AUTO-DETECT | Do not grant permission automatically |
| MCP connection and baseline/delta check | AUTO-DETECT + HUMAN CONFIRM | Use an existing authorised client; do not expose credentials |
| Portable export | AUTO-DETECT + HUMAN CONFIRM | Role and destination remain user-selected |
| Android Studio JBR/JDK discovery | SAFE TO AUTO-DETECT | Report only; no install/global configuration |
| Task, handoff, and human acceptance | MUST REMAIN HUMAN DECISION | Explicit authority is required |

PILOT-03 does not implement `vidurai init`.

---

## Comparative real-workflow record: LIVE-01, iKhalsa PILOT-02, Ṛtavāṇī PILOT-04

| Dimension | LIVE-01 Vidurai | iKhalsa PILOT-02 | Ṛtavāṇī PILOT-04 Phase A |
| --- | --- | --- | --- |
| Agent roles | Terra executor → Sol reviewer | Terra executor → Sol reviewer | Luna-compatible research only; Terra/Sol pending |
| Founder actions | Approved task and later human decision pending | Approved task, follow-up, then acceptance | Approved research phase; content/implementation decisions pending |
| Native handoffs | Assignment, completion, reviewer capsule, review | Assignment, completion capsule, reviewer capsule, review | Native Luna assignment and founder-facing research packet |
| Portable handoffs | Work/reviewer/founder capsules | Work/reviewer/founder capsules | No manual copy; packet is governed handoff, no portable report needed yet |
| Decisions | Engineering scope and acceptance | JDK/follow-up and acceptance | Text selection, segmentation, both-path approval, content/UX constraints |
| Evidence capture | Git/test/completion/review evidence | Static/build/test/review evidence | Corpus/trust metadata and recommendation handoff evidence |
| Review | Sol review | Sol review | Not started; research is not engineering review |
| DRAG | Live health/advisories during execution | Context-repetition false positive later fixed | Full→unchanged delta produced no finding; task `on_track` |
| Acceptance | Human acceptance separate from review | Founder acceptance separate from review | Not applicable until founder decision and later implementation |
| Manual context transport | 0 | 0 | 0 |
| Setup friction | Regression/task-health lifecycle work | JDK and delta detector friction | No role-context gap; research packet evidence-type correction required |

### Universal Vidurai integration pattern emerging

1. Preserve project identity, operating contract, Current Accepted State, and
   role-specific context as separate governed records.
2. Create the narrowest explicit task and forbid unapproved downstream work.
3. Deliver the first context natively, acknowledge its baseline, and resume by
   delta rather than copying a prior report.
4. Keep recommendation, founder decision, implementation claim, reviewer result,
   and human acceptance as distinct facts.
5. Reconcile evidence to acceptance criteria; use DRAG as an observation layer,
   not as an approval authority.
6. Keep content/religious authority and repository implementation evidence
   separate, especially when the corpus itself contains devotional claims.

PILOT-04 also exposed a current lifecycle limitation: there is no dedicated
research-completion handoff type or role-scoped research report tool. The
founder packet was therefore stored through the existing governed handoff path
with explicit pending-decision fields; no implementation Decision Delta was
created.

---

## RUNTIME-01 — canonical MCP runtime alignment

- Symptom: Codex's global `vidurai` MCP server could list tools but native reads
  for active projects failed. Its configured interpreter launched the dirty
  AI-01 checkout, whose imported migration target was schema 10, while the
  canonical local database was already schema 14.
- Root cause: the global MCP configuration named a mutable development checkout
  rather than a stable accepted runtime. The database correctly refused a
  downgrade; no data defect or project-level state defect was involved.
- Temporary worktree redirection was rejected: `/private/tmp` is ephemeral and
  must not become a global client dependency. Per-project copies and duplicate
  databases were rejected for the same reason.
- Resolution: use a dedicated stable local runtime branch/check-out at the
  accepted documentation-audit head, keep the existing interpreter and
  least-privilege `codex-local` credential, and retain the one canonical
  `~/.vidurai/memory.db` data root. No database reset, recreation, or downgrade
  occurred.
- Public integration implication: a client runtime must establish schema
  compatibility with its existing local database before activation; a working
  `tools/list` response alone does not prove project reads are usable.
- Future installer/init requirement: verify runtime supported schema against
  the existing local database schema before activating MCP clients, and stop
  with a clear non-destructive incompatibility report when they differ.

---

## V-HUMAN-CONTROL-04 — canonical task identity correction

- Symptom: a task created through the human display name `Vedarth` persisted
  under a separate `Vedarth` scope while the maintained project scope is
  `ritavaani`; Human Control consequently showed blank or mismatched task
  projections.
- Resolution: task persistence and Human Control now resolve maintained display
  names and supported transliteration variants to one canonical project scope
  before reads or writes. Explicit task activation records the selected task
  as current operating state; it never launches a worker.
- Historical repair: accidental alias-scope task
  `2b756e04-8e68-412e-93ca-faea30fe9bd6` was retained as cancelled audit
  history, annotated with its canonical replacement. Canonical task
  `66e003e7-5ec1-45a5-9bdf-29a0e337e34e` remains approved and not started.
- UI implication: normal founder task flow is draft → approve → activate in
  Human Control; no JSON, UUID, or CLI task creation is needed. Activity uses
  idempotency keys for confirmed actions, and a research task defaults Context
  to the research profile unless the founder chooses another capability.
