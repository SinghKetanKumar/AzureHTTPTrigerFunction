<img align="right" width="120" alt="Ketankumar Singh" src="https://github.com/SinghKetanKumar.png?size=240">

# Ketankumar Singh | .NET & Azure Integration

**Available immediately for Technical Lead and Senior Software Engineer roles** · [Contact me on LinkedIn](https://www.linkedin.com/in/ketankumar-singh-aa731a156/)

**[WhatsApp-style chat and Instagram-style feeds](./Multi-Server-Design.md)** · [Run five two-server tests](./social_lab.py)

[Explore two system designs](./System-Design.md) · [Download the interactive portfolio](./Engineering-Casebook.html?raw=true)

What happens if a payment succeeds but the response gets lost? What if a phone receives message 43 before 42? The design studies walk through both failures, capacity estimates and recovery tests. Download the HTML file and open it locally to try five workflow demos with synthetic data.

**Senior .NET engineer · Former Assistant Manager, Motilal Oswal · Mumbai**

I turn business workflows into APIs, message contracts and operational decisions. My production experience includes financial CRM services, government identity workflows and insurance integrations. At Motilal Oswal I reduced advisor dashboard load time from five minutes to 90 seconds by tuning SQL queries.

The projects below are independent engineering labs with synthetic data. Start with a business problem and follow the implementation through to its failure path.

## Architecture review · 5 projects, 8 scenarios

| Business problem | Implementation | Decision to review |
|---|---|---|
| Partners need fast, authorised regional shipping options | [APIM catalogue gateway](https://github.com/SinghKetanKumar/azure-apim-catalog-gateway) | Validate audience and role before cache lookup. Separate regions and tokens, then compare gateway and backend latency |
| Checkout times out after a successful charge | [Transactional outbox recovery](https://github.com/SinghKetanKumar/transactional-outbox-recovery) | Replay with a stable provider key and compensate once if inventory is unavailable |
| One source must reach several dispatch systems | [Service Bus router](https://github.com/SinghKetanKumar/azure-service-bus-dispatch-router) | Filter per destination, order per session and deduplicate per consumer |
| A courier is falling behind during rollout | [Capacity model and recovery runbook](https://github.com/SinghKetanKumar/azure-service-bus-dispatch-router/blob/main/OPERATIONS.md) | Compare arrival and completion rates before scaling. Respect the partner ceiling |
| An XML caller cannot wait ten minutes for logging | [APIM and asynchronous Logic Apps](https://github.com/SinghKetanKumar/azure-apim-logic-apps-async-audit) | Acknowledge acceptance separately from completion and reconcile failed writes |
| A partner requires a rotating credential | [Identity, scopes and failure paths](https://github.com/SinghKetanKumar/azure-apim-logic-apps-async-audit/blob/main/ORCHESTRATION.md) | Isolate the secret, restrict destinations and return a safe correlation ID |
| An ERP needs a different order structure | [XSLT mapping](https://github.com/SinghKetanKumar/azure-apim-logic-apps-async-audit/blob/main/order-map.xslt) | Validate line data before onboarding the real SAP contract |
| A team is moving from Consumption to Standard | [Workflow migration](README.md) · [Cutover checklist](MIGRATION.md) | Compare contracts, run isolated probes and preserve the previous route |

## Three decisions I would defend in a design review

**1. Choose the right acknowledgement.** For an immediate business result, bound the dependency call and return an explicit outcome. For deferred work, acknowledge only the point actually reached. When the receiver must survive a downstream outage, publish to a durable broker first. An HTTP 202 alone is not proof of completion.

**2. Keep downstream failures local.** A slow courier must not block the warehouse. Give each destination a separate subscription. Sessions order work per order ID. A durable inbox guards against retries after local commit. External side effects also need a downstream idempotency contract.

**3. Define release evidence before cutover.** Compare canonical outputs, track oldest message age and dead-letter growth, and test identity access from the target network. A green workflow run can conceal a handled dependency failure. Monitor the business result and maintain a rollback route.

## Verification

| Project | Local checks | Boundary |
|---|---:|---|
| Migration and Functions | [18](TEST-RESULTS.txt) | JavaScript business logic and workflow structure |
| Dispatch | [14](https://github.com/SinghKetanKumar/azure-service-bus-dispatch-router/blob/main/TEST-RESULTS.txt) | SDK message construction, mocked broker calls and replay |
| Operations | [9](https://github.com/SinghKetanKumar/azure-service-bus-dispatch-router/blob/main/OPERATIONS-TESTS.txt) | Runtime count selection, backlog calculations and release decisions |
| APIM and background audit | [11](https://github.com/SinghKetanKumar/azure-apim-logic-apps-async-audit/blob/main/TEST-RESULTS.txt) | XML fixture, asynchronous simulation and package checks |
| Partner lookup and transformation | [10](https://github.com/SinghKetanKumar/azure-apim-logic-apps-async-audit/blob/main/SECURITY-TESTS.txt) | Workflow structure, JSON contract and executed XSLT fixtures |
| Catalogue gateway | [10](https://github.com/SinghKetanKumar/azure-apim-catalog-gateway/blob/main/TEST-RESULTS.txt) | Python Function requests, OpenAPI validation and policy structure |
| Checkout recovery | [8](https://github.com/SinghKetanKumar/transactional-outbox-recovery/blob/main/TEST-RESULTS.txt) | Local SQLite simulation of concurrent retries, lost acknowledgements and refunds |

**80 local checks.** Live cloud execution, network reachability, SAP connectivity and production throughput require a separate sandbox rehearsal.

[LinkedIn](https://www.linkedin.com/in/ketankumar-singh-aa731a156/) · [Microsoft integration reference fork](https://github.com/SinghKetanKumar/app-templates-integration-services)
