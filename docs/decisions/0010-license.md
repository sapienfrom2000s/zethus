# Decision: GPL 3.0 as the license

Date: 2026-12-29
Status: decided

## Approaches

1. **MIT.** Short. Anyone can use, change and sell the code, also in a closed
   product.
2. **Apache 2.0.** Same freedom as MIT. It also gives users permission for
   patents.
3. **AGPL 3.0.** Anyone who shares a changed copy, or runs it as an online
   service for others, must share the changed code.
4. **GPL 3.0.** Anyone who shares a copy, changed or not, must share its code
   under the same license.

## Choice

Approach 4, version 3 only. The text is in `LICENSE`.

## Why

- Anyone can use, change and sell zethus.
- Nobody can give out a closed copy of it. The people who get a copy must also
  be able to get the code.

## Cost

- A company can change zethus and run it as an online service without sharing
  the changes. Only AGPL 3.0 stops this.
- Some companies do not allow GPL code in their products.

## Licenses of our packages

All of them allow our use.

| What | License |
|---|---|
| Python packages that run with zethus | MIT, BSD, MPL 2.0 (`certifi`), PSF 2.0 (`typing_extensions`) |
| React packages in the built page | MIT |
| JetBrains Mono font | SIL Open Font License 1.1. The font keeps this license, and its text must stay next to the font file. |

Tools that we use only for development, such as pytest and Vite, are not part of
zethus.

## Not now

- **Signed commits.** Only one person pushes code today.
- **An agreement from contributors (DCO or CLA).** There are no other
  contributors today. Decide this before we accept code from other people.
  Without an agreement, we need their permission to change the license of their
  code.
- **A rule against AI training.** It is hard to enforce. GPL 3.0 also lets people
  remove extra limits like this one.
