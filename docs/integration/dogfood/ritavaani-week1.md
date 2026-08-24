# Ṛtavāṇī week 1 — PILOT-03 onboarding record

Status: onboarding/mapping complete; no Ṛtavāṇī implementation task, session,
handoff, application change, merge, push, or release was created.

## A. Before onboarding

- This was not a fresh project. Vidurai already had active Project Operating
  Contract v6, Current Accepted State v1, role contracts, scope aliases, prior
  capsules, and two bounded issue notes for the `ritavaani` scope.
- The existing state carried the founder-confirmed closed-testing / Phase 0
  trust-foundation position, accepted content baseline, release boundary, and
  `next_approved_task_reference: null`.
- Unlike iKhalsa PILOT-01, the purpose was reconciliation and completeness, not
  creation of a first operating baseline. Existing valid records were reused.

## B. Identity and duplicate-state avoidance

- Canonical Vidurai scope: `ritavaani`.
- Actual Git root: `/Users/chandan/Developer/ऋतवाणी`; remote:
  `https://github.com/chandantochandan/ritavaani.git`; branch/HEAD observed:
  `master` / `ade6afb9f331f1467a6e7a2b6c6a3c9510dda2f9`.
- Repository-observed Android identity: package/namespace
  `com.ritavaani.app`; public `app_name`: `Vedarth`.
- The current native scope resolver returned `ritavaani` for both the symbolic
  scope and the absolute root. No alias was created or guessed. The historical
  absolute-path issue remains preserved in contract history and is now marked
  resolved by PILOT-FIX-01 and verified here.

## C. Contract and Current Accepted State

- Reused: Project Operating Contract v6; Current Accepted State v1; all three
  active generic role contracts; existing founder-confirmed content/release
  boundaries; existing symbolic/absolute scope mapping.
- Updated only where the role context exposed an actual completeness gap:
  Project Operating Contract v7 exposes the existing mission and
  repository-observed public/technical identity to a research context, and
  records the verified alias-issue status. Current Accepted State v2 makes the
  existing stable mission and repository-observed implementation explicit.
- State v2 labels repository observations as observations and records no
  founder-accepted implementation. It does not create content, scope, task,
  release, or founder-approval facts.
- Stable truth stays in the Project Operating Contract. Current phase, testing,
  release, milestone, unresolved authority boundaries, and next-task status
  remain first-class Current Accepted State.

## D. Content authority

- Founder-confirmed accepted content remains: Gāyatrī Mantra,
  Mahāmṛtyuñjaya Mantra, Asato Mā Sad Gamaya, and Hanumān Cālīsā.
- The contract requires canonical/source text not be creatively rewritten;
  generated sacred text cannot silently become canonical; Vedic accents,
  sandhi, and Awadhi/Sanskrit orthography must be preserved; familiar
  recitation must remain distinguishable where relevant.
- Textual authenticity and any source conflict remain research/content-authority
  matters. Repository files neither reopen accepted scripture nor establish
  founder acceptance.
- Research receives the mission, public/technical identity, accepted baseline,
  content rules, unresolved matters, and founder boundaries. Executor receives
  the architecture and implementation constraints needed for an approved task;
  reviewer receives implementation/review boundaries and relevant integrity
  constraints. No model is part of the project architecture.

## E. Native agent connection

- Existing `codex-local` read-only MCP client exposed `get_agent_context`.
- Native retrieval resolved the absolute root to `ritavaani`; executor,
  reviewer, and research capsules each reported `no_approved_task`.
- The executor baseline was acknowledged. A `get_context_delta` request with
  that baseline returned `unchanged` with no changes; an acknowledged resume
  delivered an empty delta. DRAG reported no active task and no advisory, so no
  false context-repetition finding was created.
- No client permission was added or broadened. Optional gist extraction warned
  that an OpenAI dependency/API key was unavailable; it did not affect MCP,
  contract, state, baseline/delta, export, or task status.

## F. Portable research context

- Vidurai's normal `agent-context export` path generated
  `~/Downloads/ritavaani_chatgpt_context_v2.md` for `research_narrative` with
  no task.
- It carries product identity, mission, integrity constraints, accepted content,
  Current Accepted State, release/testing boundary, founder authority, and
  `no_approved_task`; it contains no secret or raw private log.
- A fresh web agent still needs its own source research and an appropriate
  authority decision before treating any textual conclusion as canonical.

## G. Friction record

| Step | Cause | Manual work | Classification | Automation candidate |
| --- | --- | --- | --- | --- |
| Existing-state audit | This was a prior dogfood project, not a blank scope | Inspect governed records before writing | Universal for re-onboarding | Detect active contract/state and propose reuse |
| Research identity completeness | Mission/public identity existed in the project contract but was not explicit in the research-facing constraint subset | Version existing facts into the contract/state | Universal role-completeness check | Validate role capsules against a project onboarding checklist |
| Historical path issue | Contract history retained an earlier alias-resolution defect | Verify current symbolic/absolute resolution; do not duplicate aliases | Universal alias regression check | Resolve and test canonical root plus registered aliases |
| Optional gist warning | Local optional extraction dependency/API key absent | Record non-blocking warning only | Environment-specific | Preflight and label optional capability without blocking onboarding |
| Dirty application checkout | Pre-existing untracked build artifacts were present | Preserve without inspection, deletion, or attribution | Project/workspace-specific | Report baseline Git cleanliness without mutation |

## H. Comparison with iKhalsa

| Onboarding stage | iKhalsa evidence | Ṛtavāṇī evidence | Classification |
| --- | --- | --- | --- |
| Repository discovery | Separate Android checkout, identity captured | Separate Android checkout, identity captured | SAME AS IKHALSA |
| Existing state | Minimal contract; first Current Accepted State required | Contract v6 and State v1 already valid | PROJECT-SPECIFIC |
| Alias handling | Aliases registered; endpoint alias defect was fixed | Existing symbolic/absolute resolution verified; no alias added | NO LONGER REQUIRED |
| Content authority | Sacred-content boundary added to contract | Existing sacred-text boundary reused and verified | SAME AS IKHALSA |
| Native context | Read-only client, baseline, and delta validated | Existing read-only `codex-local`, baseline, and delta validated | SAME AS IKHALSA |
| Toolchain discovery | Android Studio JBR discovered during later pilot validation | Same installed JBR observed during onboarding preflight | SAME AS IKHALSA |
| Task/handoff/human acceptance | An explicitly approved PILOT-02 task later exercised the lifecycle | No approved task; lifecycle intentionally not instantiated | PROJECT-SPECIFIC |
| Research portability | Portable research capsule exported | Portable research capsule exported with public identity check | NEW REQUIREMENT |

## I. Measured onboarding actions

- New founder decisions required: 0. Existing founder-confirmed state and
  contract facts were reused; no content, scope, task, release, merge, push, or
  human acceptance decision was inferred.
- Manual Vidurai state/export actions: 3 (one contract supersession, one state
  promotion, one portable export).
- Native agent actions: 6 (executor, reviewer, and research context retrieval;
  baseline acknowledgement; delta retrieval; delta resume).
- Configuration files touched: 0. Application-code changes: 0.
- Vidurai documentation actions: 4 (this record, mapping, working notes, and
  integration index). No elapsed-time or token-saving claim is made.

## J. Next

Ṛtavāṇī is ready to enter the governed workflow only after a founder explicitly
creates and approves a bounded task. `next_approved_task` remains null.
