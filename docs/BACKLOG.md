# Project backlog

## BACKLOG-TRADE-001

**Review commercial-order allocation, reduction and deletion rules before enabling commercial supply in Safe Factor.**

Status **Deferred**. The owner must review and accept this item before enabling commercial orders in the new Factor workflow. [HOTFIX-003](HOTFIX-003.md) covers OrderBazar only.

- Trace Factor cancellation, FactorItem deletion, full and partial release, transfers, shared allocations and historical ownership.
- Check commercial order locks, purchases, payments, workflow stages, GIO and Packing relationships, transportation, customs, warehouse receipts and delivery.
- Agree on authorization, concurrency control, audit requirements, negative tests and rollback before activation.

## BACKLOG-SYNC-001

**Audit production and development repository divergence**

Status **Deferred**. Independent follow-up to the [HOTFIX-004 warehouse comparison](HOTFIX-004.md).

Identify production-specific application changes in `mejomba/micmod_metronic` that
have not reached `mejomba/micmod_ai` on `mejomba_dev`. Compare behavior, trace
commit provenance and identify regression risks before future integration.
No full synchronization or automatic import is authorized by this entry.
