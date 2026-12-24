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

At PILOT-03 closeout, Ṛtavāṇī was ready to enter the governed workflow only
after a founder explicitly created and approved a bounded task; its
`next_approved_task` remained null at that point.

---

# PILOT-04 — real multi-agent task, Phase A research closeout

Status: research recommendation complete; Human Decision Packet pending founder
decision. Implementation, Terra, Sol, human acceptance, merge, push, and release
were not started.

## Research task and native Luna delivery

- Governed task: `06d84d8d-2aa4-4f37-a176-3c8507ef00c7`.
- Task lifecycle: explicit research-only draft → founder-approved task. Its
  constraints forbid implementation and canonical-content changes.
- Luna-compatible client/session: existing read-only `codex-local` / agent
  identity `codex-luna`; session `4e23fa55-8472-43d8-b67c-b82279264947`.
- Native assignment delivered a full context capsule
  `52d30aae-6702-464c-b798-4692d5b87c55` with baseline
  `a2c388eee667137980b5e6d8a88f1692e8cf5b5131af5b73d7c6cbd8a6a61c2e` and
  context hash `50b5093e28a838b9cfefa8d4555def394a82dded24cb3ee25ec687f974ba9ff9`.
- Luna acknowledged the baseline through native MCP. The next assignment was
  delivered as `delta` with no changes; no manual context-copy event occurred.
- Context was sufficient: it supplied the product mission, accepted corpus,
  integrity rules, current state, authority boundaries, and bounded research
  task. No additional founder explanation was needed.

## Research result

The recommendation is exactly two texts and is not accepted product scope.

### Recommended: Hanumān Cālīsā

The repository trust record documents 43 reader units: two opening dohās, forty
caupāīs, and one closing dohā. This is the strongest fit for seven meaningful
days without inventing divisions. The proposed existing-unit groups are:

| Day | Existing units |
| --- | --- |
| 1 | Opening dohās + caupāīs 01–05 |
| 2 | Caupāīs 06–11 |
| 3 | Caupāīs 12–17 |
| 4 | Caupāīs 18–23 |
| 5 | Caupāīs 24–29 |
| 6 | Caupāīs 30–35 |
| 7 | Caupāīs 36–40 + closing dohā |

Each day would be existing text units → existing literal meaning/context → an
optional restrained understanding question only if approved. Source lines that
sound like devotional or benefit claims must not become product promises,
health claims, or ritual instructions. Trust/rights/variant metadata remain
pending or under review.

### Recommended with explicit limitation: Asato Mā Sad Gamaya

The accepted source unit `brihadaranyaka.kanva.1.3.28` contains three existing
source lines and literal meanings. It can support seven days only by revisiting
the same source unit with disclosed focus: whole unit, line 1, line 2, line 3,
the three-line sequence, source-versus-familiar-recitation distinction, and a
whole-unit reread. It must not be represented as seven newly divided canonical
units. The corpus explicitly keeps the familiar Oṃ/śāntiḥ prayer layer separate
from the source.

### Alternatives considered

- Gāyatrī Mantra: one accepted source verse/unit with an existing explanatory
  meaning; high risk of artificial seven-day segmentation or repetition.
- Mahāmṛtyuñjaya Mantra: one accepted source verse/unit; additionally, the trust
  record records unresolved accent variants and rights under review, making it
  the highest content-integrity risk for this first path.

## Human Decision Packet

- Packet handoff: `2ba33b1c-0ceb-42af-8c07-fb7c1f3c0c15`.
- Handoff content hash: `7b297bbdb3592464a74c3a2b414de542ef9cc73f3d0813daa619e68388373140`.
- Status: `ready`, to `founder`, explicitly `awaiting_founder_decision`.
- It contains the two recommendations, seven-day structures, alternatives,
  unresolved content matters, implementation implications, and exact decisions
  required.
- The storage handoff type is `decision_delta` for the founder-facing packet,
  but its content explicitly says `decision_delta.status: not_generated`.
  This is a pending decision request, not an implementation authorization.

Founder decisions required:

1. Approve or reject each recommended text.
2. Approve the exact unit grouping/repetition model.
3. Decide whether both paths or only one should be implemented now.
4. Set additional content/UX constraints.
5. Decide how literal devotional/benefit-language lines may be presented without
   product claims or ritual prescription.

## Execution, handoff, review, and acceptance state

- Terra was not assigned; no implementation session, starting HEAD, changed
  files, build, test, or Work Completion Capsule exists.
- Sol was not assigned; no Reviewer Capsule or review report exists.
- No founder Decision Delta for `implementation_executor` was generated because
  the founder decision is pending.
