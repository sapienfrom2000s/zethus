# Decision: use the Kubernetes MCP server for the Kubernetes tools

Date: 2026-12-31
Status: decided

The LLM can read only service notes and logs. It cannot see the state of the
pods or the Kubernetes events, so it often finds the error but not the cause.

MCP is a standard way for an LLM app to use tools from another program. That
program is called an MCP server.

## Approaches

1. **Our own tools.** We write the code for each Kubernetes tool in Zethus.
2. **An MCP server.** We run the
   [Kubernetes MCP server](https://github.com/containers/kubernetes-mcp-server),
   and Zethus uses its tools.

## Choice

Approach 2.

## Why

- The tools are already written, and other people maintain them.
- Zethus must work for more than Kubernetes. For another system, we can connect
  another MCP server.
- Zethus itself gets no cluster credentials. Only the MCP server has them.

## How it works

- The MCP server runs in the same cluster, as a separate deployment.
- Zethus gets the tool list from it and sends the list to the LLM. When the LLM
  picks a tool, Zethus sends the call to the MCP server.
- The LLM gets all read-only tools of the MCP server, but not `pods_log`. For
  logs it uses our own `query_logs`. Loki also has the logs of pods that are
  gone.

## What it can read

| Question | Answer |
|---|---|
| Where | The whole cluster, because the cause can be in any namespace |
| What it can do | Only read (`get`, `list`, `watch`) |
| Secrets | Not allowed |

The real control is the Kubernetes permissions (RBAC) of its account. The
`read_only` setting of the MCP server is only extra. With that setting alone, it
can still read Secrets.

## What we accept

- One more program to run.
- What the LLM reads goes to the LLM provider. This can include a password that
  someone wrote as plain text in a ConfigMap or in the settings of a pod.

## Revisit when

The LLM needs data that these tools cannot give, or the project is no longer
maintained.
