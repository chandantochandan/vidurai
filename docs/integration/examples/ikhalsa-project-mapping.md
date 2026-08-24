# iKhalsa mapping example (sanitized)

This conceptual example reflects the real PILOT-01 structure, with local paths and client credentials removed.

```text
Project Identity
  canonical scope: ikhalsa
  display name: iKhalsa
  repository: <local iKhalsa checkout>
  application ID: org.ikhalsa.reader

  -> Project Operating Contract v2
     mission: Sikh scripture / Paath Android project
     architecture: Kotlin, Compose, Room, DataStore, bundled JSON, Media3
     content rule: never silently make generated sacred text canonical
     isolation: separate from Ritavaani repositories, assets, release state
     authority: founder controls scope, content acceptance, merge, push, release

  -> Current Accepted State v1
     product mission: confirmed
     repository implementation: observed, not treated as founder acceptance
     release snapshot: observed, not release-authorised
     next approved task: null

  -> Agent Capabilities
     implementation_executor: approved-scope implementation and focused tests
     senior_engineering_reviewer: evidence-led review and acceptance recommendation
     research_narrative: research and content/context analysis without code mutation

  -> Client Connection
     read-only native client resolves scope or registered checkout alias
     full baseline first; unchanged resume delivers delta

  -> Context Capsule
     role-relevant contract + Current Accepted State + no_approved_task
     portable research Markdown has no secret or raw-log payload

  -> Current Task
     no_approved_task
```

The mapping does not create authority. It carries explicit founder decisions and labels remaining matters as unresolved.

## Approved-task execution example

```text
Founder-approved task
  -> native executor assignment (full baseline)
  -> focused repository evidence + one broad build checkpoint
  -> evidence-backed blocked completion when JDK is unavailable
  -> native reviewer capsule and needs_change review
  -> founder packet: provision/configure JDK, then rerun validation
```

The example deliberately does not turn a static audit into a runtime pass and does not imply release authorization.
