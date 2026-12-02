#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Verify linear superpermutations of the seven symbols 1..7.

Based on the proposal draft: bounded input, exact coverage, and canonical
first-occurrence relabelling in both orientations. Input is data only.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import tomllib
from math import factorial


class Invalid(Exception):
    """Fixed error messages only; never include certificate contents."""


def find_problem_toml() -> Path:
    here = Path(__file__).resolve().parent
    for candidate in (here / "problem.toml", here.parent / "problem.toml"):
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("problem.toml not found")


def load_config(path: Path | None = None) -> dict:
    with open(path or find_problem_toml(), "rb") as stream:
        config = tomllib.load(stream)
    params = config["params"]
    if type(params["alphabet_size"]) is not int or params["alphabet_size"] != 7:
        raise ValueError("alphabet_size must be seven")
    budgets = {"max_certificate_bytes": (config["max_certificate_bytes"], 1, 262144),
               "max_length": (params["max_length"], 7, 32768),
               "max_json_depth": (params["max_json_depth"], 2, 2),
               "max_integer_digits": (params["max_integer_digits"], 1, 18)}
    result = {"alphabet_size": 7}
    for key, (value, lower, upper) in budgets.items():
        if type(value) is not int or not lower <= value <= upper:
            raise ValueError("invalid input budget")
        result[key] = value
    return result


def read_certificate(directory: str | os.PathLike, limit: int) -> bytes:
    path = Path(directory) / "certificate.json"
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags)
    except OSError:
        raise Invalid("cannot open certificate.json; symlinks are not allowed") from None
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise Invalid("certificate.json must be a regular file")
        if info.st_size > limit:
            raise Invalid("certificate exceeds the byte limit")
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise Invalid("certificate exceeds the byte limit")
    return data


def check_depth(text: str, limit: int) -> None:
    """Apply the container budget before JSON parsing; ignore quoted brackets."""
    depth = 0
    in_string = escaped = False
    for char in text:
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
        elif char == '"':
            in_string = True
        elif char in "[{":
            depth += 1
            if depth > limit:
                raise Invalid("JSON exceeds the container depth limit")
        elif char in "]}":
            depth -= 1
            if depth < 0:
                raise Invalid("cannot parse certificate JSON")


def unique_keys(pairs: list) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise Invalid("duplicate object key")
        result[key] = value
    return result


def reject_number(_text: str):
    raise Invalid("expected integer symbols; floats and nonfinite constants are not allowed")


def strict_json(data: bytes, cfg: dict):
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise Invalid("certificate.json must be UTF-8") from None
    check_depth(text, cfg["max_json_depth"])

    def bounded_int(token: str) -> int:
        if len(token.lstrip("-")) > cfg["max_integer_digits"]:
            raise Invalid("integer token exceeds the digit limit")
        return int(token)

    try:
        return json.loads(text, object_pairs_hook=unique_keys, parse_int=bounded_int,
                          parse_float=reject_number, parse_constant=reject_number)
    except (ValueError, RecursionError):
        raise Invalid("cannot parse certificate JSON") from None


def first_occurrence_labels(word: bytes) -> bytes:
    """Name the first symbol 1, the next unseen symbol 2, and so on."""
    labels = {}
    return bytes(labels.setdefault(symbol, len(labels) + 1) for symbol in word)


def check_certificate(obj, cfg: dict) -> tuple[str, dict]:
    if type(obj) is not dict or set(obj) != {"word"} or type(obj["word"]) is not list:
        raise Invalid("expected a single word array")
    symbols = obj["word"]
    if len(symbols) > cfg["max_length"]:
        raise Invalid("word exceeds the input length limit")
    n = cfg["alphabet_size"]
    if any(type(symbol) is not int or not 1 <= symbol <= n for symbol in symbols):
        raise Invalid("each symbol must be an integer from 1 through 7")
    word = bytes(symbols)
    covered = set()
    for start in range(len(word) - n + 1):
        window = word[start:start + n]
        if len(set(window)) == n:
            covered.add(window)
    if len(covered) != factorial(n):
        raise Invalid("word does not cover all seven-symbol permutations")
    canonical = min(first_occurrence_labels(word), first_occurrence_labels(word[::-1]))
    return str(len(word)), {"word": list(canonical)}


def verify_bytes(data: bytes, cfg: dict) -> dict:
    if len(data) > cfg["max_certificate_bytes"]:
        raise Invalid("certificate exceeds the byte limit")
    score, canonical = check_certificate(strict_json(data, cfg), cfg)
    encoded = json.dumps(canonical, sort_keys=True, ensure_ascii=True,
                         separators=(",", ":")).encode("ascii")
    return {"valid": True, "score": score,
            "canonical_hash": hashlib.sha256(encoded).hexdigest(), "message": "ok"}


def invalid(message: str) -> dict:
    return {"valid": False, "score": None, "canonical_hash": None, "message": message}


def verify_dir(directory: str | os.PathLike, cfg: dict) -> dict:
    try:
        return verify_bytes(read_certificate(directory, cfg["max_certificate_bytes"]), cfg)
    except Invalid as error:
        return invalid(str(error))
    except (ValueError, OSError, RecursionError, MemoryError):
        return invalid("cannot read or parse certificate")
    except Exception:
        return invalid("internal verifier error")


def emit(result: dict) -> None:
    sys.stdout.buffer.write(json.dumps(result, separators=(",", ":")).encode("ascii") + b"\n")
    sys.stdout.buffer.flush()


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        emit(invalid("usage: python verify.py <shot_dir>"))
        return 2
    try:
        cfg = load_config()
    except Exception:
        emit(invalid("invalid verifier configuration"))
        return 2
    emit(verify_dir(argv[1], cfg))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