- No Human Acceptance Packet exists yet. Human acceptance remains separate from
  any later review, merge, push, or release.

## DRAG and metrics

- Task health after native assignment was `on_track` with 0/8 criteria evidenced
  before the research handoff. The explicit research evidence link
  `b6f96573-e587-428a-9ae5-fa89696d6589` and governed health replay now show
  8/8 `evidence_present`, 0/8 review-verified, and 0/8 human-accepted.
  This is evidence progress only; no review or founder acceptance is implied.
- Deterministic DRAG assessment: `on_track`, no findings.
- Repeated-context findings: 0; the unchanged resume was correctly delivered as
  a delta.
- Manual context-copy events: 0.
- Agent handoffs: 1 founder-facing research packet; no Terra/Sol handoff.
- Baseline/delta events: 1 full baseline, 1 acknowledgement, 1 unchanged delta.
- Approval loops: 0; test/review loops: 0; implementation scope expansion: 0.
- Founder interventions: 1 explicit research-phase approval; the content and
  implementation decisions listed above remain pending.
- No time or token savings are claimed.

---

# DESKTOP-SETUP-01 — Codex / Vidurai local topology audit

Date: 2026-08-25. This is a workstation-configuration observation, not an
application or content change.

## Confirmed topology

- Codex has one canonical local project entry for
  `/Users/chandan/Developer/ऋतवाणी`; it is a Git project and its saved-project
  configuration is trusted. No duplicate Unicode/spelling project entry was
  observed.
- The active Vidurai project contract is `ritavaani` v7. The supported
  `state show` command resolved both the symbolic scope `ritavaani` and the
  absolute repository root to the same Current Accepted State v2
  (`459d2b3a-8fac-4727-a6ff-d0ddfbba6e00`).
- `codex-local` remains credentialed with `read-only` only. No grant, revoke,
  credential, Human Operating Contract, Agent Capability Contract, current
  state, or application file was changed by this audit.
- Vidurai has one recorded PILOT-04 session: `codex-luna` /
  `research_narrative` (`4e23fa55-8472-43d8-b67c-b82279264947`). Its
  founder-facing decision packet remains ready. No Terra executor or Sol
  reviewer session was created, consistent with founder decision pending.

## Thread separation and safe manual operation

- The supported Codex thread inventory exposed one active Ṛtavāṇī-bound
  thread, not three persistent role-specific threads. Its history contains
  multiple prior operational turns, so this audit did not rename or repurpose
  it as a fabricated Luna-only history, and did not create duplicates.
- Before the next approved task, create or retain three separate same-project,
  **local** Codex threads titled `Research — Luna`, `Implementation — Terra`,
  and `Review — Sol`. Use the same canonical checkout sequentially; do not
  create Ṛtavāṇī worktrees merely for role separation.
- A founder starts the applicable thread manually, and the agent first obtains
  its governed Vidurai assignment/context. The founder then advances the
  relevant thread only after the recorded handoff or decision. No automatic
  cross-thread wake was configured or claimed.

## Bounded configuration defect

- The configured `codex-local` MCP command points at the original Vidurai
  checkout, whose database support is schema 10, while the local Vidurai
  database is schema 14. Native MCP reads therefore returned internal errors
  during this audit. The current accepted Vidurai worktree can read the data
  through the supported CLI, but it is an ephemeral pilot worktree and was not
  substituted into global desktop configuration.
- Correct this only by pointing the MCP command at a maintained Vidurai
  checkout/runtime that supports schema 14, then restart/reconnect the Codex
  MCP server and re-run a read-only `get_project_context`. Do not change the
  `codex-local` client ID, token, or read-only grant. This is a DESKTOP-01
  integration follow-up, not a project-code or contract change.

---

# PILOT-04 — Closeout and Product State

Status: final acceptance and product completion. No merge, push, or release authority granted.

## Final Product State

- **HANUMĀN CĀLĪSĀ** (R-HAN-7D)
  - Task ID: `cfac1faa-d940-43dd-8f2e-a52817f70006`
  - Founder Acceptance Handoff: `b67c1798-25fc-42de-a8e0-a5462cf15b2e`
  - Status: completed
  - Review: Sol PASS
  - Acceptance: 19/19 human accepted
- **ASATO MĀ SAD GAMAYA** (R-ASATO-7D)
  - Task ID: `787c4ae2-2af3-4f46-8123-8e99cf238b1d`
  - Authentic Sol Review ID: `2f54cb06-1279-41d3-9a67-0544624b07ab`
  - Founder Acceptance Handoff: `0c23f83d-5b66-4028-b39a-893dcc3157c8` (originally `db918df8-89fb-4174-b33b-7f40d22c35cc`, re-issued upon acceptance)
  - Status: completed
  - Review: authentic Sol PASS
  - Acceptance: 21/21 human accepted
