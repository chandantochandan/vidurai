# External project integrations

This directory is internal dogfood documentation for real project onboarding. It records verified behaviour, local configuration boundaries, and friction as it happened. It is not public-product copy.

## PILOT-01: iKhalsa

The first external-project rollout was performed from Vidurai base `490d947f7f213a2d3a66e1f0100621296d9b962f`. The integration registered `ikhalsa` as an isolated Android project, created a governed Current Accepted State, and proved read-only native and portable context delivery without creating a development task.

- [Week-1 operational record](dogfood/ikhalsa-week1.md)
- [Working onboarding notes](guides/project-onboarding-working-notes.md)
- [Sanitized mapping example](examples/ikhalsa-project-mapping.md)

## PILOT-03: Ṛtavāṇī

This re-onboarding pilot reused existing governed Ṛtavāṇī records, verified
symbolic/absolute identity resolution, completed a bounded contract/state
completeness update, and validated native/portable context delivery without
creating a development task.

- [Week-1 onboarding record](dogfood/ritavaani-week1.md)
- [Sanitized mapping example](examples/ritavaani-project-mapping.md)
- [Comparative working notes](guides/project-onboarding-working-notes.md)
- [Reusable PILOT-04 packet examples](examples/ritavaani-pilot04-packets.md)

The record intentionally separates repository observation, human acceptance, and merge/push/release authorization.
