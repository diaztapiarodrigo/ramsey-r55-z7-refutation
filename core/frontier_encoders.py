# -*- coding: utf-8 -*-
"""
Clean-Room CNF Encoder with Sound Symmetry Breaking for Ramsey Z7 Graphs
========================================================================
Deterministic CNF encoder for R(k_red, k_blue) on n = 1 + 7*B vertices under an
order-7 cyclic automorphism with a unique fixed point (vertex 0) and B orbits
of length 7:
  a) Multiplier normalization (Z7* / {+-1} ~= Z3) on intra-block chords of B0.
  b) Lexicographic phase alignment of inter-block offsets inter(0, b, .) for b >= 1.
"""

import hashlib
import itertools
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np


class CNFBuilder:
    """Allocates variables and emits clauses to a sink with incremental stream SHA-256."""

    def __init__(self, sink: Optional[Callable[[List[int]], None]] = None, keep: bool = False):
        self.num_vars = 0
        self.num_clauses = 0
        self._sink = sink
        self._keep = keep
        self.clauses: List[List[int]] = []
        self._h = hashlib.sha256()

    def new_var(self) -> int:
        self.num_vars += 1
        return self.num_vars

    def add(self, clause: Sequence[int]) -> None:
        cl = [int(x) for x in clause]
        self._h.update((" ".join(map(str, cl)) + " 0\n").encode("ascii"))
        self.num_clauses += 1
        if self._sink is not None:
            self._sink(cl)
        if self._keep:
            self.clauses.append(cl)

    def digest(self) -> str:
        h = self._h.copy()
        h.update(f"vars={self.num_vars};clauses={self.num_clauses}".encode("ascii"))
        return h.hexdigest()


def lex_leq(b: CNFBuilder, xs: Sequence[int], ys: Sequence[int]) -> None:
    """Enforces xs <=_lex ys (index 0 most significant, False < True)."""
    assert len(xs) == len(ys)
    if not xs:
        return
    e = None
    for i, (x, y) in enumerate(zip(xs, ys)):
        guard = [] if e is None else [-e]
        b.add(guard + [-x, y])
        if i == len(xs) - 1:
            break
        e_next = b.new_var()
        b.add(guard + [x, y, e_next])
        b.add(guard + [-x, -y, e_next])
        e = e_next


