# iKhalsa week 1 — PILOT-01 operational record

Status: onboarding complete; no iKhalsa implementation task created.

## A. Before integration

- iKhalsa was a separate Git checkout on `main` at `965ebedf1ac187ade73c3fd211d9d01f1220f1e4`.
- Its canonical remote was verified as `git@github.com:chandantochandan/iKhalsa.git`.
- Vidurai already had a minimal active `ikhalsa` project contract, but it contained only identity, mission, and frozen-decision fields. No governed iKhalsa Current Accepted State or approved task existed.
- The prior workflow required an agent to rediscover repository identity, Android architecture, content rules, authority boundaries, and current-task status manually.

## B. Discovery

- Canonical root: `/Users/chandan/Developer/iKhalsa`.
- Canonical Vidurai identity: `ikhalsa`; verified aliases: `iKhalsa` and the canonical absolute root.
- Android package and namespace: `org.ikhalsa.reader`.
- Repository evidence: Kotlin/Gradle Android project with Jetpack Compose, Navigation Compose, Room, DataStore, Kotlin serialization, bundled JSON assets, and AndroidX Media3.
- The observed HEAD is a versionCode 9 release-candidate snapshot. This is repository evidence only; it is not founder acceptance, release authority, or Play Console evidence.

Conflict encountered: the accepted MCP baseline resolved the canonical scope for agent capsules but `get_project_operating_contract` did not resolve a registered absolute-path alias. The gateway now resolves the scope before contract lookup and has a focused regression test.

## C. Project mapping

- Superseded the minimal iKhalsa Project Operating Contract with version 2, grounded in the repository and the supplied founder policy.
- Promoted Current Accepted State version 1. It explicitly distinguishes founder-approved operating policy from repository-observed implementation and release state.
- Recorded project isolation from Ritavaani: no shared repositories, package IDs, assets, scripture corpora, signing/release state, or Play Console state.
- Reused existing generic role contracts with least privilege: executor, reviewer, and research/narrative roles receive the existing relevant sections rather than a model-specific architecture.

## D. Agent connection

- Native validation used three temporary Codex-compatible client identities: executor, reviewer, and portable research.
- Each identity had only `read-only` permission. No report-work, report-review, memory-mutation, evidence-mutation, or admin permission was granted.
- Temporary credentials and permission/audit files were kept under a temporary local validation directory; they were not added to Vidurai's normal client configuration or exported.
- Existing governed data lives locally under the Vidurai home. The export contains no token, credential, raw terminal log, or private log payload.

## E. Context delivery

- Each role received a full first baseline with the iKhalsa contract, role-relevant constraints, Current Accepted State, and `no_approved_task`.
- Executor acknowledgement followed by the same baseline produced an unchanged delta: unchanged contract sections were omitted and no task was invented.
- The portable research capsule was written through the normal `agent-context export` composition path to `~/Downloads/vidurai-ikhalsa-research-narrative-context.md`.

## F. Friction

| Step | Why required | Manual action | Cause | Automatable | Suggested improvement |
| --- | --- | --- | --- | --- | --- |
| Repository identity capture | Prevent cross-project mapping | Inspect Git root, remote, branch, HEAD, package ID | No project init discovery flow | Yes | `vidurai init` Git/manifest discovery with reviewable proposal |
| Contract enrichment | Keep project truth explicit | Author the verified contract fields | Initial contract was intentionally minimal | Partly | Scaffold contract from detected stack and request confirmation only for authority/content fields |
| Current Accepted State | Keep observations distinct from acceptance | Curate status wording | Repository history cannot prove founder acceptance | Partly | State template with evidence/acceptance separation |
| Absolute-path contract read | Native client uses checkout path | Patch gateway and add test | Contract endpoint skipped registered-alias resolution | Yes | Ship alias resolution uniformly in all project-scoped endpoints |
| Portable handoff | Fresh web agent needs bounded context | Invoke export | No one-command project onboarding command | Yes | `vidurai init --export-role research_narrative` |

## G. Time / effort

Measured integration actions:

- 5 manual project-mapping decisions: repository identity review, canonical identity choice, operating-contract curation, Current Accepted State curation, and supplied human-acceptance transcription.
- 15 governed Vidurai actions: contract supersession, two alias registrations, state promotion, acceptance handoff plus evidence, two contract-resolution reads, state/task/assignment reads, three role-context reads, baseline acknowledgement, delta read, and portable export.
- 6 tracked Vidurai files changed by this rollout: one gateway fix, one focused test, and four documentation files.
- 0 persistent client-configuration files changed; temporary read-only test configuration was outside the normal Vidurai home.
- No reliable elapsed-time measurement was captured, so no duration or token-saving claim is made.

## H. Security / privacy

- Vidurai governed state remains local in the existing Vidurai home.
- The three validation clients had read-only scope only.
- The portable Markdown capsule excludes raw private logs and secrets by design; it provides bounded project context.
- iKhalsa signing material and Play Console state were neither read nor changed.

