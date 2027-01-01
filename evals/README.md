# Evals

An eval checks if Zethus finds the real cause of an alert.

![What happens when we run one eval](../docs/images/eval-run.svg)

Each JSON file in this folder is one case. A case is a real problem that we
made on the cluster, so we know its cause.

| Part of the file | What it is |
|---|---|
| `alert`, `service_context`, `logs` | what Zethus gets at the start |
| `mcp_tools` | the list of Kubernetes tools that the LLM can call |
| `tool_results` | the saved answers of the tools |
| `real_cause` | the correct answer. Zethus never sees it |

## Run

Set `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODEL`, then:

```bash
just eval
```

Each case runs 5 times. This is about 20 LLM calls for one case, and the
provider can charge for them.

It fails if a case has less than 4 right answers. GitHub runs it every day at
about 9:00 in India, and the Actions tab shows the scores. It needs the
repository secret `LLM_API_KEY`.
