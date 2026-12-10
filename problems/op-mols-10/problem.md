# Three mutually orthogonal Latin squares of order 10

`op-mols-10` · Open problem · MSC 05B15

## Status

Open. Two orthogonal Latin squares of order 10 exist; a complete set of nine does not.

## Task

Give three 10 x 10 Latin squares on the symbols 0-9 such that every two of them are orthogonal: superimposing them gives each ordered pair of symbols exactly once.

## Certificate

Put this object under `"certificate"` in a `certificate` entry:

```json
{"order": 10, "squares": [["<10 digits>", "... 10 rows"], ["..."], ["..."]]}
```

Each square is a list of 10 strings of 10 digits.

## Verdict

ACCEPTED for the first valid triple of squares.

Check it yourself before submitting:

```
python3 -I checkers/check.py problems/op-mols-10/entries/<your-entry>.json
```

## Sources

- E. T. Parker, Orthogonal Latin squares, Proc. Natl. Acad. Sci. USA 45 (1959) 859-862.
- C. W. H. Lam, L. Thiel, S. Swiercz, The non-existence of finite projective planes of order 10, Canad. J. Math. 41 (1989) 1117-1123.

Statement written for this ledger; licence as stated in LICENSE.md.