def _z7_orbit_id(u: int, v: int) -> Tuple:
    if u > v:
        u, v = v, u
    if u == 0:
        return ("fixed", (v - 1) // 7)
    b_u, o_u = (u - 1) // 7, (u - 1) % 7
    b_v, o_v = (v - 1) // 7, (v - 1) % 7
    if b_u == b_v:
        diff = (o_v - o_u) % 7
        return ("intra", b_u, min(diff, 7 - diff))
    return ("inter", b_u, b_v, (o_v - o_u) % 7)


def _z7_shift(v: int, s: int) -> int:
    if v == 0:
        return 0
    b, o = (v - 1) // 7, (v - 1) % 7
    return b * 7 + 1 + ((o + s) % 7)


def _dist_class(d: int) -> int:
    d %= 7
    return min(d, 7 - d)


def canonical_intra_patterns() -> List[Tuple[int, int, int]]:
    """Lex-minimal representatives of 3-chord patterns under the Z7* multiplier action."""
    reps = set()
    for bits in itertools.product((0, 1), repeat=3):
        S = {d for d in (1, 2, 3) if bits[d - 1]}
        images = []
        for m in range(1, 7):
            Sm = {_dist_class(m * d) for d in S}
            images.append(tuple(1 if d in Sm else 0 for d in (1, 2, 3)))
        reps.add(min(images))
    return sorted(reps)


class RamseyZ7Instance:
    """Deterministic Z7-invariant Ramsey CNF instance."""

    def __init__(
        self,
        n_blocks: int,
        k_red: int,
        k_blue: int,
        red_blocks_of_0: Optional[Sequence[int]] = None,
        symmetry_breaking: bool = True,
        sink: Optional[Callable[[List[int]], None]] = None,
        keep_clauses: bool = False,
    ):
        self.n_blocks = n_blocks
        self.n = 1 + 7 * n_blocks
        self.k_red = k_red
        self.k_blue = k_blue
        self.red_blocks_of_0 = list(red_blocks_of_0) if red_blocks_of_0 is not None else None
        self.symmetry_breaking = symmetry_breaking
        self.b = CNFBuilder(sink=sink, keep=keep_clauses)

        n = self.n
        orbits = sorted({_z7_orbit_id(u, v) for u in range(n) for v in range(u + 1, n)})
        self.var_map: Dict[Tuple, int] = {}
        for orb in orbits:
            self.var_map[orb] = self.b.new_var()
        self.base_vars = len(self.var_map)
        self.edge_var = [[0] * n for _ in range(n)]
        for u in range(n):
            for v in range(n):
                if u != v:
                    self.edge_var[u][v] = self.var_map[_z7_orbit_id(u, v)]
        self._encode_cliques()
        if self.red_blocks_of_0 is not None:
            for blk in range(n_blocks):
                lit = self.var_map[("fixed", blk)]
                self.b.add([lit if blk in self.red_blocks_of_0 else -lit])
        if symmetry_breaking:
            self._encode_symmetry_breaking()

    def _encode_cliques(self) -> None:
        n = self.n
        cache: Dict[int, List[List[int]]] = {}

        def canonical_edge_sets(k: int) -> List[List[int]]:
            if k in cache:
                return cache[k]
            out = []
            for tup in itertools.combinations(range(n), k):
                canonical = True
                for s in range(1, 7):
                    if tuple(sorted(_z7_shift(v, s) for v in tup)) < tup:
                        canonical = False
                        break
                if canonical:
                    out.append(sorted({self.edge_var[a][c] for a, c in itertools.combinations(tup, 2)}))
            cache[k] = out
            return out

        for k, sign in ((self.k_red, -1), (self.k_blue, +1)):
            for lits in canonical_edge_sets(k):
                self.b.add([sign * x for x in lits])
        cache.clear()

    def _encode_symmetry_breaking(self) -> None:
        if self.n_blocks >= 1:
            allowed = set(canonical_intra_patterns())
            v0 = [self.var_map[("intra", 0, d)] for d in (1, 2, 3)]
            for bits in itertools.product((0, 1), repeat=3):
                if bits not in allowed:
                    self.b.add([-v if bit else v for v, bit in zip(v0, bits)])
        for blk in range(1, self.n_blocks):
            vec = [self.var_map[("inter", 0, blk, d)] for d in range(7)]
            for k in range(1, 7):
                rot = [vec[(d - k) % 7] for d in range(7)]
                lex_leq(self.b, vec, rot)

    @property
    def clauses(self) -> List[List[int]]:
        return self.b.clauses

    @property
    def encoding_sha(self) -> str:
        return self.b.digest()

    def split_candidates(self) -> List[int]:
        return list(range(1, self.base_vars + 1))

    def root_cubes(self) -> List[List[int]]:
        if self.n_blocks < 4:
            return [[]]
        v0 = [self.var_map[("intra", 0, d)] for d in (1, 2, 3)]
        v3 = [self.var_map[("intra", 3, d)] for d in (1, 2, 3)]
        roots = []
        for bits in itertools.product((0, 1), repeat=6):
            roots.append([v if bit else -v for v, bit in zip(v0 + v3, bits)])
        return roots

    def decode_and_verify(self, model: Sequence[int]) -> Dict[str, Any]:
        pos = set(x for x in model if x > 0)
        n = self.n
        adj = np.zeros((n, n), dtype=np.int8)
        for u in range(n):
            for v in range(u + 1, n):
                if self.edge_var[u][v] in pos:
                    adj[u, v] = adj[v, u] = 1
        invariant = all(
            adj[u, v] == adj[_z7_shift(u, 1), _z7_shift(v, 1)]
            for u in range(n)
            for v in range(u + 1, n)
        )
        red_k = blue_k = None
        for tup in itertools.combinations(range(n), self.k_red):
            if all(adj[a, c] for a, c in itertools.combinations(tup, 2)):
                red_k = tup
                break
        for tup in itertools.combinations(range(n), self.k_blue):
            if all(not adj[a, c] for a, c in itertools.combinations(tup, 2)):
                blue_k = tup
                break
        ok = invariant and red_k is None and blue_k is None
        return {
            "verified": bool(ok),
            "z7_invariant": bool(invariant),
            "red_clique_found": red_k,
            "blue_clique_found": blue_k,
            "adjacency_rows": ["".join(str(int(x)) for x in row) for row in adj],
        }
