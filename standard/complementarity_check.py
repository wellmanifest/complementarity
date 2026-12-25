#!/usr/bin/env python3
"""Validator and deterministic replay engine for wellmanifest.complementarity/relation/v1."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

SCHEMA_PATH = (
    Path(__file__).resolve().parents[1] / "schemas/complementarity-relation.schema.json"
)
SHA40 = re.compile(r"\A[0-9a-f]{40}\Z")
DIGEST = re.compile(r"\Asha256:[0-9a-f]{64}\Z")


def _canonical_digest(record: dict[str, Any]) -> str:
    payload = json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return "sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def load_strict_json(path: Path) -> dict[str, Any]:
    """Load JSON rejecting duplicate keys and non-finite constants."""

    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate JSON key: {key}")
            result[key] = value
        return result

    def reject_constant(token: str) -> Any:
        raise ValueError(f"invalid JSON constant: {token}")

    data = json.loads(
        path.read_text(encoding="utf-8"),
        object_pairs_hook=unique_object,
        parse_constant=reject_constant,
    )
    if not isinstance(data, dict):
        raise ValueError("relation document must be a JSON object")
    return data


def validate_relation(
    record: dict[str, Any],
    *,
    schema_path: Path = SCHEMA_PATH,
) -> list[dict[str, str]]:
    """Validate one contextual complementarity relation fail-closed."""
    findings: list[dict[str, str]] = []
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    errors = sorted(
        Draft202012Validator(schema).iter_errors(record),
        key=lambda err: list(err.path),
    )
    if errors:
        return [
            {"code": "COMP-001", "detail": f"schema violation: {err.message}"}
            for err in errors
        ]

    if record.get("executionAuthorized") is not False:
        findings.append({
            "code": "COMP-005",
            "detail": "executionAuthorized must remain false",
        })

    status = record["status"]
    relation_type = record["relationType"]
    evidence = record["evidence"]
    mapping = record["sourceMapping"]

    if status == "proven":
        if evidence is None:
            findings.append({
                "code": "COMP-002",
                "detail": "proven relation requires pinned trial evidence",
            })
        elif evidence["verifiedBy"] == evidence["producer"]:
            findings.append({
                "code": "COMP-002",
                "detail": "proven relation requires independent verification (verifiedBy != producer)",
            })
        elif evidence["replayable"] is not True:
            findings.append({
                "code": "COMP-002",
                "detail": "proven relation evidence must be replayable",
            })
        if relation_type == "unknown":
            findings.append({
                "code": "COMP-002",
                "detail": "proven relation cannot have relationType='unknown'",
            })
    elif status == "unknown" and relation_type != "unknown":
        findings.append({
            "code": "COMP-003",
            "detail": "unknown status requires relationType='unknown' to prevent unproven claims",
        })

    if mapping["status"] == "resolved" and not (
        isinstance(mapping["revision"], str) and SHA40.fullmatch(mapping["revision"])
    ):
        findings.append({
            "code": "COMP-004",
            "detail": "resolved sourceMapping requires a 40-char commit revision",
        })
    if mapping["status"] == "unknown" and mapping["revision"] is not None:
        findings.append({
            "code": "COMP-004",
            "detail": "unknown sourceMapping must set revision to null",
        })

    return findings


def replay_relations(
    records: Sequence[dict[str, Any]],
    *,
    schema_path: Path = SCHEMA_PATH,
) -> dict[str, Any]:
    """Deterministically replay relation records with dedupe and conflict refusal."""
    seen_by_key: dict[tuple[str, str], tuple[str, dict[str, Any]]] = {}
    deduplicated = 0
    for record in records:
        findings = validate_relation(record, schema_path=schema_path)
        if findings:
            raise ValueError(f"{findings[0]['code']}: {findings[0]['detail']}")
        key = (record["relationId"], record["context"]["task"])
        digest = _canonical_digest(record)
        existing = seen_by_key.get(key)
        if existing is None:
            seen_by_key[key] = (digest, record)
        elif existing[0] == digest:
            deduplicated += 1
        else:
            raise ValueError(
                f"COMP-006: conflicting replay record for {record['relationId']} in task {record['context']['task']}"
            )
    ordered = [seen_by_key[k][1] for k in sorted(seen_by_key)]
    return {
        "schema": "wellmanifest.complementarity/replay-result/v1",
        "ok": True,
        "acceptedCount": len(ordered),
        "deduplicatedCount": deduplicated,
        "relations": ordered,
        "executionAuthorized": False,
    }
