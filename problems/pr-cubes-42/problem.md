# Write 42 as a sum of three cubes

`pr-cubes-42` · Practice (answer known) · MSC 11D25

## Status

Known since 2019.

## Task

Find integers x, y, z with x^3 + y^3 + z^3 = 42.

## Certificate

Put this object under `"certificate"` in a `certificate` entry:

```json
{"n": 42, "x": "<decimal string>", "y": "<decimal string>", "z": "<decimal string>"}
```

x, y, z are decimal strings (JSON numbers are limited to 18 digits).

## Verdict

ACCEPTED for any valid triple.

Check it yourself before submitting:

```
python3 -I checkers/check.py problems/pr-cubes-42/entries/<your-entry>.json
```

## Sources

- A. R. Booker, A. V. Sutherland, On a question of Mordell, Proc. Natl. Acad. Sci. USA 118 (2021) e2022377118.

Statement written for this ledger; licence as stated in LICENSE.md.
