# Project onboarding working notes — iKhalsa PILOT-01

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