## I. Issues / limitations

- The direct contract-read alias bug described above was observed and fixed in this branch.
- A local optional gist-extraction warning appeared because no OpenAI dependency/API key was configured. It did not affect governed contract, state, task, MCP, baseline/delta, or Markdown-export validation.
- The repository alone does not establish founder acceptance of the observed implementation or release candidate; the Current Accepted State preserves that boundary.

## J. Next

The first real iKhalsa development task still requires explicit founder approval. `current_task` is intentionally `no_approved_task`.

---

# PILOT-02 — real executor/reviewer journey

Status: reviewed as `needs_change`; founder acceptance pending. No application source, asset, signing, release, merge, or push change was made.

## Task onboarding

- Founder action: one explicit PILOT-02 brief approved the bounded P0.5 task. Vidurai recorded task `b6267738-77f7-43d7-a0cb-6ec95ed207a3` as approved.
- Terra client/session: `codex-terra-ikhalsa-pilot-02` / `97529d13-92ef-450e-ad0e-58e8d4fcea23`.
- Terra obtained the assignment natively from Vidurai. First delivery was a full baseline; no manual project-context supplement was provided.
- A necessary resume after acknowledgement delivered a delta. No generic project explanation was copied to the executor.

## Executor experience and evidence

- Repository areas applicable from source/test evidence: catalogue/navigation, Paath reading and bundled/offline JSON content, favourites/progress persistence, reminders/startup receivers, Hukamnama, and Kirtan configuration/playback.
- Static flow audit recorded those areas as present in repository/test evidence. It does not claim device/JVM runtime execution.
- Isolation/content audit passed: package/application ID is `org.ikhalsa.reader`; no Ritavaani reference was found in tracked source/configuration; 12 JSON assets parsed; 10 Paath assets had unique IDs and per-asset line IDs; no blank Gurmukhi line was found; sacred assets were unchanged in Git.
- The only broad build checkpoint, `./gradlew :app:assembleDebug`, was blocked before Gradle started because no Java Runtime/JDK was available in the shell. This is an environment blocker, not a repository code defect.
- No concrete application defect was found within the evidence available. No code was changed, so no commit was created.

## Handoff and review

- Work Completion Capsule: `bb1e8119-5156-4d4c-b1ca-5f7b21eb3c7b`.
- Reviewer Capsule: `4ad3c6ab-21b9-4f92-b5fc-2e443c05a8a3`.
- Sol client/session: `codex-sol-ikhalsa-pilot-02` / `83ed2b5f-63cd-47a7-9061-88d64ddb5715`.
- Sol retrieved the reviewer capsule natively. Founder manually transported no context between executor and reviewer.
- Review report `137b2200-0fa4-4e32-b2e5-b27a03b168d1` returned `needs_change`: isolation, content-boundary, static flow evidence, no-change scope, and capsule separation were sufficient; build/JVM-focused/final validation remain blocked by the missing JDK.
- The founder packet is handoff `96265fec-7670-464a-977e-ae87522a8d06`. It is sufficient to decide whether to provision/configure a compatible JDK and resume validation; it does not request release authorization.

## DRAG

- Actual task health: `needs_attention`, scope adherence `within_recorded_scope`, current risks `data_integrity` and `release_gate`.
- One low-severity `context_repetition` advisory was produced. It is a false positive for this journey: the second executor retrieval was an acknowledged baseline/delta resume, not a request for a second full context. The detector currently keys on the stable baseline without recognizing delta delivery.
- No findings were seeded. No repeated full validation, redundant review, scope expansion, architecture reopening, excessive handoff, approval loop, or capability drift was observed.

## Friction and metrics

| Friction | Cause | Workaround | Future automation candidate |
| --- | --- | --- | --- |
| Build cannot start | No JDK available to the shell | Stop after one evidenced broad checkpoint; do not install toolchains without authority | Preflight `vidurai init` toolchain check with a non-mutating remediation report |
| Delta flagged as repetition | DRAG uses baseline identity even when delivery is delta | Record it as false positive; do not re-request context | Include delivery mode in context-repetition detection |
| Static evidence cannot replace runtime validation | JDK blocker prevents Gradle/JUnit execution | State the boundary in completion/review rather than overclaiming | Surface an acceptance-progress blocker automatically |
| Executor session remains `awaiting_review` after Sol completed review | Current review transition completes the reviewer session but has no distinct executor/founder-pending state | Record the actual lifecycle state and retain founder handoff as the source of truth | Add an explicit `awaiting_founder_acceptance` transition after review submission |

Measured values: 1 founder approval action; 2 temporary agent client profiles; 4 temporary least-privilege grants; 1 full executor context delivery; 1 delta resume; 1 false-positive context-repetition event; 3 handoffs; 3 validation evidence records (2 static pass, 1 build blocked); 1 review; 2 unresolved decisions (JDK availability and founder/content acceptance boundary). No token/time saving was estimated.

