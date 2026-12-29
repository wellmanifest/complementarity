# SPDX-License-Identifier: Apache-2.0
"""Tests for operations/dockuri.json read-only catalog manifest and live invocations."""

from __future__ import annotations

import copy
import importlib.util
import inspect
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "operations" / "dockuri.json"
SECRET_PATTERN = re.compile(
    r"(?:"
    + "gh" + r"p_|"
    + "github_" + r"pat_|"
    + "sk" + r"-[A-Za-z0-9_-]{12,}|"
    + "AK" + r"IA[0-9A-Z]{16}|"
    + "PRIV" + r"ATE KEY|"
    + r"bearer\s+[A-Za-z0-9._-]{16,})",
    re.IGNORECASE,
)


def _load_strict(path: Path) -> dict:
    def unique_object(pairs: list[tuple[str, object]]) -> dict:
        result: dict = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate JSON key: {key}")
            result[key] = value
        return result

    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)


def _load_module_from_path(rel_path: str):
    path = ROOT / rel_path
    spec = importlib.util.spec_from_file_location(f"comp_manifest_{path.stem}", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class ComplementarityDockuriManifestTests(unittest.TestCase):
    def _assert_closed_schema(self, schema: object, path: str) -> None:
        self.assertIsInstance(schema, dict, f"{path}: schema must be an object")
        assert isinstance(schema, dict)
        if "anyOf" in schema:
            branches = schema["anyOf"]
            self.assertIsInstance(branches, list, f"{path}.anyOf must be a list")
            self.assertTrue(branches, f"{path}.anyOf must be non-empty")
            for idx, branch in enumerate(branches):
                self._assert_closed_schema(branch, f"{path}.anyOf[{idx}]")
            return
        if "const" in schema:
            return
        stype = schema.get("type")
        if stype == "object":
            additional = schema.get("additionalProperties")
            self.assertIsNot(additional, True, f"{path}: additionalProperties=true is open")
            props = schema.get("properties")
            if isinstance(props, dict) and props:
                for key, sub in props.items():
                    self._assert_closed_schema(sub, f"{path}.properties.{key}")
            else:
                self.assertTrue(
                    additional is False or (isinstance(additional, dict) and bool(additional)),
                    f"{path}: object schema needs closed properties or typed additionalProperties",
                )
            if isinstance(additional, dict):
                self.assertTrue(additional, f"{path}: empty additionalProperties object is open")
        elif stype == "array":
            items = schema.get("items")
            self.assertIsInstance(items, dict, f"{path}: array schema requires items object")
            self._assert_closed_schema(items, f"{path}.items")
        else:
            self.assertIsNotNone(stype, f"{path}: schema must declare type, const, or anyOf")

    def test_manifest_is_closed_read_only_and_secret_free(self) -> None:
        raw_text = MANIFEST_PATH.read_text(encoding="utf-8")
        self.assertIsNone(SECRET_PATTERN.search(raw_text))

        manifest = _load_strict(MANIFEST_PATH)
        self.assertEqual(manifest["schema"], "wellmanifest.dockuri/manifest/v1")
        self.assertEqual(manifest["app"], "wellmanifest-complementarity")
        self.assertEqual(manifest["repository"], "https://github.com/wellmanifest/complementarity")
        self.assertEqual(manifest["authority"], "catalog_only_no_execution_grant")
        self.assertIs(manifest["grants_execution_authority"], False)

        ops = manifest["operations"]
        self.assertEqual(len(ops), 3)
        ids = [op["id"] for op in ops]
        uris = [op["uri"] for op in ops]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(uris), len(set(uris)))

        for op in ops:
            self.assertTrue(op["uri"].startswith("proc://wellmanifest-complementarity/"))
            self.assertTrue(op["uri"].endswith("/v1"))
            self.assertTrue(op["effects"])
            self.assertTrue(set(op["effects"]).issubset({"pure", "read"}))
            self.assertEqual(op["inputSchema"]["type"], "object")
            self.assertIs(op["inputSchema"]["additionalProperties"], False)
            self._assert_closed_schema(op["outputSchema"], f"{op['id']}.outputSchema")

        replay_op = next(op for op in ops if op["id"] == "replay_complementarity_relations")
        self.assertIs(replay_op["outputSchema"]["additionalProperties"], False)
        self.assertIs(replay_op["outputSchema"]["properties"]["executionAuthorized"]["const"], False)

    def test_all_three_runtime_refs_resolve_match_signatures_and_invoke(self) -> None:
        manifest = _load_strict(MANIFEST_PATH)
        ops_by_id = {op["id"]: op for op in manifest["operations"]}
        resolved: dict[str, object] = {}
        for op in manifest["operations"]:
            rel_path, symbol = op["runtimeRef"].split(":", 1)
            self.assertTrue(rel_path.startswith("standard/"), rel_path)
            module = _load_module_from_path(rel_path)
            target = getattr(module, symbol, None)
            self.assertTrue(callable(target), f"{op['runtimeRef']} is not callable")
            params = set(inspect.signature(target).parameters)
            declared = set(op["inputSchema"]["properties"])
            required = set(op["inputSchema"]["required"])
            self.assertTrue(required.issubset(params))
            self.assertTrue(declared.issubset(params))
            resolved[op["id"]] = target

        load_fn = resolved["load_complementarity_json"]
        validate_fn = resolved["validate_complementarity_relation"]
        replay_fn = resolved["replay_complementarity_relations"]
        assert callable(load_fn) and callable(validate_fn) and callable(replay_fn)

        rec = load_fn(ROOT / "examples" / "valid-relation.json")
        self.assertIsInstance(rec, dict)
        self.assertIs(rec["executionAuthorized"], False)

        self.assertEqual(validate_fn(rec), [])
        bad_findings = validate_fn({})
        self.assertTrue(bad_findings)
        finding_req = set(ops_by_id["validate_complementarity_relation"]["outputSchema"]["items"]["required"])
        for finding in bad_findings:
            self.assertEqual(set(finding), finding_req)

        replayed = replay_fn([rec, copy.deepcopy(rec)])
        self.assertEqual(replayed["schema"], "wellmanifest.complementarity/replay-result/v1")
        self.assertIs(replayed["ok"], True)
        self.assertEqual(replayed["acceptedCount"], 1)
        self.assertEqual(replayed["deduplicatedCount"], 1)
        self.assertIs(replayed["executionAuthorized"], False)


if __name__ == "__main__":
    unittest.main()
