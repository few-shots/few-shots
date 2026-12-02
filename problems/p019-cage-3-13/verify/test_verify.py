"""p019 regression tests, including every negative fixture in both reviews."""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import os
import random
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SPEC = importlib.util.spec_from_file_location("p019_verify", HERE / "verify.py")
V = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(V)
BASELINE_HASH = "99f4e039d0542037e251977d1324514e3c0e450a4827baf9463b66e3335667e2"


def independent_hash(edges):
    """Implement the statement's byte specification without json.dumps."""
    normalized = sorted((min(u, v), max(u, v)) for u, v in edges)
    body = ",".join("[%d,%d]" % (u, v) for u, v in normalized)
    return hashlib.sha256(('{"edges":[' + body + "]}").encode("ascii")).hexdigest()


class VerifyTest(unittest.TestCase):
    def setUp(self):
        self.cfg = V.load_config(ROOT / "problem.toml")
        self.tmp = tempfile.TemporaryDirectory()
        self.directory = Path(self.tmp.name)
        self.base = json.loads((ROOT / "baseline/certificate.json").read_bytes())

    def tearDown(self):
        self.tmp.cleanup()

    def run_bytes(self, data):
        (self.directory / "certificate.json").write_bytes(data)
        return V.verify_dir(self.directory, self.cfg)

    def run_obj(self, obj):
        return self.run_bytes(json.dumps(obj, separators=(",", ":")).encode("utf-8"))

    def assert_invalid(self, result, fragment=""):
        self.assertEqual(set(result), {"valid", "score", "canonical_hash", "message"})
        self.assertIs(result["valid"], False, result)
        self.assertIsNone(result["score"])
        self.assertIsNone(result["canonical_hash"])
        self.assertIn(fragment, result["message"])

    def test_baseline_score_and_hash(self):
        metadata = tomllib.loads((ROOT / "problem.toml").read_text())
        result = V.verify_dir(ROOT / "baseline", self.cfg)
        self.assertTrue(result["valid"], result)
        self.assertEqual(result["score"], metadata["baseline_score"])
        self.assertEqual(result["score"], "272")
        self.assertEqual(result["canonical_hash"], BASELINE_HASH)
        self.assertEqual(independent_hash(self.base["edges"]), BASELINE_HASH)

    def test_baseline_rebuilt_from_public_formula(self):
        edges = set()
        for a in range(1, 17):
            for b in range(17):
                u = 17 * (a - 1) + b
                for c, d in ((-a % 17, (a+b) % 17), (3*a % 17, b), (6*a % 17, b)):
                    edges.add(tuple(sorted((u, 17 * (c - 1) + d))))
        self.assertEqual(sorted(edges), [tuple(e) for e in self.base["edges"]])
        self.assertEqual(len(edges), 408)

    def test_same_certificate_twice_and_key_serialization(self):
        # There is only one permitted key; both key-order serialization modes
        # and its escaped spelling must give the same complete result.
        first = self.run_obj(self.base)
        second = self.run_obj(self.base)
        ordered = self.run_bytes(json.dumps(self.base, sort_keys=True, indent=2).encode())
        escaped = self.run_bytes(json.dumps(self.base).replace('"edges"', '"\\u0065dges"').encode())
        self.assertEqual(first, second)
        self.assertEqual(first, ordered)
        self.assertEqual(first, escaped)

    def test_equivalent_edge_order_and_orientation(self):
        edges = [[v, u] for u, v in reversed(self.base["edges"])]
        random.Random(66).shuffle(edges)
        result = self.run_obj({"edges": edges})
        self.assertTrue(result["valid"], result)
        self.assertEqual(result["canonical_hash"], BASELINE_HASH)
        self.assertEqual(result["canonical_hash"], independent_hash(edges))

    def test_vertex_relabelling_preserves_score(self):
        labels = list(range(272))
        random.Random(19).shuffle(labels)
        edges = [[labels[u], labels[v]] for u, v in self.base["edges"]]
        result = self.run_obj({"edges": edges})
        self.assertTrue(result["valid"], result)
        self.assertEqual(result["score"], "272")
        self.assertEqual(result["canonical_hash"], independent_hash(edges))
        self.assertNotEqual(result["canonical_hash"], BASELINE_HASH)

    def test_valid_larger_graph_is_scored_without_baseline_gate(self):
        # A connected three-sheet cover with a cyclic voltage on one edge.
        edges = []
        for index, (u, v) in enumerate(self.base["edges"]):
            for sheet in range(3):
                other = (sheet + (index == 0)) % 3
                edges.append([272 * sheet + u, 272 * other + v])
        result = self.run_obj({"edges": edges})
        self.assertTrue(result["valid"], result)
        self.assertEqual(result["score"], "816")
        self.assertEqual(result["canonical_hash"], independent_hash(edges))

    def test_file_size_limit_inclusive(self):
        data = (ROOT / "baseline/certificate.json").read_bytes()
        data += b" " * (self.cfg["max_certificate_bytes"] - len(data))
        self.assertTrue(self.run_bytes(data)["valid"])
        self.assert_invalid(self.run_bytes(data + b" "), "byte limit")

    def test_review_malformed_json_and_utf8(self):
        for data in (b"", b'{"edges":[', b"{} trailing", b"{'edges':[]}",
                     b"\xff\xfe{}", b"\xef\xbb\xbf{}"):
            with self.subTest(data=data):
                self.assert_invalid(self.run_bytes(data))

    def test_review_empty_object_wrong_format_and_empty_edges(self):
        for obj in ({}, {"edges": "not an array"}, [], None):
            with self.subTest(obj=obj):
                self.assert_invalid(self.run_obj(obj), "single edges array")
        self.assert_invalid(self.run_obj({"edges": []}), "edge count")

    def test_extra_keys_in_both_orders(self):
        for obj in ({"note": "ignored", **self.base}, {**self.base, "note": "ignored"}):
            self.assert_invalid(self.run_obj(obj), "single edges array")

    def test_duplicate_keys_including_escaped_alias(self):
        body = json.dumps(self.base["edges"])
        for key in ('"edges"', '"\\u0065dges"'):
            data = ('{"edges":[],' + key + ":" + body + "}").encode()
            self.assert_invalid(self.run_bytes(data), "duplicate object key")

    def test_review_over_vertex_limit(self):
        self.assert_invalid(self.run_obj({"edges": [[0, 1]] * 1539}), "edge count")

    def test_vertex_budget_inclusive(self):
        n = self.cfg["max_vertices"]
        edges = [[i, (i + 1) % n] for i in range(n)]
        edges += [[i, i + n // 2] for i in range(n // 2)]
        adj, _ = V.graph({"edges": edges}, self.cfg)
        self.assertEqual(len(adj), 1024)
        self.assert_invalid(self.run_obj({"edges": edges}), "shorter than thirteen")

    def test_edge_count_not_cubic(self):
        self.assert_invalid(self.run_obj({"edges": self.base["edges"][:-1]}), "edge count")

    def test_malformed_endpoint_pairs(self):
        for pair in ([], [0], [0, 1, 2], "0,1", {"u": 0, "v": 1}, None):
            with self.subTest(pair=pair):
                edges = [pair] + self.base["edges"][1:]
                self.assert_invalid(self.run_obj({"edges": edges}), "array of two integers")

    def test_strict_integer_endpoints_and_label_range(self):
        for value in (True, False, None, "0", -1, 272, 9999, [], {}):
            with self.subTest(value=value):
                edges = [[value, 1]] + self.base["edges"][1:]
                self.assert_invalid(self.run_obj({"edges": edges}), "integers in range")

    def test_floats_exponents_nan_and_infinity(self):
        tail = json.dumps(self.base["edges"][1:])[1:]
        for token in ("0.0", "1e0", "-0.0", "NaN", "Infinity", "-Infinity"):
            with self.subTest(token=token):
                text = '{"edges":[[' + token + ",1]," + tail + "}"
                self.assert_invalid(self.run_bytes(text.encode()), "only integer")

    def test_integer_token_digit_limit(self):
        for token in ("10000", "-10000", "9" * 5000):
            data = ('{"edges":[[' + token + ",1]]}").encode()
            self.assert_invalid(self.run_bytes(data), "digit limit")

    def test_review_duplicate_edge_and_reverse_duplicate(self):
        for pair in (self.base["edges"][0], list(reversed(self.base["edges"][0]))):
            edges = self.base["edges"][:-1] + [pair]
            self.assert_invalid(self.run_obj({"edges": edges}), "loops and duplicate")

    def test_self_loop(self):
        edges = [[0, 0]] + self.base["edges"][1:]
        self.assert_invalid(self.run_obj({"edges": edges}), "loops and duplicate")

    def test_degree_violation(self):
        edges = [[0, 2]] + self.base["edges"][1:]
        self.assert_invalid(self.run_obj({"edges": edges}), "degree three")

    def test_review_short_cycle_k4(self):
        edges = [[u, v] for u in range(4) for v in range(u + 1, 4)]
        self.assert_invalid(self.run_obj({"edges": edges}), "shorter than thirteen")

    def test_review_short_cycle_270(self):
        remaining = [u for u in range(272) if u not in (0, 34)]
        labels = {u: i for i, u in enumerate(remaining)}
        edges = [e for e in self.base["edges"] if not ({0, 34} & set(e))]
        edges += [[85, 256], [136, 224]]
        edges = [[labels[u], labels[v]] for u, v in edges]
        adj, _ = V.graph({"edges": edges}, self.cfg)
        self.assertEqual(len(adj), 270)
        self.assert_invalid(self.run_obj({"edges": edges}), "shorter than thirteen")

    def test_review_disconnected(self):
        edges = self.base["edges"] + [[u+272, v+272] for u, v in self.base["edges"]]
        self.assert_invalid(self.run_obj({"edges": edges}), "must be connected")

    def test_review_double_cover_without_13_cycle(self):
        edges = []
        for u, v in self.base["edges"]:
            edges += [[u, v+272], [v, u+272]]
        self.assert_invalid(self.run_obj({"edges": edges}), "contain a cycle of length thirteen")

    def test_review_deep_json_before_parser(self):
        for depth in (9, 50, 2000, 30000):
            data = ("[" * depth + "]" * depth).encode()
            with self.subTest(depth=depth), mock.patch.object(V.json, "loads") as parser:
                with self.assertRaisesRegex(V.Invalid, "depth limit"):
                    V.strict_json(data, self.cfg)
                parser.assert_not_called()
            self.assert_invalid(self.run_bytes(data), "depth limit")

    def test_depth_limit_inclusive(self):
        limit = self.cfg["max_json_depth"]
        V.strict_json(("[" * limit + "]" * limit).encode(), self.cfg)
        self.assert_invalid(self.run_bytes(("[" * (limit+1) + "]" * (limit+1)).encode()), "depth limit")

    def test_depth_scan_understands_strings_and_escapes(self):
        obj = {**self.base, "note": '\\"' + "[{" * 100 + '\\\\"'}
        self.assert_invalid(self.run_obj(obj), "single edges array")

    def test_missing_file(self):
        self.assert_invalid(V.verify_dir(self.directory, self.cfg), "cannot read")

    def test_symlink_directory_and_fifo(self):
        path = self.directory / "certificate.json"
        target = self.directory / "real.json"
        target.write_text(json.dumps(self.base))
        path.symlink_to(target)
        self.assert_invalid(V.verify_dir(self.directory, self.cfg))
        path.unlink()
        path.mkdir()
        self.assert_invalid(V.verify_dir(self.directory, self.cfg))
        path.rmdir()
        os.mkfifo(path)
        self.assert_invalid(V.verify_dir(self.directory, self.cfg))

    def test_messages_do_not_echo_input(self):
        marker = "private-marker-<script>"
        result = self.run_obj({**self.base, marker: marker})
        self.assert_invalid(result)
        self.assertNotIn(marker, json.dumps(result))

    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-I", "-B", str(HERE / "verify.py"), *args],
                              capture_output=True, timeout=10)

    def test_cli_contract_and_determinism(self):
        self.run_obj(self.base)
        first = self.run_cli(str(self.directory))
        second = self.run_cli(str(self.directory))
        self.assertEqual(first.stdout, second.stdout)
        for proc in (first, second):
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(proc.stderr, b"")
            self.assertEqual(len(proc.stdout.splitlines()), 1)
            result = json.loads(proc.stdout)
            self.assertEqual(set(result), {"valid", "score", "canonical_hash", "message"})
            self.assertTrue(result["valid"])
            self.assertEqual(result["score"], "272")
        self.run_bytes(b"[" * 2000 + b"]" * 2000)
        proc = self.run_cli(str(self.directory))
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stderr, b"")
        self.assertEqual(len(proc.stdout.splitlines()), 1)
        self.assert_invalid(json.loads(proc.stdout), "depth limit")

    def test_cli_usage_error(self):
        proc = self.run_cli()
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stderr, b"")
        self.assertEqual(len(proc.stdout.splitlines()), 1)
        self.assert_invalid(json.loads(proc.stdout), "usage")

    def test_source_uses_only_allowed_operations(self):
        tree = ast.parse((HERE / "verify.py").read_text())
        imported, called = set(), set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                imported.add((node.module or "").split(".")[0])
            elif isinstance(node, ast.Call):
                called.add(node.func.id if isinstance(node.func, ast.Name)
                           else getattr(node.func, "attr", ""))
        self.assertLessEqual(imported, {"__future__", "hashlib", "json", "os", "stat", "sys",
                                        "tomllib", "collections", "pathlib"})
        self.assertFalse(called & {"eval", "exec", "compile", "__import__", "literal_eval",
                                   "system", "popen", "spawn", "fork"})


if __name__ == "__main__":
    unittest.main()
