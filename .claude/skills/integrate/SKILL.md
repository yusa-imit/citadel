---
name: integrate
description: Plan a cross-repo integration (consumer adopts a foundation library) as ROADMAP items and a consumer plan.
argument-hint: <consumer> <foundation>
---

Call `kingdom-architect` (opus) with the pair. Required: what code in the consumer is replaced,
the foundation API it maps onto, parity tests, rollback. If the foundation API does not exist
yet, add the requirement to the foundation's next plan instead. Update
`citadel/docs/ROADMAP.md`; the work may then
start in the same session. One PR per repo: the foundation first, then the consumer.
