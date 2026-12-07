# The sample shop

This is a made-up online shop. It has the same shape as a real system of medium
size. The machine copy is `graph.json`. This file is the same content in words.

An SLO is the target a service must meet.

## Services

| Service | Owner | What it does | Calls | Is called by | SLO |
|---|---|---|---|---|---|
| `web-frontend` | store-team | Shows the shop pages on the customer's device | `web-bff` | Nobody (the customer's device calls it) | 99% of pages load in under 2 seconds |
| `web-bff` | store-team | Takes all requests from the pages and calls the other services | `auth-service`, `catalog-service`, `search-service`, `cart-service`, `checkout-service` | `web-frontend` | 99.9% of requests succeed in under 800 ms |
| `auth-service` | identity-team | Checks who the customer is | `postgres-users`, `redis-sessions` | `web-bff` | 99.9% of requests succeed in under 200 ms |
| `catalog-service` | store-team | Holds the products | `postgres-catalog`, `redis-cache`, `pricing-service`, `kafka` | `web-bff`, `search-service`, `pricing-service` | 99.9% of requests succeed in under 300 ms |
| `pricing-service` | store-team | Holds the prices and the price rules | `postgres-pricing`, `redis-cache`, `catalog-service` | `catalog-service`, `checkout-service` | Not set yet. This is the newest service. |
| `search-service` | store-team | Answers the search box | `elasticsearch`, `catalog-service`, `kafka` | `web-bff` | 99% of searches answer in under 500 ms |
| `cart-service` | store-team | Remembers the cart | `postgres-cart`, `redis-cart` | `web-bff`, `checkout-service` | 99.9% of requests succeed in under 200 ms |
| `checkout-service` | store-team | Runs the buy step | `cart-service`, `pricing-service`, `inventory-service`, `payments-service`, `order-service` | `web-bff` | 99.5% of payment attempts finish in under 5 seconds |
| `payments-service` | payments-team | Takes the money | `postgres-payments`, `fraud-service`, `kafka`, `payment-provider` | `checkout-service`, `order-service` | 99.9% of payment attempts get an answer in under 3 seconds |
| `fraud-service` | payments-team | Checks if a payment looks like fraud | `postgres-fraud`, `kafka` | `payments-service` | 99.9% of checks answer in under 500 ms |
| `inventory-service` | supply-team | Counts the stock | `postgres-inventory`, `order-service`, `kafka` | `checkout-service`, `order-service` | 99.9% of requests succeed in under 300 ms |
| `order-service` | supply-team | Creates the order after the payment | `postgres-orders`, `inventory-service`, `payments-service`, `kafka` | `checkout-service`, `inventory-service` | 99.9% of requests succeed in under 1 second |
| `notifications-service` | store-team | Sends the emails | `kafka`, `email-provider` | Nobody (it reads messages from `kafka`) | 99% of emails are sent within 5 minutes of the order |

## Who calls whom

```
web-frontend -> web-bff
web-bff -> auth-service, catalog-service, search-service, cart-service, checkout-service
catalog-service <-> pricing-service (each calls the other)
checkout-service -> cart-service, pricing-service, inventory-service, payments-service, order-service
payments-service -> fraud-service, payment-provider
order-service <-> inventory-service (each calls the other)
```

## Infrastructure

The platform team runs all of it. Each piece runs on more than one server, so
one dead server causes no loss of data.

| Kind | What it is | Pieces | Number |
|---|---|---|---|
| Database | Holds data on disk | `postgres-users`, `postgres-catalog`, `postgres-pricing`, `postgres-cart`, `postgres-payments`, `postgres-fraud`, `postgres-inventory`, `postgres-orders` | 8 |
| Cache | A small and very fast store | `redis-sessions`, `redis-cache`, `redis-cart` | 3 |
| Message queue | A service writes a message, other services read it later | `kafka` | 1 |
| Search index | A copy of the product data, arranged for fast word search | `elasticsearch` | 1 |

Rules for the infrastructure:

- Each database belongs to one service only. No other service reads it.
- `redis-cache` is shared by `catalog-service` and `pricing-service`.
- Every database and `elasticsearch` keep a copy of the data on disk.
  `redis-sessions` does not. If it restarts, all customers log in again.
- `postgres-cart` holds the carts. `redis-cart` holds only a fast copy of them.

## Outside services

These are run by other companies.

| Name | What it does |
|---|---|
| `payment-provider` | Moves the money from the customer to the shop |
| `email-provider` | Delivers the email |

## Messages on `kafka`

| Message | Who writes it | Who reads it |
|---|---|---|
| "product changed" | `catalog-service` | `search-service` |
| "payment completed" | `payments-service` | `fraud-service`, `notifications-service` |
| "order created" | `order-service` | `notifications-service` |

## Cases for testing the agent

| Case | Where it is |
|---|---|
| The cause is a service that the alerting service calls directly | `checkout-service` alerts, `payments-service` is the cause |
| One shared piece fails and many services alert together | `kafka`, `redis-cache` |
| The cause is two steps away | `web-bff` -> `checkout-service` -> `payments-service` |
| The cause is in a service of another team | `checkout-service` (store-team) -> `payments-service` (payments-team) |
| The cause is outside the shop | `payment-provider` |
| The effect shows up later, through the message queue | `order-service` -> `kafka` -> `notifications-service` |
| Two services call each other | `catalog-service` <-> `pricing-service`, `order-service` <-> `inventory-service` |
| A service with no notes from the team | `pricing-service` |
