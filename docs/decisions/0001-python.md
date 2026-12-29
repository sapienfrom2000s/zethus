# Decision: Python

Date: 2026-12-03
Status: decided

## Choice

Implementation language for the MVP: Python.

## Why

- The MVP's bottleneck is iterating on prompts, evals and fixtures. Python
  makes that loop fastest.
- The service load is a few alerts per hour. Performance is not a factor.
- Rules: plain functions, explicit JSON in/out, `make` tasks. FastAPI is the
  only Python framework, and only for the web routes. See [0010](0010-fastapi.md).

## Revisit when

The ecosystem argument for Go is real: Kubernetes tooling is Go land. If we
ever add a k8s-heavy tool, that one tool can be a small Go binary behind
the same interface. The rest stays Python.
