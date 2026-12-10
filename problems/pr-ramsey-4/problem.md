# A 2-colouring of K17 with no monochromatic K4

`pr-ramsey-4` · Practice (answer known) · MSC 05C55

## Status

Known. R(4,4) = 18, so such a colouring exists on 17 vertices and not on 18.

## Task

Colour every edge of the complete graph on n = 17 vertices with colour 0 or 1 so that no 4 vertices have all 6 edges between them in one colour.

## Certificate

Put this object under `"certificate"` in a `certificate` entry:

```json
{"n": 17, "edges": "<136 symbols 0/1>"}
```

`edges` lists the colour of every pair (i, j) with 0 <= i < j < n in the order (0,1), (0,2), ..., (0,n-1), (1,2), ..., (n-2,n-1); it has n(n-1)/2 symbols.

## Verdict

ACCEPTED for a valid colouring with n = 17.

Check it yourself before submitting:

```
python3 -I checkers/check.py problems/pr-ramsey-4/entries/<your-entry>.json
```

## Sources

- R. E. Greenwood, A. M. Gleason, Combinatorial relations and chromatic graphs, Canad. J. Math. 7 (1955) 1-7.

Statement written for this ledger; licence as stated in LICENSE.md.