---

# PILOT-02 — JDK unblock and final revalidation

Status: all eight acceptance criteria are review-verified. Human acceptance, content/authenticity acceptance, and release authorization remain separate and pending.

## Toolchain resolution

- Initial Gradle failure was caused by `JAVA_HOME` being unset and the shell resolving `/usr/bin/java` without a usable Java Runtime.
- An existing compatible runtime was then found at Android Studio's bundled JBR: `/Applications/Android Studio.app/Contents/jbr/Contents/Home`.
- Runtime used: OpenJDK `21.0.10` (Android Studio JBR). The project remains configured for Gradle 8.11.1, AGP 8.10.0, and Java 17 source/target/JVM bytecode.
- No JDK was installed. No global machine setting, Gradle project setting, or iKhalsa source file was changed. The only configuration was task-shell `JAVA_HOME` and `PATH`.
- A sandbox-only permission issue initially prevented access to the existing Gradle wrapper lock in `~/.gradle`; the approved rerun used the same local cache and did not download or install tooling.

## Existing task/session resume

- The existing Terra session resumed natively as a delta with the same acknowledged baseline; no full baseline or founder re-explanation was added.
- The session retained the previously observed `awaiting_review` lifecycle state. This remains a Vidurai lifecycle-model limitation, not an iKhalsa blocker.

## Final validation

- `./gradlew :app:assembleDebug`: passed using Android Studio JBR.
- `./gradlew :app:testDebugUnitTest --rerun-tasks`: passed; 26 Gradle tasks executed, producing an actual JVM test result rather than relying on up-to-date status.
- Kotlin compilation emitted three deprecation warnings (two `Icons.Filled.ArrowBack` uses and `LocalLifecycleOwner`); no concrete correctness or release-candidate defect was exposed, so no application change was made.
- Final Git evidence confirms no changed files and no sacred-content asset modification.

## Updated completion and review

- Updated Work Completion Capsule: `0f3fb872-25cd-48c5-ab1f-3d020d95e056`.
- Updated Reviewer Capsule: `c5290e93-2739-4f8f-9604-a3ef30632c39`.
- Sol resumed natively with delta delivery and returned `pass` in report `9fd58dbc-5d88-4100-a705-0f6ab68b8ad0`.
- Updated founder packet: `7fa2f12f-f8c7-4187-b88c-5a74f2f6dd81`. It contains the successful build/test evidence, no-code-change result, content boundary, and pending human acceptance; it does not authorize release.

## DRAG and additional metrics

- Task health remains `needs_attention` solely because three low-severity `context_repetition` advisories remain unresolved.
- Two additional advisories occurred during the necessary JBR-unblock delta resume. They are the known pilot defect: DRAG treats an acknowledged unchanged baseline as repetition even when delivery is delta. No iKhalsa validation was delayed to change Vidurai.
- Additional measured actions: 1 runtime discovery, 1 task-shell configuration, 1 native executor delta resume, 2 Gradle invocations, 3 governed evidence links, 1 updated completion, 1 updated Sol review, and 1 updated founder packet. No installation was required.
- Future `vidurai init` candidate: discover Android Studio JBR, validate Gradle compatibility, and offer a shell-only launch command before reporting Java as missing.

---

# PILOT-FIX-01 — real-pilot resolution

- Original false positive: three low-severity `context_repetition` advisories
  treated Terra's acknowledged-baseline resumes as stable-context resends.
- Root cause: DRAG keyed the advisory on the repeated baseline hash and did not
  preserve the delivery mode. An unchanged or legitimate delta therefore looked
  like a duplicate full context.
- Fix: delivery now records full versus delta semantics. A same-session
  acknowledged delta, including an unchanged delta, is not context repetition.
  A duplicate full delivery remains detectable unless there is a recorded stale
  refresh, role change, or explicit resend reason.
- Lifecycle defect: a completed Sol review only completed Sol's session, leaving
  Terra at `awaiting_review` even when a human decision was the next authority.
- Fix: pass moves the executor to `awaiting_human_decision`; `needs_change`
  returns it to `change_required`; fail blocks it. Review completion and human
  acceptance remain separate governed facts.
- Replay result for task `b6267738-77f7-43d7-a0cb-6ec95ed207a3`: the three
  historical findings are retained and resolved through the governed
  dismissal path as false positives. No active `context_repetition` advisory
  remains; all eight criteria remain review-verified.
- Founder decision recorded after that replay: `ACCEPT WITH FOLLOW-UP`. This is
  human acceptance only; it does not authorise merge, push, release, or any
  content-authenticity expansion.
- JBR discovery remains a future onboarding automation candidate: inspect
  Android Studio bundled JBR/JDK, `JAVA_HOME` compatibility, and the project
  Gradle Java requirement before declaring Java unavailable. No `vidurai init`
  automation is implemented here.
