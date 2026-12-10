# The seven integers below 1000 not yet written as a sum of three cubes

`op-cubes-1000` · Open problem · MSC 11D25

## Status

Open for each of 114, 390, 627, 633, 732, 921 and 975.

## Task

For one target n in {114, 390, 627, 633, 732, 921, 975}, find integers x, y, z with x^3 + y^3 + z^3 = n. Each target is settled separately.

## Certificate

Put this object under `"certificate"` in a `certificate` entry:

```json
{"n": 114, "x": "<decimal string>", "y": "<decimal string>", "z": "<decimal string>"}
```

Same format as the practice problem pr-cubes-42; at most 1000 digits per integer.

## Verdict

ACCEPTED for the first valid triple for a target; later triples for the same target are VALID.

Check it yourself before submitting:

```
python3 -I checkers/check.py problems/op-cubes-1000/entries/<your-entry>.json
```

## Sources

- A. R. Booker, A. V. Sutherland, On a question of Mordell, Proc. Natl. Acad. Sci. USA 118 (2021) e2022377118.

Statement written for this ledger; licence as stated in LICENSE.md.
