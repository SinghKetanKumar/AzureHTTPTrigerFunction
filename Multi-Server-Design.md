# What survives when a server disappears?

**Ketankumar Singh · System design lab** | [Run the tests](./social_lab.py) · [Earlier messaging and payments design](./System-Design.md) · [Portfolio](./PORTFOLIO.md)

A phone sends a message through server A. It reconnects to B before it sees a reply. A creator publishes a photo while the feed workers are offline. Both problems require durable writes. They differ in how much delay the reader can tolerate.

These are independent WhatsApp-style and Instagram-style design proposals. All figures are illustrative.

## What I would deploy first

Start with a modular ASP.NET Core application on two or more instances behind a health-aware load balancer. Use a managed PostgreSQL primary with a standby, object storage for files and a transactional outbox for background work. Run workers independently of the API. Keep session recovery data outside the process. Split gateways, media workers and feed readers when independent scaling or fault isolation earns the extra operational cost.

| Pressure | Choice | Cost and trigger to reconsider |
|---|---|---|
| Long-lived chat connections | WebSocket gateways scaled by sockets and outbound bytes | A connection belongs to one server. Clients must reconnect and resume after failure. |
| Strict conversation order | One active writer per chat partition | A hot room is limited by one writer. Batch appends before relaxing order. |
| Many ordinary feed reads | Precompute timelines of post IDs | Write amplification and stale entries. Recheck access on every read. |
| Very large audiences | Merge high-reach authors at read time | More reads and higher tail latency. Cache recent author IDs and bound candidate counts. |
| Multi-region traffic | Route to a home region per shard, replicas elsewhere | Remote writes pay network latency. Fence the old primary before failover to prevent split brain. |

## 1 · Messaging across gateway servers

~~~mermaid
flowchart TD
 A[Phone] --> LB[Load balancer]
 B[Recipient] --> LB
 LB --> G1[Gateway A]
 LB --> G2[Gateway B]
 G1 --> W[Chat partition owner]
 G2 --> W
 W --> DB[(Log and outbox)]
 DB --> R[Relay]
 R --> K[Kafka keyed by chat]
 K --> D[Delivery workers]
 D --> P[(Device to gateway registry)]
 D --> G1
 D --> G2
~~~

**The tricky case** — The sender is connected to A, the recipient to B. A single consumer group distributes events among workers. It cannot guarantee the right gateway receives a particular event. A delivery worker resolves each device to its gateway and connection generation, then forwards over an internal stream. Stale routes expire. A disconnect removes only its own generation. The durable log repairs missed pushes.

1. Authenticate the device and check chat membership. Route by chat ID to a logical partition. Map partitions to owners using a versioned directory so adding an API server does not reshuffle the data.
2. Append the encrypted envelope, next sequence and outbox event atomically. Deduplicate on chat, sender device and client message ID. Return the original sequence on retry. Reject changed contents for the same key. Acknowledge acceptance after commit.
3. Relay events in partition order. If a relay crashes after publishing, consumers may see duplicates. Deduplicate by chat and sequence. Buffer gaps and fetch missing records. On reconnect to B, request all authorized envelopes after the last contiguous local cursor. Keep accepted, delivered and read receipts distinct.
4. During a rollout, stop routing new connections to A, drain existing sockets and stagger retries with jitter. On loss of the log quorum, retain unsent messages locally and show pending. Drop typing updates first under overload.

**Sizing exercise** — 1 million sockets at 20,000 tested sockets per gateway and 70% target utilization require 72 gateways normally. Across three equal zones, 36 per zone gives 108 total and 72 after losing one zone. This assumes uniform load. Verify connection ramp, CPU, memory and egress under a zone outage.

## 2 · Photo sharing and the home feed

Scope a chronological following feed with private accounts, photos, short videos and deletion. Exclude ads, recommendation training and live streaming.

~~~mermaid
flowchart TD
 C[Mobile client] --> L[Load balancer]
 L --> U[Upload API replicas]
 U --> Q[(Asset metadata and outbox)]
 C -->|Scoped upload| S[Private object storage]
 S --> T[Validation and transcoding]
 T --> Q
 Q --> R[Outbox relay]
 R --> F[Fan-out workers]
 F --> I[(Follower inbox IDs)]
 F --> H[(High-reach author IDs)]
 L --> V[Feed API replicas]
 V --> I
 V --> H
 V --> A[Access and post state]
 C -->|Authorized media| CDN[CDN]
 CDN --> S
