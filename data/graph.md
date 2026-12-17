# The sample shop

This is a made-up online shop. The machine copy is `graph.json`. This file is
the same content in words.

## Services

| Service | Owner | What it does | Calls | Is called by |
|---|---|---|---|---|
| `web-frontend` | store-team | Shows the shop pages on the customer's device | `web-bff` | Nobody (the customer's device calls it) |
| `web-bff` | store-team | Takes all requests from the pages and reads and writes the data | `redis`, `postgres` | `web-frontend` |

## Who calls whom

```
web-frontend -> web-bff -> redis, postgres
```

## Infrastructure

| Kind | What it is | Pieces | Number |
|---|---|---|---|
| Database | Holds data on disk | `postgres` | 1 |
| Cache | A small and very fast store | `redis` | 1 |

Both are run by `store-team`.

- `postgres` holds all the data of the shop on disk.
- `redis` holds only fast copies. It keeps no data on disk. If it restarts,
  the copies are gone and `postgres` gets many more requests until the copies
  are built again.

## No two services share a database

`postgres` belongs to `web-bff` only. No other service reads it or writes to it.

The shop keeps this rule so that the cause of a problem is clear. When
`postgres` is slow, only one service sends requests to it. So only one service
can be the cause. `graph.json` must show every link like this, because the
agent reads the graph to find the possible causes of an alert.
