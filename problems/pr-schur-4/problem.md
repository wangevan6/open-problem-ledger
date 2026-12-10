# Split 1..44 into four sum-free sets

`pr-schur-4` · Practice (answer known) · MSC 05D10

## Status

Known. The Schur number S(4) is 44.

## Task

Give every integer 1, 2, ..., N a colour 0-3 so that no colour class contains x, y and x + y (x = y allowed). Reach N = 44.

## Certificate

Put this object under `"certificate"` in a `certificate` entry:

```json
{"coloring": "<N symbols 0-3; symbol i-1 is the colour of i>"}
```

`coloring` is a string; its first symbol is the colour of 1.

## Verdict

ACCEPTED for a valid colouring with N = 44.

Check it yourself before submitting:

```
python3 -I checkers/check.py problems/pr-schur-4/entries/<your-entry>.json
```

## Sources

- L. D. Baumert, Sum-free sets, JPL Research Summary 36-10, vol. 1 (1961) 16-18.
- H. Fredricksen, M. M. Sweet, Symmetric sum-free partitions and lower bounds for Schur numbers, Electron. J. Combin. 7 (2000) R32.

Statement written for this ledger; licence as stated in LICENSE.md.
