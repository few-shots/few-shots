#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Verify a connected simple cubic graph of girth exactly 13.

Based on pedestrian6's draft in few-shots/few-shots#66. Only fixed,
verifier-authored messages may be returned; certificate data is never executed.
"""

from __future__ import annotations

import hashlib
import json
import os
import stat
import sys
import tomllib
from collections import deque
from pathlib import Path


class Invalid(ValueError):
    """A certificate error with a fixed, input-independent message."""


def load_config(path: Path | None = None) -> dict:
    here = Path(__file__).resolve().parent
    if path is None:
        path = here / "problem.toml"
        if not path.is_file():
            path = here.parent / "problem.toml"
    with open(path, "rb") as stream:
        data = tomllib.load(stream)
    cfg = dict(data["params"])
    cfg["max_certificate_bytes"] = data["max_certificate_bytes"]
    for key, lo, hi in (
        ("degree", 3, 3), ("girth", 13, 13), ("max_vertices", 4, 1024),
        ("max_json_depth", 3, 8), ("max_integer_digits", 4, 4),
        ("max_certificate_bytes", 1, 131072),
    ):
        if type(cfg.get(key)) is not int or not lo <= cfg[key] <= hi:
            raise ValueError("invalid verifier configuration")
    return cfg


def unique_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise Invalid("duplicate object key")
        obj[key] = value
    return obj


def reject_number(_):
    raise Invalid("only integer vertex labels are allowed")


def check_depth(text: str, limit: int) -> None:
    """Bound container nesting before the recursive JSON parser is entered."""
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
                raise Invalid("JSON nesting exceeds the depth limit")
        elif char in "]}":
            depth -= 1
            if depth < 0:
                raise Invalid("invalid JSON container nesting")
    # The JSON decoder checks matching bracket types and all other syntax.


def strict_json(data: bytes, cfg: dict):
    if len(data) > cfg["max_certificate_bytes"]:
        raise Invalid("certificate exceeds the byte limit")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise Invalid("certificate must be UTF-8 JSON") from None
    check_depth(text, cfg["max_json_depth"])

    def bounded_int(token):
        if len(token.lstrip("-")) > cfg["max_integer_digits"]:
            raise Invalid("integer token exceeds the digit limit")
        return int(token)

    try:
        return json.loads(text, object_pairs_hook=unique_keys,
                          parse_int=bounded_int, parse_float=reject_number,
                          parse_constant=reject_number)
    except Invalid:
        raise
    except (ValueError, RecursionError):
        raise Invalid("cannot parse certificate JSON") from None


def read_certificate(directory, limit: int) -> bytes:
    fd = os.open(Path(directory) / "certificate.json",
                 os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
            raise Invalid("expected a regular file within the byte limit")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            data = stream.read(limit + 1)
    finally:
        os.close(fd)
    if len(data) > limit:
        raise Invalid("certificate exceeds the byte limit")
    return data


def graph(obj, cfg: dict):
    if type(obj) is not dict or set(obj) != {"edges"} or type(obj["edges"]) is not list:
        raise Invalid("expected a single edges array")
    raw = obj["edges"]
    # In a cubic graph, 2m = 3n. Bound n before allocating vertex arrays.
    n, rem = divmod(2 * len(raw), cfg["degree"])
    if rem or not 4 <= n <= cfg["max_vertices"]:
        raise Invalid("edge count incompatible with a supported cubic graph")
    adj = [set() for _ in range(n)]
    edges = []
    for pair in raw:
        if type(pair) is not list or len(pair) != 2:
            raise Invalid("each edge must be an array of two integers")
        u, v = pair
        if any(type(x) is not int or not 0 <= x < n for x in pair):
            raise Invalid("vertex labels must be integers in range")
        if u == v or v in adj[u]:
            raise Invalid("loops and duplicate edges are forbidden")
        adj[u].add(v)
        adj[v].add(u)
        edges.append((min(u, v), max(u, v)))
    if any(len(neighbors) != cfg["degree"] for neighbors in adj):
        raise Invalid("every vertex must have degree three")
    return adj, sorted(edges)


def check_girth(adj, edges):
    seen = {0}
    queue = deque([0])
    while queue:
        for v in adj[queue.popleft()]:
            if v not in seen:
                seen.add(v)
                queue.append(v)
    if len(seen) != len(adj):
        raise Invalid("graph must be connected")

    has_thirteen = False
    for source, target in edges:
        dist = {source: 0}
        queue = deque([source])
        while queue:
            u = queue.popleft()
            step = dist[u] + 1
            for v in adj[u]:
                if (u == source and v == target) or (u == target and v == source):
                    continue
                if v in dist:
                    continue
                dist[v] = step
                if v == target:
                    if step < 12:
                        raise Invalid("a cycle is shorter than thirteen")
                    has_thirteen = True
                elif step < 12:
                    queue.append(v)
    if not has_thirteen:
        raise Invalid("graph must contain a cycle of length thirteen")


def verify_bytes(data: bytes, cfg: dict) -> dict:
    adj, edges = graph(strict_json(data, cfg), cfg)
    check_girth(adj, edges)
    encoded = json.dumps({"edges": edges}, sort_keys=True, ensure_ascii=True,
                         separators=(",", ":")).encode("ascii")
    return {"valid": True, "score": str(len(adj)),
            "canonical_hash": hashlib.sha256(encoded).hexdigest(), "message": "ok"}


def invalid(message: str) -> dict:
    return {"valid": False, "score": None, "canonical_hash": None, "message": message}


def verify_dir(directory, cfg: dict) -> dict:
    try:
        return verify_bytes(read_certificate(directory, cfg["max_certificate_bytes"]), cfg)
    except Invalid as error:
        return invalid(str(error))
    except (OSError, ValueError, RecursionError):
        return invalid("cannot read or parse certificate")
    except MemoryError:
        return invalid("certificate exceeds resource limits")
    except Exception:
        return invalid("internal verifier error")


def emit(result: dict) -> None:
    print(json.dumps(result, ensure_ascii=True, separators=(",", ":")))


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
