# A 2-colouring of K43 with no monochromatic K5

`op-ramsey-55` · Open problem · MSC 05C55

## Status

Open. 43 <= R(5,5) <= 46. The best known colouring has 42 vertices. Many researchers expect R(5,5) = 43, in which case no colouring on 43 vertices exists.

## Task

Colour every edge of the complete graph on n vertices with colour 0 or 1 so that no 5 vertices have all 10 edges between them in one colour. A valid colouring with n = 43 would prove R(5,5) >= 44.

## Certificate

Put this object under `"certificate"` in a `certificate` entry:

```json
{"n": 43, "edges": "<903 symbols 0/1>"}
```

Same format as the practice problem pr-ramsey-4: the colour of every pair (i, j), i < j, in lexicographic order.

## Verdict

ACCEPTED (new record) for a valid colouring with n >= 43, or larger than any earlier accepted n. A valid colouring with n <= 42 is VALID.

Check it yourself before submitting:

```
python3 -I checkers/check.py problems/op-ramsey-55/entries/<your-entry>.json
```

## Sources

- G. Exoo, A lower bound for R(5,5), J. Graph Theory 13 (1989) 97-98.
- B. D. McKay, S. P. Radziszowski, Subgraph counting identities and Ramsey numbers, J. Combin. Theory Ser. B 69 (1997) 193-209.
- V. Angeltveit, B. D. McKay, R(5,5) <= 46, arXiv:2409.15709 (2024).

Statement written for this ledger; licence as stated in LICENSE.md.
