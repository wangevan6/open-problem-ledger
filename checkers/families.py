"""Exact checks for each problem family. Pure functions on parsed data.

Each function takes the certificate object and the problem's params and
returns a score dict, or raises CheckError. All arithmetic is on integers.
"""
from itertools import combinations

from common import closed, digit_string, int_string, malformed, need, rejected


def ramsey(cert, p):
    """2-colouring of the edges of K_n with no monochromatic K_k.

    edges: string of n(n-1)/2 symbols '0'/'1' for pairs (0,1),(0,2),...,(0,n-1),(1,2),...,(n-2,n-1).
    """
    closed(cert, ("n", "edges"), "the certificate")
    k = p["k"]
    n = need(cert, "n", int)
    if not (k <= n <= p["n_max"]):
        raise malformed("E_BAD_SIZE", f"n must be between {k} and {p['n_max']}")
    edges = digit_string(need(cert, "edges", str), "edges", "01", n * (n - 1) // 2, n * (n - 1) // 2)
    adj = [[0] * n, [0] * n]
    pos = 0
    for i in range(n):
        for j in range(i + 1, n):
            c = 1 if edges[pos] == "1" else 0
            adj[c][i] |= 1 << j
            adj[c][j] |= 1 << i
            pos += 1

    def clique(c, chosen, cand):
        if len(chosen) == k:
            return chosen
        while cand:
            v = cand.bit_length() - 1
            cand &= ~(1 << v)
            if len(chosen) + 1 + bin(cand & adj[c][v]).count("1") >= k:
                found = clique(c, chosen + [v], cand & adj[c][v])
                if found:
                    return found
        return None

    for c in (0, 1):
        found = clique(c, [], (1 << n) - 1)
        if found:
            vs = ",".join(str(v) for v in sorted(found))
            raise rejected("E_MONOCHROMATIC_CLIQUE", f"colour {c} has a K_{k} on vertices {vs} (0-based)")
    return {"value": n, "unit": "vertices"}


def schur(cert, p):
    """Partition of {1..N} into k sum-free classes. coloring[i-1] is the class of i."""
    closed(cert, ("coloring",), "the certificate")
    k = p["k"]
    col = digit_string(need(cert, "coloring", str), "coloring", "0123456789"[:k], 1, p["n_max"])
    n = len(col)
    for x in range(1, n + 1):
        cx = col[x - 1]
        for y in range(x, n - x + 1):
            if col[y - 1] == cx and col[x + y - 1] == cx:
                raise rejected("E_NOT_SUM_FREE", f"{x} + {y} = {x + y} all have colour {cx}")
    return {"value": n, "unit": "N"}


def vdw(cert, p):
    """2-colouring of {0..n-1} with no monochromatic k-term arithmetic progression."""
    closed(cert, ("coloring",), "the certificate")
    k = p["k"]
    col = digit_string(need(cert, "coloring", str), "coloring", "01", 1, p["n_max"])
    n = len(col)
    for d in range(1, (n - 1) // (k - 1) + 1):
        span = (k - 1) * d
        for a in range(0, n - span):
            c = col[a]
            if all(col[a + t * d] == c for t in range(1, k)):
                raise rejected("E_MONOCHROMATIC_AP", f"a={a}, d={d} gives {k} terms of colour {c}")
    return {"value": n, "unit": "length"}


def cubes(cert, p):
    """x^3 + y^3 + z^3 = n for a target n."""
    closed(cert, ("n", "x", "y", "z"), "the certificate")
    n = need(cert, "n", int)
    if n not in p["targets"]:
        raise malformed("E_NOT_A_TARGET", "n must be one of " + ", ".join(str(t) for t in p["targets"]))
    x = int_string(cert.get("x"), "x")
    y = int_string(cert.get("y"), "y")
    z = int_string(cert.get("z"), "z")
    if x ** 3 + y ** 3 + z ** 3 != n:
        raise rejected("E_SUM_MISMATCH", f"x^3 + y^3 + z^3 is not {n}")
    return {"value": n, "unit": "target", "target": str(n)}


def hadamard(cert, p):
    """Rows of a +1/-1 matrix of the given order with H H^T = order * I."""
    closed(cert, ("order", "rows"), "the certificate")
    m = p["order"]
    if need(cert, "order", int) != m:
        raise malformed("E_BAD_SIZE", f"order must be {m}")
    rows = need(cert, "rows", list)
    if len(rows) != m:
        raise malformed("E_BAD_SIZE", f"need {m} rows")
    bits = []
    for i, r in enumerate(rows):
        r = digit_string(r, f"rows[{i}]", "+-", m, m)
        bits.append(int(r.replace("+", "0").replace("-", "1"), 2))
    for i in range(m):
        bi = bits[i]
        for j in range(i + 1, m):
            if m - 2 * (bi ^ bits[j]).bit_count() != 0:
                raise rejected("E_ROWS_NOT_ORTHOGONAL", f"rows {i} and {j} (0-based) are not orthogonal")
    return {"value": m, "unit": "order"}


def mols(cert, p):
    """`count` mutually orthogonal Latin squares of order `order` on symbols 0..order-1."""
    closed(cert, ("order", "squares"), "the certificate")
    m, cnt = p["order"], p["count"]
    if need(cert, "order", int) != m:
        raise malformed("E_BAD_SIZE", f"order must be {m}")
    sq = need(cert, "squares", list)
    if len(sq) != cnt:
        raise malformed("E_BAD_SIZE", f"need {cnt} squares")
    alphabet = "0123456789"[:m]
    full = set(alphabet)
    grids = []
    for s, rows in enumerate(sq):
        if not isinstance(rows, list) or len(rows) != m:
            raise malformed("E_BAD_SIZE", f"square {s} needs {m} rows")
        g = [digit_string(r, f"squares[{s}][{i}]", alphabet, m, m) for i, r in enumerate(rows)]
        for i in range(m):
            if set(g[i]) != full:
                raise rejected("E_NOT_LATIN", f"square {s}, row {i} repeats a symbol")
        for j in range(m):
            if {g[i][j] for i in range(m)} != full:
                raise rejected("E_NOT_LATIN", f"square {s}, column {j} repeats a symbol")
        grids.append(g)
    for a, b in combinations(range(cnt), 2):
        seen = {(grids[a][i][j], grids[b][i][j]) for i in range(m) for j in range(m)}
        if len(seen) != m * m:
            raise rejected("E_NOT_ORTHOGONAL", f"squares {a} and {b} are not orthogonal")
    return {"value": cnt, "unit": "squares"}


FAMILIES = {"ramsey": ramsey, "schur": schur, "vdw": vdw, "cubes": cubes, "hadamard": hadamard, "mols": mols}
