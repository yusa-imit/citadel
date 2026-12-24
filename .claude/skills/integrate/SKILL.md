---
name: integrate
description: Plan a cross-repo integration (consumer adopts a foundation library) as linked Linear issues.
argument-hint: <consumer> <foundation>
---

Call `kingdom-architect` (opus) with the pair and both Linear projects. Required: what code in the
consumer is replaced, the foundation API it maps onto, parity tests, rollback. If the foundation API does
not exist yet, add it to the foundation's milestone instead. Create one issue per repo and link them (the
consumer's is blocked by the foundation's). The work may start in the same session. One PR per repo: the
foundation first, then the consumer.
