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
