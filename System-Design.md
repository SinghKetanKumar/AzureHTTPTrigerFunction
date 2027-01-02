# Two ways a retry can go wrong

Ketankumar Singh · System design exercises · Synthetic workloads

A **constraint** limits the solution. A **tradeoff** explains what the team gives up to meet it. An **artifact** is something another engineer can inspect, test or operate, such as an API contract, diagram or recovery plan.

## 01 / Payments at 10,000 requests per second

First clarify whether the target means accepted instructions or settled transfers. Here it means sustained new instructions, excluding retries, with one currency per payment and one capture per order. A gateway timeout leaves the result unknown.

~~~mermaid
flowchart LR
 A[Azure API Management] --> B[ASP.NET Core]
 B --> C[(Payment intent and outbox)]
 C --> D[Relay]
 D --> E[Kafka by payment ID]
 E --> F[Settlement worker]
 F --> G[Provider]
 F --> H[(Journal and status)]
 G --> I[Reconciliation]
 I --> H
 H --> J[Receipt outbox]
~~~

### Contract and invariants

- POST /payments with Idempotency-Key and {orderId, amountMinor, currency, recipientId}. Derive merchant from the authenticated identity. Validate ownership, currency and positive integer amount. Persist a unique merchant/key and unique merchant/order capture intent. Compare canonical fields even if a new key arrives for the same order. Reject changed intent with 409. Concurrent inserts compete under database constraints. Return the winner's ID on matching retries.
- Commit intent and outbox together before 202 Accepted and Location /payments/{id}. GET by authorized owner reads authoritative state during settlement. Read projections can lag for reports. Redis may cache results. Cache eviction must never permit a second charge.
- For an internal transfer, lock accounts in stable order, check available funds and commit both signed entries, status and receipt event together. Enforce a unique journal per transfer, paired entries summing to zero per currency and no overdraft. An uncommitted debit disappears on crash. If commit acknowledgement is lost, query by key before proceeding.
- For external capture, reserve funds locally. Use the same provider key on each permitted attempt. Track RESERVED → SUBMITTED → CONFIRMED or DECLINED. Timeout enters UNKNOWN. Reconcile by provider reference and authenticated callbacks before resubmission. If no safe deduplication or lookup exists, freeze and escalate. Release holds only after definitive failure. Use separate, traceable refund entries for confirmed charges that require reversal. Compensation can itself fail.
- A relay may publish twice. Deduplicate event IDs transactionally with local effects. Guard status updates against stale events. Send receipts after commit. A failed notification retries independently.

### Capacity and decision record

At sustained load, 864 million requests/day × 1 KB ≈ 864 GB/day before indexes, replicas and journal rows. One minute of stalled workers adds 600,000 items. Recovery at 12,000/s with continued 10,000/s intake drains that backlog in five minutes. Kafka buffers worker stalls. The intent database still has to absorb every accepted write.

Start with a single transactional ledger boundary and benchmark hotspots. Shard by independent ledger only when measured contention requires it. Cross-shard transfers then need a clearing protocol and reconciliation. Bound intake with 429 or 503 before acceptance when storage or downstream lag exceeds budget.

**Acceptance plan** — Target p99 acceptance below 250 ms at 10k/s for 30 minutes, then burst at 20k/s for one minute. Measure both acceptance and settlement, lag, lock waits and oldest unknown payment. Kill a worker after provider capture. Replay the command 100 times. Require one provider effect, one balanced journal and zero duplicate receipts at the consumer. Reconcile mismatches before replay. Targets remain unbenchmarked.

## 02 / WhatsApp-style messaging

Scope one-to-one chat, small groups, multiple devices, attachments and offline recovery. Exclude calls. This is an independent design exercise.

~~~mermaid
sequenceDiagram
 participant A as Sender
 participant G as Gateway
 participant L as Conversation log
 participant D as Recipient device
 A->>G: Encrypted envelope and client ID
 G->>L: Check membership and append once
 L-->>G: Durable sequence
 G-->>A: Accepted
 G->>D: Deliver or send a wake-up hint
 D->>L: Sync through authorized API after cursor
 L-->>D: Missing envelopes in order
 D-->>G: Highest contiguous stored sequence
 G-->>A: Delivery receipt
~~~

### Protocol and data model

- POST /chats/{id}/messages with clientId and encrypted envelope. Reuse the same envelope on retry. Authenticate the device and validate membership at append. Commit a conversation sequence, message and dispatch event together. Unique (chat, senderDevice, clientId) returns the original sequence on retry. Reject changed content with the same ID.
- Partition by chat. One fenced writer per partition assigns order within each conversation. During failover, pause writes until a new owner is safe. Hot groups can bottleneck. Avoid a global ordering dependency.
- Store device cursors by (device, chat). GET /chats/{id}/messages?after=41&limit=100 returns authorized history. If 43 arrives before 42, buffer 43, fetch the gap, then advance to 43. Deduplicate by sequence. A read receipt requires a separate user action and policy. Push notifications contain no chat text.
- Assume 30 days of offline history. A cursor outside retention gets an explicit resync response. Recheck membership epochs for backfill and attachments. Use established end-to-end encryption implementations with device revocation. Upload encrypted media separately with short-lived scoped access. Client-side search reduces server visibility but complicates recovery.
- Persist delivery references for small groups. For large groups retain one log and pull by cursor, trading fewer writes for slower reconnects. Presence can expire during a partition. Durable history must survive gateway loss.

### Capacity and acceptance plan

Assume 10 million daily users × 40 sends/day = 400 million/day or about 4,630/s average. A 10× peak needs 46,300 appends/s. At four receiving devices per send, plan for about 185,200 deliveries/s. At 1 KB per envelope, 30 days require 12 TB raw before replication and media. With one million sockets at 20,000 per gateway, 50 gateways are a theoretical minimum. At 70% utilisation budget 72 and test regional failure separately.

Target p95 online delivery below 500 ms within a region. Simulate lost acknowledgements, reconnect storms, revoked devices and a slow group. Verify one visible message per client ID, zero unauthorized backfill and no cursor advancing across a gap. Track fan-out lag and oldest missing sequence. On overload shed typing indicators first, throttle reconnects with jitter and replay from committed cursors.

### References

[Idempotent requests](https://docs.stripe.com/api/idempotent_requests) · [Saga compensation](https://learn.microsoft.com/en-us/azure/architecture/patterns/saga) · [CQRS](https://learn.microsoft.com/en-us/azure/architecture/patterns/cqrs)