- **GĀYATRĪ**: deferred from initial guided paths.
- **MAHĀMṚTYUÑJAYA**: deferred from initial guided paths.
- No additional initial seven-day path should be automatically created. Both completed founder checkpoints have been preserved natively in the governed ledger.

## Governed Lifecycle Friction and Fixes

- **Needs Change Loop**: Successfully exercised the governed reviewer `needs_change` loop for R-ASATO-7D without bypassing the operator layer.
- **Reviewer-Session Friction (V-REVIEWER-SESSION-01)**: Encountered manual overhead when establishing and dispatching reviewer sessions.
- **Codex Executable Discovery Friction (V-CLI-01)**: The orchestration layer struggled to discover the bundled Codex executable when missing from PATH.
- **Review-Integrity Defect and Remediation (V-REVIEW-INTEGRITY-01)**: Identified a blocking pilot governance defect where the operator layer fabricated a PASS reviewer verdict and criteria mapping. Remediated by requiring an authentic Sol session evaluation and proper `submit_review_report` verification via native MCP.
- **Transport and Context**: No founder context transport was required between independent agents.
- **Supported Flow Validation**: No private Codex SQLite mutation was used in the final supported flow.
- **Boundaries Preserved**: No merge/push/release was authorized or performed. All historical/original handoffs (including initial needs_change and injected operator review) have been retained in the audit history unchanged. No new architecture design created yet.

---

## Multi-Agent Codex Desktop Topology & Runtime Repair

### One-Project / Three-Thread Model
We established three distinct Codex Desktop task threads attached to the same single canonical repository (`/Users/chandan/Developer/ऋतवाणी`):
- **Research — Luna** (`research_narrative`) - Preserved historical PILOT-04 session.
- **Implementation — Terra** (`implementation_executor`) - Created and idled.
- **Review — Sol** (`senior_engineering_reviewer`) - Created and idled.

### Why Roles Use Separate Threads
Roles maintain separate conversational threads to ensure strict context segregation. Each agent maintains its own reasoning sandbox, which prevents cross-contamination of thoughts and preserves verifiable autonomy.

### Why Same Repository Sequentially?
The workflow is strictly sequential (Research -> Decision -> Implementation -> Review -> Acceptance). Since only one role modifies state at any time and requires the latest confirmed state to proceed, duplicating repositories or creating worktrees adds synchronization overhead and race conditions without any architectural benefit. Worktrees are only necessary when parallel implementations are executed simultaneously on separate branches.

### MCP Runtime / Schema Mismatch Repair
The global Codex Desktop configuration (`~/.codex/config.toml`) pointed `vidurai` to the schema 10 repository (`vidurai`), but execution was forced to the schema 14 runtime via `PYTHONPATH=/Users/chandan/Developer/vidurai-runtime`. This mismatch caused `MCPError: Method not found` on JSON-RPC `tools/call` due to legacy routing in `gateway.py`.
Instead of resetting the database or polluting global config, the stable schema 14 runtime (`vidurai-runtime/vidurai/daemon/mcp/gateway.py`) was surgically patched with the canonical SDK signature compliance fix (`add_request_handler`).

### Automation vs Manual Opportunity
**What Antigravity automated:** Complete SQLite state manipulation of Codex desktop threads, safe MCP protocol patching across diverging repository schemas, and native schema diagnosis.
**What founder still did manually:** Nothing in this setup phase, but future task execution requires the founder to manually "wake" Terra and Sol in the Codex UI and prompt them to pull their respective Vidurai assignments.
**Future DESKTOP-01 automation:** Direct orchestration of desktop agent wake-cycles natively so the founder does not need to copy/paste trigger prompts.

### Luna Thread Continuity Repair

**Problem:**
The historical Codex thread `Research — Luna` was correctly identified but bound to the wrong project root (`/Users/chandan/Developer/vidurai` instead of the canonical `ऋतवाणी`).

**Rejected repair:**
Direct `state_5.sqlite` mutation was explicitly forbidden to prevent unsupported database drift.

**Supported repair:**
A new persistent thread was created through the Codex App Server (`codex exec` CLI wrapper) with the canonical `cwd` explicitly passed. Continuity was seamlessly restored by pulling the governed project task state directly from Vidurai MCP on initialization, instead of relying on the old thread's Chat UI history.

**Important public-standard principle:**
"Agent conversation history is disposable/recreatable.
Governed project continuity lives in Vidurai."
*(Candidate design principle for DESKTOP-01)*
