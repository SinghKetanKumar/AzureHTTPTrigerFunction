# Azure Logic Apps migration lab
**Ketankumar Singh · Azure Integration · Independent engineering portfolio**

A sales application emits order events. Operations needs to reserve or release stock, while support needs an audit record. This lab shows two ways to model the requirement and a separate asynchronous implementation.

| Sample | Consumption source | Standard target | Result |
| --- | --- | --- | --- |
| Route an order | [Resource](order-routing.consumption.json) | [Workflow](order-routing.standard.json) | Convert created or cancelled into reserve or release |
| Prepare two outputs in parallel | [Resource](dispatch-fanout.consumption.json) | [Workflow](dispatch-fanout.standard.json) | Return the fulfilment command and an audit object after both finish |
| Decouple intake from delivery | [HTTP function](intake.function.js) | [Service Bus trigger](dispatch.function.js) | Route a command to the fulfil or release queue |

The first two samples compose data in memory. They do not change inventory or persist an audit record. The third sample sends messages and requires independent queue consumers to perform business operations.

## Run locally

Use Node.js 22. The tests and migration script need no credentials, subscription or npm packages.

```sh
node --test *.test.js
node migrate.js
```

On shells without wildcard expansion use `node --test migration.test.js intake.test.js dispatch.test.js`.

[Local test report](TEST-RESULTS.txt) · [Cutover and rollback checklist](MIGRATION.md) · [Standard project ZIP](logic-apps-standard.zip)

The source files are individual Consumption ARM resource objects. The adapter copies the workflow definition into a Stateful wrapper. It builds a fresh Standard project under `build/standard`, with one workflow.json per folder, host.json and empty connections.json. Open that folder separately in the Azure Logic Apps Standard tooling. The root host.json belongs to the separate Functions app.

### Example
Send this JSON to the generated HTTP callback of either workflow in an isolated test environment.

```json
{"id":"ORD-42","type":"created"}
```

Expected output for dispatch-fanout

```json
{"command":{"orderId":"ORD-42","action":"reserve"},"audit":{"eventType":"created","orderId":"ORD-42"}}
```

Change the event type to cancelled to get a release command. Test an invalid type and a missing ID before cutover. Keep callback URLs private.

## Asynchronous implementation

```mermaid
flowchart TD
  A[Order client] --> B[HTTP intake]
  B -->|Valid event| C[Service Bus events queue]
  B -->|Invalid input| D[HTTP 400]
  C --> E[Dispatch function]
  E -->|created| F[fulfil queue]
  E -->|cancelled| G[release queue]
```

For a live smoke test install Azure Functions Core Tools v4 and start Azurite. Create three test queues named events, fulfil and release. Use a separate test namespace and configure AzureWebJobsStorage, FUNCTIONS_WORKER_RUNTIME and ServiceBus as local app settings. Use UseDevelopmentStorage=true for local storage, node for the runtime and a test connection with send and listen rights for the broker. Never commit credentials. From the root run `npm install` then `npm start`.

```sh
curl -i http://localhost:7071/api/events -H 'Content-Type: application/json' -d '{"id":"ORD-42","type":"created"}'
```

Expect HTTP 202 for intake. Check the fulfil queue for the reserve command. Invalid events return 400. A broker message that fails validation throws and is eligible for redelivery under the queue policy. A 202 response does not prove downstream processing succeeded.

## Scope and references

18 local tests cover JavaScript logic and structural conversion. No Azure deployment, live broker test, performance benchmark or Azure workflow expression execution is claimed. This is a narrow teaching adapter for the two included definitions. For real migrations inventory identities, connectors and infrastructure separately and use the [Microsoft migration guide](https://learn.microsoft.com/en-us/azure/logic-apps/export-from-consumption-to-standard-logic-app).

The code here is a standalone portfolio exercise using synthetic events. See the separate [attributed Microsoft sample fork](https://github.com/SinghKetanKumar/app-templates-integration-services) for API Management, Service Bus and Cosmos DB infrastructure.
