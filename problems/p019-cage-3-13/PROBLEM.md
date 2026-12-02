# p019 · Order of a (3,13)-cage

<!-- few-shots:header -->
| key | value |
| --- | --- |
| id | `p019` |
| metric | 顶点数 / vertices |
| direction | `min` (lower is better) |
| baseline | `272` |
| epsilon | `2` (`absolute`) |
| verifier | `python3 problems/p019-cage-3-13/verify/verify.py <shot_dir>` |
<!-- /few-shots:header -->

What is the smallest number of vertices in a connected simple cubic graph whose shortest cycle has length exactly 13?

## Problem

Submit a finite connected undirected simple graph G. Every vertex must have exactly three distinct neighbours. G must contain a cycle of length 13 and contain no cycle of length less than 13. Any graph satisfying these conditions is eligible, with no symmetry or Cayley-graph requirement.

Minimize n = |V(G)|, the number of vertices. This is the [(3,13)-cage problem](https://leapsinbounds.org/constants/cage-3-13/). The score is n, computed exactly from the submitted graph. By the handshake identity 3n = 2m, where m is the number of edges, every valid score is even. Below the [public construction baseline of 272 vertices](https://leapsinbounds.org/constants/cage-3-13/), the next numerical score is 270. A valid graph on at most 270 vertices improves the baseline; this does not assert that order 270 is attainable. The absolute epsilon is 2.

## Why it matters

The cage problem asks for the minimum order of a regular graph with specified girth. Improving a construction improves its upper bound in the [maintained cage record table](https://leapsinbounds.org/constants/cage-3-13/) and in the [cage literature, Table 2](https://arxiv.org/html/2511.07247v2#S4). [Biggs (1998), Section 10, Problem 5](https://www.combinatorics.org/ojs/index.php/eljc/article/download/v5i1a1/pdf), explicitly asks for improvements at girth 13.

The published bounds are [202 ≤ n(3,13) ≤ 272](https://leapsinbounds.org/constants/cage-3-13/), also listed in [Table 2](https://arxiv.org/html/2511.07247v2#S4). The lower bound 202 is stated in the [original authors' paper, *Computational determination of (3,11) and (4,7) cages*](https://arxiv.org/abs/1009.3608). Biggs's [Historical Notes and reference 35](https://www.combinatorics.org/ojs/index.php/eljc/article/download/v5i1a1/pdf) also attribute 202 to McKay, Myrvold and Nadon, *Fast backtracking principles applied to find new cages*, SODA 1998. A valid construction on 202 vertices would meet that lower bound. The verifier checks graph validity without imposing a minimum order from the literature.

## Certificate

- Submit a regular file named `certificate.json`, containing exactly one JSON object field: `{"edges": [[u,v], ...]}`. No additional fields or duplicate object keys are allowed. A symbolic link, directory or FIFO is rejected.
- `edges` is an array of m endpoint pairs. Each pair is an array of exactly two integers. Set n = 2m/3; this must be an integer with 4 ≤ n ≤ 1,024. Vertex labels are exactly 0, …, n−1. Loops and repeated undirected edges are forbidden; both `[u,v]` and `[v,u]` in the same certificate count as a repeated edge. Every label must have degree three, and all vertices must be connected.
- The verifier checks that no cycle is shorter than 13 and at least one cycle has length exactly 13. For each edge uv it omits that edge and finds shortest replacement paths up to length 12. A path shorter than 12 rejects the graph; at least one shortest replacement path of length 12 is required.
- The score is n as a decimal integer string, for example `"272"`. A valid graph may have a score greater than the baseline; the scoring system decides whether it is an improvement.
- The file must be UTF-8 JSON without a byte-order mark, at most 131,072 bytes (128 KiB), including whitespace. Maximum JSON container depth is 8, with the root object at depth 1, its edge array at depth 2, and each endpoint pair at depth 3. Brackets inside JSON strings do not increase depth. Integer tokens may have at most 4 decimal digits, excluding an optional minus sign. Booleans, floats, exponent notation, NaN and Infinity are not integer vertex labels. All size and depth limits are inclusive. These are input budgets and permit every improving graph in compact form.

**Canonical form.** Keep the submitted vertex labels. Replace each edge `[u,v]` with `[min(u,v),max(u,v)]`. Sort all those pairs lexicographically by first endpoint and then second endpoint, using numerical integer order. Let E be that sorted array. Serialize exactly the object `{"edges":E}`: ASCII bytes beginning with `{"edges":[`, each pair written as `[u,v]` with decimal integers, commas between pairs, no spaces, ending with `]}`. No newline or other byte is appended. Equivalently, use Python's `json.dumps({"edges": E}, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode("ascii")`. `canonical_hash` is the lowercase hexadecimal SHA-256 digest of those bytes.

JSON whitespace, escaped spelling of the `edges` key, edge order and endpoint orientation do not affect the hash. Arbitrary vertex relabelling is not canonicalized and may change the hash; it preserves the score. A tie cannot refresh the record.

## Baseline

The [maintained record](https://leapsinbounds.org/constants/cage-3-13/) and [Table 2](https://arxiv.org/html/2511.07247v2#S4) give 272 as the construction upper bound. `baseline/certificate.json` independently regenerates Hoare's graph from [Biggs (1998), Example 5.2](https://www.combinatorics.org/ojs/index.php/eljc/article/download/v5i1a1/pdf).

Vertices are affine maps x ↦ ax+b over the integers modulo 17, with 1 ≤ a ≤ 16 and 0 ≤ b ≤ 16. Label `(a,b)` by `17(a−1)+b`. Its three neighbours are

```text
(-a mod 17, (a+b) mod 17)
(3a mod 17, b)
(6a mod 17, b)
```

These are right compositions with x ↦ 1−x, x ↦ 3x, and x ↦ 6x, where 3·6 ≡ 1 (mod 17), as in [Biggs's construction](https://www.combinatorics.org/ojs/index.php/eljc/article/download/v5i1a1/pdf). Enumerate the vertices, retain each undirected edge once, and sort endpoints and edges as above. This yields 17·16 = 272 vertices and 408 edges. The bundled compact certificate has 3,761 bytes; its graph has girth exactly 13.

The regenerated mathematical edge data is provided under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/), following [proposal #66's licence statement](https://github.com/few-shots/few-shots/issues/66). Credit M. J. Hoare for the construction. The verbatim proposal licence statement, source and regeneration details are in `baseline/LICENSE-Proposal.txt`; the CC0 legal text is in the repository's `LICENSE-DATA`. Verifier code is Apache-2.0.

Reproduce from the repository root:

```bash
python3 problems/p019-cage-3-13/verify/verify.py problems/p019-cage-3-13/baseline
```

The output is `valid=true`, `score="272"`, and `canonical_hash="99f4e039d0542037e251977d1324514e3c0e450a4827baf9463b66e3335667e2"`.
