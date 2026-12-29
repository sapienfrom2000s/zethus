# Decision: FastAPI for the web server

Date: 2026-12-29
Status: decided

## Approaches

1. **No framework.** Our own code reads the request, checks the path and builds
   the response.
2. **FastAPI.** A Python library for web APIs. It runs on uvicorn, which we
   already use.

## Choice

Approach 2.

## Why

- There was only one route when we started, so our own code was enough. Now
  there are three, and login, roles and chat will add more.
- With our own code, all the path checks were in a few long functions. In
  FastAPI, each route is one small function.
- A check, such as the webhook token, is one function that runs before the
  route. Many routes can use the same check.

## Rules

- We use FastAPI only for routes, and for checks that run before a route. The
  agent loop, tools, log queries and database code do not use it.
- Routes are `async`. FastAPI runs other functions in a different thread, but
  the SQLite connection works only in the thread that opened it.
- The `/docs` page is off, because anyone who can reach the server could open
  it.

## Cost

FastAPI also installs other packages, such as Starlette and Pydantic.
