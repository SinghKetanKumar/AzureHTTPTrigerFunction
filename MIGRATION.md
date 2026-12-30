# Consumption to Standard | Release rehearsal

## 1. Inventory
Capture trigger contracts, sample payloads, response codes, connection owners, retry policies, concurrency settings, callback clients and monitoring. Record the active version. Keep production data and credentials outside source control.

## 2. Convert
Run the adapter only on the supplied HTTP and Compose examples. Review the generated dependency graph. The checks reject selected unsupported cases such as managed connectors, cycles and parameters. They are not a general Azure schema validator. Provision storage, networking, identities, access policies, connections and settings independently.

## 3. Compare
Use isolated sinks to avoid duplicate business actions. Replay identical fixtures against source and target. Compare the status, response body, processing duration and correlation identifiers. Check workflow run history for partial failures.

| Input | Expected behaviour |
| --- | --- |
| ORD-42 created | reserve command |
| ORD-42 cancelled | release command |
| Missing id or unsupported type | Reject, no output to business queues |
| Parallel outputs | Reply depends on both Compose actions |
| Malformed broker payload | Retry according to policy and inspect dead-letter handling |

## 4. Extend for a real business integration
These are design exercises for Azure integration interviews. The repository does not provision them.

- Put an API Management endpoint in front of the workflow. Validate callers, set limits and forward a correlation ID. Keep signed backend URLs out of logs.
- For one source and multiple independent destinations, publish to a Service Bus topic. Give each destination a subscription and filter. Use separate consumers when every destination needs a copy.
- To decouple audit logging, publish an event to a dedicated queue and use a child Logic App to persist it. Test downstream outages and delayed processing.
- For ordered operations use sessions keyed by order and a separate unique event ID for deduplication. Store the result atomically with the consumer's business change where possible. This demo has no durable idempotency.
- Test private networking, DNS resolution and identity permissions before changing the live endpoint.

## 5. Cut over and roll back
Route synthetic traffic first. Agree on error, latency and queue backlog thresholds with operations. Move a small share of traffic only after parity is confirmed. Keep the original workflow available for rollback. On regression restore the prior route, isolate outstanding messages, reconcile completed operations and replay only verified outstanding events. Retire the source after the agreed observation window.
