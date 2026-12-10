"""Known-good certificates for the practice problems (built, not stored)."""


def paley17_edges():
    qr = {(x * x) % 17 for x in range(1, 17)}
    return "".join("1" if (j - i) % 17 in qr else "0" for i in range(17) for j in range(i + 1, 17))


SCHUR4_44 = "01020211333323030102122120103232133311202010"


def schur4_44_search():
    n, k = 44, 4
    col = [None] * (n + 1)
    def ok(x, c):
        for y in range(1, x):
            if col[y] == c and col[x - y] == c:
                return False
        return not (x % 2 == 0 and col[x // 2] == c)
    def go(x, used):
        if x > n:
            return True
        for c in range(min(used + 1, k)):
            if ok(x, c):
                col[x] = c
                if go(x + 1, max(used, c + 1)):
                    return True
                col[x] = None
        return False
    assert go(1, 0)
    return "".join(str(col[i]) for i in range(1, n + 1))


def cubes42():
    return {"n": 42, "x": "-80538738812075974", "y": "80435758145817515", "z": "12602123297335631"}


def hadamard20():
    q = 19
    qr = {(x * x) % q for x in range(1, q)}
    chi = lambda a: 0 if a % q == 0 else (1 if a % q in qr else -1)
    n = q + 1
    S = [[0] * n for _ in range(n)]
    for j in range(1, n):
        S[0][j] = 1
        S[j][0] = -1
    for i in range(q):
        for j in range(q):
            S[i + 1][j + 1] = chi(j - i)
    H = [[(1 if i == j else 0) + S[i][j] for j in range(n)] for i in range(n)]
    return ["".join("+" if v == 1 else "-" for v in row) for row in H]
