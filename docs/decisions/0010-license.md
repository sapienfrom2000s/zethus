# Decision: Apache 2.0 as the license

Date: 2026-12-29
Status: decided

## Approaches

1. **MIT.** Short. Anyone can use, change and sell the code, also in a closed
   product. They must keep our copyright line.
2. **Apache 2.0.** Same freedom as MIT. People who share the code must also keep
   the credit in our `NOTICE` file, and say which files they changed. It also
   gives users permission for patents.
3. **GPL 3.0.** Anyone who shares a copy must share its code under the same
   license.
4. **AGPL 3.0.** Like GPL 3.0. Also, anyone who runs a changed copy as an online
   service must share the changed code.

## Choice

Approach 2. The text is in `LICENSE`, and the credit is in `NOTICE`.

## Why

- We want credit when other people use zethus. With Apache 2.0, people who share
  zethus, or something made from it, must keep the credit in `NOTICE`.
- We do not need them to share their own code, so GPL and AGPL are more than we
  need.

## Cost

- A company can sell a closed product made from zethus.
- The credit is needed only when someone shares the code or a product made from
  it. Someone who only runs zethus, also as an online service, does not have to
  name us.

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
- **A rule against AI training.** It is hard to enforce, and a license with this
  rule is usually not counted as open source.
