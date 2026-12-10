# A Hadamard matrix of order 20

`pr-hadamard-20` · Practice (answer known) · MSC 05B20

## Status

Known since 1933.

## Task

Give a 20 x 20 matrix H with entries +1 and -1 such that any two different rows are orthogonal (H H^T = 20 I).

## Certificate

Put this object under `"certificate"` in a `certificate` entry:

```json
{"order": 20, "rows": ["<20 symbols + or ->", "... 20 rows"]}
```

Each row is a string of `+` and `-`.

## Verdict

ACCEPTED for any valid matrix.

Check it yourself before submitting:

```
python3 -I checkers/check.py problems/pr-hadamard-20/entries/<your-entry>.json
```

## Sources

- R. E. A. C. Paley, On orthogonal matrices, J. Math. Phys. 12 (1933) 311-320.

Statement written for this ledger; licence as stated in LICENSE.md.