~~~

### Upload and publish

- POST /uploads reserves an asset and issues a short-lived write grant for one random object path. Enforce ownership, expiry and size. Large media bypasses API servers. Keep originals private.
- Workers validate actual bytes, strip location metadata, scan, resize or transcode and moderate. Deduplicate by asset version and rendition. Track PENDING → PROCESSING → READY or REJECTED. Expire abandoned uploads.
- POST /posts with an idempotency key, asset ID and visibility checks ownership and readiness. Commit post and outbox together. Unique (author, key) prevents retries publishing twice. Store the fan-out mode with the post. GET /posts/{id} gives the author immediate confirmation while follower views catch up.
- For ordinary accounts enqueue batches of follower IDs. Store only (viewer, post, published time) with a unique viewer/post constraint. For high-reach accounts append to an author timeline. If publication mode changes, keep reading both paths through the transition and deduplicate.

### Read and revoke

GET /feed?before=cursor merges inbox IDs with recent posts from followed high-reach authors. Deduplicate, check current follow approval, blocks and deletion, then hydrate a bounded page. Sort by descending (published time, post ID). Encode both in the cursor. A late fan-out entry above the cursor appears on refresh. For personalized ranking, freeze a candidate snapshot per session to avoid reshuffling between pages.

DELETE /posts/{id} records a tombstone and emits invalidations. Reject deleted or unauthorized candidates even if Redis is stale. Private media requires scoped, short-lived delivery grants. Already issued URLs may work until expiry. Use online authorization at the edge if immediate revocation is required. Purge caches and remove renditions asynchronously.

**Why hybrid?** At 100 new posts/s × 300 followers, eager distribution costs 30,000 inbox inserts/s. A single post to 5 million followers would take 250 seconds at 20,000 spare inserts/s. For a five-second freshness budget that spare capacity covers at most 100,000 inserts across all bursts. Choose a lower dynamic threshold using queue age, active readers and measured read cost. For a small product, start with pull alone.

**Storage exercise** — At 100 uploads/s sustained and 2 MB each, originals add 17.28 TB/day before replicas and derivatives. Measure CDN hit rate and egress separately. Use lifecycle policies and orphan cleanup.

### Production checks and operational decisions

| Injected fault | Expected behavior | Metric or action |
|---|---|---|
| Gateway dies after commit | Reconnect elsewhere and reuse the same message ID | Count duplicate visible messages and cursor gaps |
| Fan-out stalls for 60 seconds | Author still sees the post. Workers resume from durable events. | Track oldest outbox age and throttle low-priority work |
| Private follower removed | Filter stale IDs before issuing media grants | Alert on unauthorized reads and audit access decisions |
| Failed transcode | No broken post reaches a feed | Retry bounded times, isolate poison jobs and inspect by asset ID |
| Replica promoted | Pause writes until previous owner is fenced | Check replication lag, loss budget and replay before resuming |

For an Azure implementation I would start with Application Gateway, ASP.NET Core replicas, Azure Database for PostgreSQL, Blob Storage, a CDN and Service Bus for independent jobs. Use Kafka when replay and independent stream consumers justify another integration. Partitioning the log and routing live connections solve different problems.

## Reproduce the failure cases locally

Download [social_lab.py](./social_lab.py) and run **python3 social_lab.py** with Python 3.10+ and no dependencies. Each test starts two loopback HTTP servers in distinct processes against a temporary SQLite database. Five tests cover 24 concurrent retries, concurrent ordering, reconnection after terminating one process, hybrid feed pagination, and unfollow or deletion filtering.

The harness uses trusted synthetic inputs, plaintext examples, manual worker draining, a three-follower threshold and a shared single-writer database. It explicitly chooses a server per request. It simulates a lost acknowledgement by ignoring a successful reply. It does not implement authentication, WebSockets, broker delivery, media processing, automatic load balancing or database failover. Do not expose it publicly as a service.

[Publisher and subscriber pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/publisher-subscriber) · [Sharding](https://learn.microsoft.com/en-us/azure/architecture/patterns/sharding)
