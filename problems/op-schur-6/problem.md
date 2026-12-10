# Split 1..538 into six sum-free sets

`op-schur-6` · Open problem · MSC 05D10

## Status

Open. The best known lower bound is S(6) >= 537 (October 2026), improving S(6) >= 536 from 2000.

## Task

Give every integer 1, 2, ..., N a colour 0-5 so that no colour class contains x, y and x + y (x = y allowed), with N as large as possible. N = 538 would improve the known lower bound.

## Certificate

Put this object under `"certificate"` in a `certificate` entry:

```json
{"coloring": "<N symbols 0-5; symbol i-1 is the colour of i>"}
```

Same format as the practice problem pr-schur-4.

## Verdict

ACCEPTED (new record) for a valid colouring with N >= 538, or larger than any earlier accepted N. Smaller valid colourings are VALID.

Check it yourself before submitting:

```
python3 -I checkers/check.py problems/op-schur-6/entries/<your-entry>.json
```

## Sources

- H. Fredricksen, M. M. Sweet, Symmetric sum-free partitions and lower bounds for Schur numbers, Electron. J. Combin. 7 (2000) R32.
- A new lower bound for the sixth Schur number: S(6) >= 537, arXiv:2610.31362 (2026).

Statement written for this ledger; licence as stated in LICENSE.md.
