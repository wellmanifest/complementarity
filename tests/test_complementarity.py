"""Contract and replay tests for wellmanifest/complementarity (comp-std-01)."""

from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "standard"))

from complementarity_check import (
    load_strict_json,
    replay_relations,
    validate_relation,
)


def _example() -> dict:
    return json.loads((ROOT / "examples/valid-relation.json").read_text(encoding="utf-8"))


def _codes(record: dict) -> set[str]:
    return {item["code"] for item in validate_relation(record)}


class ComplementarityContractTests(unittest.TestCase):
    def test_valid_proven_relation_and_honest_unknown_mapping(self) -> None:
        self.assertEqual(validate_relation(_example()), [])

    def test_unknown_relation_without_evidence_is_valid(self) -> None:
        record = _example()
        record["status"] = "unknown"
        record["relationType"] = "unknown"
        record["evidence"] = None
        self.assertEqual(validate_relation(record), [])

    def test_proven_requires_independent_replayable_evidence(self) -> None:
        no_ev = _example()
        no_ev["evidence"] = None
        self.assertIn("COMP-002", _codes(no_ev))

        self_ver = _example()
        self_ver["evidence"]["verifiedBy"] = self_ver["evidence"]["producer"]
        self.assertIn("COMP-002", _codes(self_ver))

        not_replay = _example()
        not_replay["evidence"]["replayable"] = False
        self.assertIn("COMP-002", _codes(not_replay))

        bad_type = _example()
        bad_type["relationType"] = "unknown"
        self.assertIn("COMP-002", _codes(bad_type))

    def test_unknown_status_forbids_hallucinated_relation_type(self) -> None:
        bad = _example()
        bad["status"] = "unknown"
        bad["relationType"] = "complements"
        self.assertIn("COMP-003", _codes(bad))

    def test_source_mapping_and_authority_boundaries(self) -> None:
        missing_rev = _example()
        missing_rev["sourceMapping"] = {
            "repository": "semcod/complementarity",
            "status": "resolved",
            "revision": None,
        }
        self.assertIn("COMP-004", _codes(missing_rev))

        fake_rev = _example()
        fake_rev["sourceMapping"] = {
            "repository": "semcod/complementarity",
            "status": "unknown",
            "revision": "a" * 40,
        }
        self.assertIn("COMP-004", _codes(fake_rev))

        auth = _example()
        auth["executionAuthorized"] = True
        self.assertIn("COMP-001", _codes(auth))

    def test_internal_replay_deduplicates_and_rejects_conflict(self) -> None:
        rec = _example()
        result = replay_relations([rec, copy.deepcopy(rec)])
        self.assertEqual(result["acceptedCount"], 1)
        self.assertEqual(result["deduplicatedCount"], 1)
        self.assertIs(result["executionAuthorized"], False)

        conflicting = copy.deepcopy(rec)
        conflicting["evidence"]["artifactDigest"] = "sha256:" + "3" * 64
        with self.assertRaisesRegex(ValueError, "COMP-006"):
            replay_relations([rec, conflicting])

    def test_strict_json_rejects_duplicate_keys(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "dup.json"
            p.write_text('{"relationId":"a","relationId":"b"}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
                load_strict_json(p)


if __name__ == "__main__":
    unittest.main()
