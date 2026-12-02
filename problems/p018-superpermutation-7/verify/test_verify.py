"""Construction checks for p018: exact coverage, strict input, and canonical form."""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import itertools
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SPEC = importlib.util.spec_from_file_location("p018_verify", HERE / "verify.py")
V = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(V)
BASE_HASH = "8ad308d4d5e96fc5955e177af01c207c1554409337da05020bb5ae6fe5c495b4"


class VerifyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = V.load_config(ROOT / "problem.toml")
        cls.baseline = json.loads((ROOT / "baseline/certificate.json").read_bytes())["word"]

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.directory = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def run_bytes(self, data):
        (self.directory / "certificate.json").write_bytes(data)
        return V.verify_dir(self.directory, self.cfg)

    def run_text(self, text):
        return self.run_bytes(text.encode("utf-8"))

    def run_word(self, word):
        return self.run_text(json.dumps({"word": word}, separators=(",", ":")))

    def assertInvalid(self, result, fragment=""):
        self.assertIs(result["valid"], False, result)
        self.assertIsNone(result["score"])
        self.assertIsNone(result["canonical_hash"])
        self.assertIn(fragment, result["message"])

    def test_baseline_reproduces_public_record(self):
        with open(ROOT / "problem.toml", "rb") as stream:
            meta = tomllib.load(stream)
        result = V.verify_dir(ROOT / "baseline", self.cfg)
        self.assertIs(result["valid"], True, result)
        self.assertEqual(result["score"], meta["baseline_score"])
        self.assertEqual(result["canonical_hash"], BASE_HASH)
        self.assertEqual(meta["epsilon"], "1")
        self.assertEqual(meta["epsilon_mode"], "absolute")

    def test_baseline_independent_permutation_enumeration(self):
        targets = set(itertools.permutations(range(1, 8)))
        windows = [tuple(self.baseline[i:i+7]) for i in range(len(self.baseline)-6)]
        hits = [window for window in windows if window in targets]
        self.assertEqual(len(windows), 5899)
        self.assertEqual(set(hits), targets)
        self.assertEqual(len(hits), 5040)
        self.assertEqual(len(windows)-len(hits), 859)

    def test_reference_canonical_hash_from_statement(self):
        def relabel(word):
            seen = []
            result = []
            for value in word:
                if value not in seen:
                    seen.append(value)
                result.append(seen.index(value)+1)
            return result
        canonical = min(relabel(self.baseline), relabel(list(reversed(self.baseline))))
        blob = ('{"word":[' + ','.join(map(str, canonical)) + ']}').encode('ascii')
        self.assertEqual(hashlib.sha256(blob).hexdigest(), BASE_HASH)

    def test_relabelled_reversed_certificates_have_same_hash(self):
        for labels in ([7, 6, 5, 4, 3, 2, 1], [4, 1, 7, 3, 2, 6, 5]):
            renamed = [labels[symbol-1] for symbol in self.baseline]
            for word in (renamed, list(reversed(renamed))):
                with self.subTest(labels=labels, reversed=word is not renamed):
                    result = self.run_word(word)
                    self.assertIs(result["valid"], True, result)
                    self.assertEqual(result["score"], "5905")
                    self.assertEqual(result["canonical_hash"], BASE_HASH)

    def test_repeated_runs_and_json_formatting_are_deterministic(self):
        first = self.run_word(self.baseline)
        self.assertEqual(first, self.run_word(self.baseline))
        self.assertEqual(first, self.run_text(json.dumps({"word": self.baseline}, indent=2)))
        escaped_key = '{"\\u0077ord":' + json.dumps(self.baseline) + '}'
        self.assertEqual(first, self.run_text(escaped_key))

    def test_key_order_for_invalid_extra_keys(self):
        # A valid certificate has only one key, so its key ordering is unique.
        pairs = [("word", self.baseline), ("a", "x"), ("b", 1)]
        results = [self.run_text(json.dumps(dict(order))) for order in itertools.permutations(pairs)]
        for result in results:
            self.assertInvalid(result, "single word array")
            self.assertEqual(result, results[0])

    def test_extra_symbols_and_repeated_permutations_are_allowed(self):
        word = self.baseline + self.baseline
        result = self.run_word(word)
        self.assertIs(result["valid"], True, result)
        self.assertEqual(result["score"], str(len(word)))
        self.assertNotEqual(result["canonical_hash"], BASE_HASH)

    def test_maximum_legal_word_and_file_size(self):
        word = self.baseline + [1] * (self.cfg["max_length"]-len(self.baseline))
        data = json.dumps({"word": word}, separators=(",", ":")).encode("ascii")
        data += b" " * (self.cfg["max_certificate_bytes"] - len(data))
        self.assertEqual(len(data), self.cfg["max_certificate_bytes"])
        result = self.run_bytes(data)
        self.assertIs(result["valid"], True, result)
        self.assertEqual(result["score"], str(self.cfg["max_length"]))

    def test_word_length_one_above_limit(self):
        word = self.baseline + [1] * (self.cfg["max_length"]+1-len(self.baseline))
        self.assertInvalid(self.run_word(word), "length limit")

    def test_file_one_byte_above_limit(self):
        self.assertInvalid(self.run_bytes(b" " * (self.cfg["max_certificate_bytes"]+1)), "byte limit")

    def test_missing_last_symbol_does_not_wrap(self):
        word = self.baseline[:-1]
        targets = set(itertools.permutations(range(1, 8)))
        present = {tuple(word[i:i+7]) for i in range(len(word)-6)}
        self.assertEqual(targets-present, {(7, 6, 5, 3, 4, 2, 1)})
        self.assertInvalid(self.run_word(word), "does not cover")

    def test_no_coverage_or_empty_word(self):
        for word in ([], [1, 2, 3], list(range(1, 8)), list(range(1, 8))*1000):
            with self.subTest(length=len(word)):
                self.assertInvalid(self.run_word(word), "does not cover")

    def test_wrong_root_shape_or_word_type(self):
        for obj in ({}, [], None, True, "1234567", 7, {"word": "1234567"},
                    {"word": None}, {"word": {}}, {"word": self.baseline, "n": 7}):
            with self.subTest(type=type(obj).__name__):
                self.assertInvalid(self.run_text(json.dumps(obj)), "single word array")

    def test_boolean_and_other_noninteger_symbols(self):
        for symbol in (True, False, None, "1", 1.0, 1.5, [], {}):
            with self.subTest(symbol=repr(symbol)):
                self.assertInvalid(self.run_word([symbol]+self.baseline[1:]))

    def test_out_of_alphabet_symbols(self):
        for value in (-1, 0, 8, 999999999999999999):
            self.assertInvalid(self.run_word([value]+self.baseline[1:]), "integer from 1 through 7")

    def test_integer_token_budget(self):
        for token in ("9"*19, "-"+"9"*19, "9"*5000):
            self.assertInvalid(self.run_text('{"word":['+token+']}'), "digit limit")
        self.assertInvalid(self.run_text('{"word":['+"9"*18+']}'), "integer from 1 through 7")

    def test_float_exponent_and_nonfinite_constants(self):
        for token in ("1.0", "1e0", "1E+0", "-0.0", "NaN", "Infinity", "-Infinity"):
            self.assertInvalid(self.run_text('{"word":['+token+']}'), "integer symbols")

    def test_duplicate_keys_including_escaped_name(self):
        body = json.dumps(self.baseline)
        for key in ('word', '\\u0077ord'):
            self.assertInvalid(self.run_text('{"word":[],"'+key+'":'+body+'}'), "duplicate object key")

    def test_malformed_json_empty_file_and_encoding(self):
        for data in (b"", b"{", b'{"word":[1,]}', b"{'word':[]}", b'{"word":[]}{}',
                     b'{"word":[01]}', b'{"word":[+1]}', b'{}\x00', b'\xef\xbb\xbf{}'):
            self.assertInvalid(self.run_bytes(data), "parse")
        self.assertInvalid(self.run_bytes(b"\xff\xfe{}"), "UTF-8")

    def test_depth_two_is_allowed_and_three_is_rejected(self):
        self.assertTrue(self.run_word(self.baseline)["valid"])
        self.assertInvalid(self.run_text('{"word":[[1]]}'), "depth limit")
        self.assertInvalid(self.run_text('{"word":[{}]}'), "depth limit")

    def test_both_reviews_deep_nesting_cases(self):
        for depth in (1200, 2000, 30000):
            self.assertInvalid(self.run_text('{"word":'+'['*depth+'1'+']'*depth+'}'), "depth limit")

    def test_depth_ignores_strings_and_escapes(self):
        for text in ('['*2000, '\\"[[[[{{}}]]]]', '\\'*100+'"[{{', '"\\"[[['):
            body = json.dumps({"word": self.baseline, "note": text})
            self.assertInvalid(self.run_text(body), "single word array")
        self.assertInvalid(self.run_text('{"word":["]\\\"[\\\\{"]}'), "integer from 1 through 7")

    def test_missing_file(self):
        self.assertInvalid(V.verify_dir(self.directory, self.cfg), "cannot open")

    def test_symlink_directory_and_fifo_rejected(self):
        target = self.directory / "real.json"
        target.write_bytes((ROOT / "baseline/certificate.json").read_bytes())
        path = self.directory / "certificate.json"
        path.symlink_to(target)
        self.assertInvalid(V.verify_dir(self.directory, self.cfg), "symlinks")
        path.unlink()
        path.mkdir()
        self.assertInvalid(V.verify_dir(self.directory, self.cfg))
        path.rmdir()
        if hasattr(os, "mkfifo"):
            os.mkfifo(path)
            self.assertInvalid(V.verify_dir(self.directory, self.cfg), "regular file")

    def test_errors_do_not_echo_certificate_text(self):
        marker = "PRIVATE-MARKER-<script>"
        for text in (json.dumps({marker: self.baseline}), json.dumps({"word": [marker]}),
                     '{"'+marker+'":[],"'+marker+'":[]}'):
            result = self.run_text(text)
            self.assertInvalid(result)
            self.assertNotIn(marker, result["message"])

    def run_cli(self, *args, script=None):
        return subprocess.run([sys.executable, "-I", "-B", str(script or HERE / "verify.py"), *args],
                              capture_output=True, timeout=5)

    def test_cli_valid_and_invalid_are_one_json_line(self):
        results = []
        for data in ((ROOT / "baseline/certificate.json").read_bytes(),)*2 + (b'{"word":[]}',):
            (self.directory / "certificate.json").write_bytes(data)
            proc = self.run_cli(str(self.directory))
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(proc.stderr, b"")
            self.assertEqual(len(proc.stdout.splitlines()), 1)
            result = json.loads(proc.stdout)
            self.assertEqual(set(result), {"valid", "score", "canonical_hash", "message"})
            results.append(result)
        self.assertTrue(results[0]["valid"])
        self.assertEqual(results[0], results[1])
        self.assertInvalid(results[2])

    def test_cli_usage_error(self):
        for args in ((), ("a", "b")):
            proc = self.run_cli(*args)
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(proc.stderr, b"")
            self.assertEqual(len(proc.stdout.splitlines()), 1)
            self.assertInvalid(json.loads(proc.stdout), "usage")

    def test_config_lookup_in_docker_layout(self):
        image = self.directory / "image"
        image.mkdir()
        shutil.copyfile(HERE / "verify.py", image / "verify.py")
        shutil.copyfile(ROOT / "problem.toml", image / "problem.toml")
        proc = self.run_cli(str(ROOT / "baseline"), script=image / "verify.py")
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(json.loads(proc.stdout)["canonical_hash"], BASE_HASH)
        self.assertEqual(proc.stderr, b"")

    def test_verifier_has_only_stdlib_and_no_execution(self):
        tree = ast.parse((HERE / "verify.py").read_text())
        imports, calls = set(), set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.update(item.name.split('.')[0] for item in node.names)
            elif isinstance(node, ast.ImportFrom):
                imports.add(node.module.split('.')[0])
            elif isinstance(node, ast.Call):
                calls.add(node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", ""))
        self.assertLessEqual(imports, {"__future__", "hashlib", "json", "os", "pathlib", "stat",
                                     "sys", "tomllib", "math"})
        self.assertFalse(calls & {"eval", "exec", "compile", "__import__", "system", "popen"})


if __name__ == "__main__":
    unittest.main()
