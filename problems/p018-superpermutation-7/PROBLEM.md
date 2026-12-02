# p018 · Shortest superpermutation on seven symbols

<!-- few-shots:header -->
| key | value |
| --- | --- |
| id | `p018` |
| metric | 符号数 / length in symbols |
| direction | `min` (lower is better) |
| baseline | `5905` |
| epsilon | `1` (`absolute`) |
| verifier | `python3 problems/p018-superpermutation-7/verify/verify.py <shot_dir>` |
<!-- /few-shots:header -->

What is the shortest linear word over seven symbols that contains every permutation as a contiguous substring?

## Problem

Let the alphabet be {1, 2, 3, 4, 5, 6, 7}. Submit a finite linear word w over this alphabet such that every one of the 7! = 5,040 permutations occurs at least once as a contiguous substring of w. Occurrences may overlap or repeat. Windows containing repeated symbols are permitted but do not cover a permutation. The end of the word is not joined to its beginning.

Minimize L, the total number of symbols in w. The verifier scans exactly the windows w[i:i+7] for zero-based indices 0 ≤ i ≤ L−7 and computes L from the submitted array. The definition and public constructions are recorded in the [Superpermutation Almanac](https://superpermutations.com/n/7).

The [public construction baseline is 5,905 symbols](https://superpermutations.com/w/W-0021). Scores are integers, so the next numerical improvement is 5,904; any valid word of length at most 5,904 improves the baseline. This does not assert that length 5,904 is attainable.

## Why it matters

This is the shortest common superstring problem for the set of all permutations of one fixed alphabet. The [Engen–Vatter survey](https://arxiv.org/abs/1810.08252) discusses superpermutations and related permutation-containing sequences. The [seven-symbol record table](https://superpermutations.com/n/7) includes an Ashlock–Tillotson construction from 1993 and tracks improvements to this same contiguous-substring problem.

For seven symbols, the [Almanac registers a lower bound of 5,899](https://superpermutations.com/b/40), with a Lean proof relying on `native_decide`. Halfar's [5,900 proof](https://github.com/jhalfar/superpermutations/tree/main/proofs/lean/n7_5900) combines a kernel-checked reduction with finite searches evaluated by `native_decide`; it is not a proof evaluated solely by the Lean kernel. The author's [5,901 computer-assisted proof report](https://github.com/jhalfar/superpermutations/blob/main/proofs/n7_5901/README.md) explicitly relies in part on external C/C++/CUDA searches and is not a complete Lean theorem. Those stronger computations have not been independently rerun here. None of these bounds establishes optimality of the [5,905 construction](https://superpermutations.com/w/W-0021).

The verifier checks only the submitted construction. It does not require a lower-bound proof, a specific construction method, or exactly one occurrence of each permutation.

## Certificate

- Submit `certificate.json` as UTF-8 JSON without a byte-order mark. The top level must be an object with exactly one key, `word`, whose value is an ordered array of JSON integers from 1 through 7. Strings, booleans, floats, exponent notation, `null`, and nonfinite constants cannot be symbols. No other keys or duplicate object keys are allowed, including duplicate keys written using Unicode escapes.
- The array may have at most 32,768 symbols. The file may have at most 262,144 bytes (256 KiB), including whitespace. Both limits are inclusive. The file must be a regular file; a symbolic link, directory, or FIFO is rejected.
- Maximum JSON container depth is 2: the root object has depth 1 and its `word` array depth 2. Brackets in JSON strings do not add depth. Each integer token has at most 18 decimal digits, excluding its optional minus sign. These budgets are in `problem.toml`; they do not exclude any potentially improving word encoded as compact JSON.
- Coverage is checked using exact integer and byte comparisons. The score is L as a decimal integer string, such as `"5905"`. A short array that misses a permutation is invalid.

**Canonical form.** Apply the following procedure separately to w and to the reversal of the entire word. Scan that orientation from left to right. Rename the first encountered symbol to 1, the next previously unseen symbol to 2, and continue up to 7. Replace every occurrence by that symbol's new name. Compare the two resulting integer arrays lexicographically and select the smaller array c. This preserves length and identifies all global alphabet renamings and reversal. No cyclic rotation, trimming, reordering of positions, or deletion of repeated occurrences is performed.

Serialize exactly the object `{"word":c}` with c expanded as decimal integers: the ASCII bytes start with `{"word":[`, have the array integers separated by a single comma with no spaces, and end with `]}`. Do not append a newline or any other byte. Equivalently, use Python's `json.dumps({"word": c}, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode("ascii")`. The `canonical_hash` is the lowercase hexadecimal SHA-256 digest of those bytes. Certificate key escaping, JSON whitespace, alphabet renaming, and reversing the whole word do not change this hash.

## Baseline

Andrei Teodorescu's [2026 announcement](https://groups.google.com/g/superpermutators/c/D5sKkV2jBuc/m/MYVQA8UsAQAJ) gives a word of length 5,905. Jay Pantone's *Superpermutation Almanac* records it as [W-0021](https://superpermutations.com/w/W-0021) and provides the [original text download](https://superpermutations.com/w/W-0021/download/text).

The source consists of 5,905 ASCII digits from 0 through 6 without a line ending. Its SHA-256 is `ad3203800b59628a7e8c00cb19f21a9a35c4a208689bb1ca4d55e18a742c48e5`. `baseline/certificate.json` replaces each source digit by the integer one greater, preserves order, and wraps the array under `word`. This changes the representation only. Its 5,899 linear windows comprise 5,040 distinct permutations, no repeated permutation windows, and 859 non-permutation windows, matching [W-0021's statistics](https://superpermutations.com/w/W-0021).

The baseline retains [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), with credit to Andrei Teodorescu for the construction and Jay Pantone's *Superpermutation Almanac* for the source data. The source notice, attribution, license links, and conversion description are in `baseline/LICENSE-Superpermutation-Almanac.txt`. This third-party baseline is not relicensed as CC0. Verifier code is Apache-2.0.

Reproduce from the repository root:

```bash
python3 problems/p018-superpermutation-7/verify/verify.py problems/p018-superpermutation-7/baseline
```

The result is `valid=true`, `score="5905"`, and `canonical_hash="8ad308d4d5e96fc5955e177af01c207c1554409337da05020bb5ae6fe5c495b4"`.
