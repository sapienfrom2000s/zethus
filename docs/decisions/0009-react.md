# Decision: React with TypeScript for the front end

Date: 2026-12-28
Status: decided

## Approaches

1. **HTML pages made by the Python server.** No Node and no build step.
2. **React with TypeScript and Vite.** React builds the screens from small
   parts that we can use again. TypeScript is JavaScript with type checks. Vite
   runs the front end during development and builds the final files.
3. **Next.js.** React with its own server.

## Choice

Approach 2. The code is in `web/`.

## Why

- The front end will grow: settings, chat, and data for many companies. That is
  hard to keep clean with HTML pages from Python.
- Next.js helps mostly with public pages, and normally needs a second server.
  Zethus is a private dashboard.
- React has the most ready components and the most users.

## Styles

Each component has its own CSS file next to it, for example `Header.tsx` and
`Header.module.css`. These styles apply only to that component (CSS Modules).
Colours, font and spacing are shared, and stay in `src/index.css`.

We do not use Tailwind or shadcn/ui, because we want full control of the styles.

## Cost

We need Node, a build step, and separate checks for the TypeScript code.
