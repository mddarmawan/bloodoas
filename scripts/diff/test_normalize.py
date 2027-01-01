#!/usr/bin/env python3
"""Unit tests for differential finding normalization and classification."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import normalize  # noqa: E402
import run  # noqa: E402


def oas_finding(oid, text, operation="POST", path="/orders"):
    return {
        "id": oid,
        "text": text,
        "level": 3,
        "operation": operation,
        "path": path,
    }


def bos_finding(rule, subject, method="post", path="/orders", response=None, field=None):
    finding = {
        "rule": rule,
        "severity": "error",
        "subject": subject,
        "method": method,
        "path": path,
        "field": field,
    }
    if response is not None:
        finding["response"] = response
    return finding


def oas_keys(finding):
    return [
        (entry["scope"], entry["family"], entry["target"])
        for entry in normalize.oasdiff_entries(finding)
    ]


def bos_keys(finding):
    return [
        (entry["scope"], entry["family"], entry["target"])
        for entry in normalize.blood_entries(finding)
    ]


class OasdiffBodyMappingTests(unittest.TestCase):
    def test_request_body_constraints_map_to_request_body_family(self):
        cases = [
            (
                "request-body-min-length-increased",
                "the request's body minLength was increased from `1` to `3`",
                "/search",
            ),
            (
                "request-body-min-properties-increased",
                "the request's body minProperties was increased to `2`",
                "/orders",
            ),
            (
                "request-body-max-items-decreased",
                "the request's body maxItems was decreased from `10` to `5`",
                "/search",
            ),
        ]
        for oid, text, path in cases:
            with self.subTest(oid=oid):
                keys = oas_keys(oas_finding(oid, text, path=path))
                self.assertEqual(
                    keys,
                    [(f"POST {path}", "request-body-constraint-tightened", "request:schema")],
                )

    def test_response_body_loosened_constraints_map_without_status(self):
        cases = [
            (
                "response-body-max-increased",
                "the response's body max was increased from `100.00` to `200.00`",
                "GET",
                "/score",
            ),
            (
                "response-body-min-decreased",
                "the response's body min was decreased from `10.00` to `5.00`",
                "GET",
                "/score",
            ),
            (
                "response-body-max-items-increased",
                "the response's body maxItems was increased from `10` to `20`",
                "POST",
                "/search",
            ),
            (
                "response-body-min-items-decreased",
                "the response's body minItems was decreased from `2` to `1`",
                "POST",
                "/search",
            ),
            (
                "response-body-multiple-of-changed",
                "the response's body multipleOf was changed from `5.00` to `1.00`",
                "GET",
                "/score",
            ),
            (
                "response-body-unique-items-unset",
                "the response's body uniqueItems was unset",
                "POST",
                "/search",
            ),
        ]
        for oid, text, method, path in cases:
            with self.subTest(oid=oid):
                keys = oas_keys(oas_finding(oid, text, operation=method, path=path))
                self.assertEqual(
                    keys,
                    [
                        (
                            f"{method} {path}",
                            "response-body-constraint-loosened",
                            "response:?:schema",
                        )
                    ],
                )

    def test_response_body_loosened_constraint_uses_status_when_present(self):
        keys = oas_keys(
            oas_finding(
                "response-body-min-length-decreased",
                "the response's body minLength was decreased from `3` to `1` "
                "for the status `201`",
            )
        )
        self.assertEqual(
            keys,
            [("POST /orders", "response-body-constraint-loosened", "response:201:schema")],
        )

    def test_nullability_checks_map_to_distinct_families(self):
        body = oas_keys(
            oas_finding(
                "request-body-became-not-nullable",
                "the request's body became not nullable",
            )
        )
        self.assertEqual(
            body,
            [("POST /orders", "request-body-nullable-changed", "request:schema")],
        )
        param = oas_keys(
            oas_finding(
                "request-parameter-became-not-nullable",
                "the `query` request parameter `cursor` became not nullable",
            )
        )
        self.assertEqual(
            param,
            [("POST /orders", "parameter-nullable-changed", "param:query:cursor")],
        )
        response = oas_keys(
            oas_finding(
                "response-body-became-nullable",
                "the response's body became nullable",
            )
        )
        self.assertEqual(
            response,
            [("POST /orders", "response-body-became-nullable", "response:?:schema")],
        )

    def test_response_property_nullability_maps_to_response_property(self):
        keys = oas_keys(
            oas_finding(
                "response-property-became-not-nullable",
                "the `coupon` response property became not nullable for the response status `200`",
            )
        )
        self.assertEqual(
            keys,
            [
                (
                    "POST /orders",
                    "nullable-changed",
                    "response:200:property:coupon",
                )
            ],
        )

    def test_additional_properties_and_union_additions(self):
        root = oas_keys(
            oas_finding(
                "response-body-additional-properties-widened",
                "widened 'additionalProperties' of the response body from `false` to "
                "`true` for the status `200`",
            )
        )
        self.assertEqual(
            root,
            [
                (
                    "POST /orders",
                    "response-additional-properties-widened",
                    "response:200:schema:additionalProperties",
                )
            ],
        )
        prop = oas_keys(
            oas_finding(
                "response-property-additional-properties-widened",
                "widened 'additionalProperties' of the `meta` response property from "
                "`false` to `true` for the response status `200`",
            )
        )
        self.assertEqual(
            prop,
            [
                (
                    "POST /orders",
                    "response-additional-properties-widened",
                    "response:200:property:meta:additionalProperties",
                )
            ],
        )
        union = oas_keys(
            oas_finding(
                "response-body-one-of-added",
                "added `#/components/schemas/Bird` to the response body `oneOf` list "
                "for the response status `200`",
                operation="GET",
                path="/pets",
            )
        )
        self.assertEqual(
            union,
            [("GET /pets", "union-branch-added", "response:200:schema:oneOf")],
        )
        prop_union = oas_keys(
            oas_finding(
                "response-property-any-of-added",
                "added `#/components/schemas/Bird` to the `pet` response property "
                "`anyOf` list for the response status `200`",
            )
        )
        self.assertEqual(
            prop_union,
            [
                (
                    "POST /orders",
                    "union-branch-added",
                    "response:200:property:pet:anyOf",
                )
            ],
        )

    def test_response_header_constraint_loosening(self):
        cases = [
            (
                "response-header-max-unset",
                "the `X-Limit` response header's max was unset from `100.00` for the "
                "status `200`",
            ),
            (
                "response-header-min-decreased",
                "the `X-Limit` response header's min was decreased from `1.00` to "
                "`0.00` for the status `200`",
            ),
        ]
        for oid, text in cases:
            with self.subTest(oid=oid):
                self.assertEqual(
                    oas_keys(oas_finding(oid, text)),
                    [
                        (
                            "POST /orders",
                            "response-header-constraint-loosened",
                            "response:200:header:X-Limit",
                        )
                    ],
                )

    def test_response_property_constraint_unset(self):
        keys = oas_keys(
            oas_finding(
                "response-property-min-length-unset",
                "the `items/items` response property's minLength was unset from `1` "
                "for the response status `200`",
            )
        )
        self.assertEqual(
            keys,
            [
                (
                    "POST /orders",
                    "response-property-constraint-loosened",
                    "response:200:property:items/items",
                ),
                (
                    "POST /orders",
                    "response-property-constraint-loosened",
                    "response:200:property:items",
                ),
            ],
        )


class BloodOasBodyMappingTests(unittest.TestCase):
    def test_request_body_constraint_root_and_property(self):
        root = bos_keys(
            bos_finding(
                "request-body-constraint-tightened",
                "POST /search request schema constraints tightened: pattern (unset) -> ^[a-z]+$",
                path="/search",
            )
        )
        self.assertEqual(
            root,
            [("POST /search", "request-body-constraint-tightened", "request:schema")],
        )
        prop = bos_keys(
            bos_finding(
                "request-body-constraint-tightened",
                "POST /orders request property 'items[]' constraints tightened: minItems 1 -> 2",
            )
        )
        self.assertIn(
            (
                "POST /orders",
                "request-body-constraint-tightened",
                "request:property:items/items",
            ),
            prop,
        )
        self.assertIn(
            (
                "POST /orders",
                "request-property-constraint-tightened",
                "request:property:items/items",
            ),
            prop,
        )

    def test_response_body_constraint_root_alias_and_property(self):
        root = bos_keys(
            bos_finding(
                "response-body-constraint-loosened",
                "GET /score response 200 schema constraints loosened: minimum 10 -> 5",
                method="get",
                path="/score",
                response="200",
            )
        )
        self.assertEqual(
            root,
            [
                ("GET /score", "response-body-constraint-loosened", "response:200:schema"),
                ("GET /score", "response-body-constraint-loosened", "response:?:schema"),
            ],
        )
        prop = bos_keys(
            bos_finding(
                "response-body-constraint-loosened",
                "POST /orders response 200 property 'items[]' constraints loosened: "
                "minLength 1 -> (unset)",
                response="200",
                field="items[]",
            )
        )
        self.assertEqual(
            prop,
            [
                (
                    "POST /orders",
                    "response-body-constraint-loosened",
                    "response:200:property:items/items",
                ),
                (
                    "POST /orders",
                    "response-property-constraint-loosened",
                    "response:200:property:items/items",
                ),
            ],
        )

    def test_new_nullability_and_header_and_union_rules(self):
        self.assertEqual(
            bos_keys(
                bos_finding(
                    "request-body-nullable-changed",
                    "POST /orders request schema is no longer nullable",
                )
            ),
            [("POST /orders", "request-body-nullable-changed", "request:schema")],
        )
        self.assertEqual(
            bos_keys(
                bos_finding(
                    "parameter-nullable-changed",
                    "POST /orders parameter 'cursor' (query) is no longer nullable",
                )
            ),
            [("POST /orders", "parameter-nullable-changed", "param:query:cursor")],
        )
        self.assertEqual(
            bos_keys(
                bos_finding(
                    "response-body-became-nullable",
                    "POST /orders response 200 schema became nullable",
                    response="200",
                )
            ),
            [
                (
                    "POST /orders",
                    "response-body-became-nullable",
                    "response:200:schema",
                ),
                (
                    "POST /orders",
                    "response-body-became-nullable",
                    "response:?:schema",
                ),
            ],
        )
        self.assertEqual(
            bos_keys(
                bos_finding(
                    "response-header-constraint-loosened",
                    "POST /orders response 200 header 'X-Limit' constraints loosened: "
                    "minimum 1 -> 0, maximum 100 -> (unset)",
                    response="200",
                    field="X-Limit",
                )
            ),
            [
                (
                    "POST /orders",
                    "response-header-constraint-loosened",
                    "response:200:header:X-Limit",
                )
            ],
        )
        self.assertEqual(
            bos_keys(
                bos_finding(
                    "response-additional-properties-widened",
                    "POST /orders response 200 schema widens additionalProperties",
                    response="200",
                    field="additionalProperties",
                )
            ),
            [
                (
                    "POST /orders",
                    "response-additional-properties-widened",
                    "response:200:schema:additionalProperties",
                )
            ],
        )
        self.assertEqual(
            bos_keys(
                bos_finding(
                    "union-branch-added",
                    "GET /pets response 200 schema oneOf branch 'bird' added",
                    method="get",
                    path="/pets",
                    response="200",
                    field="bird",
                )
            ),
            [("GET /pets", "union-branch-added", "response:200:schema:oneOf")],
        )


class ComparisonClassificationTests(unittest.TestCase):
    def test_response_body_constraint_is_matched_across_status_omission(self):
        blood = [
            bos_finding(
                "response-body-constraint-loosened",
                "GET /score response 200 schema constraints loosened: maximum 100 -> 200",
                method="get",
                path="/score",
                response="200",
            )
        ]
        oas = [
            oas_finding(
                "response-body-max-increased",
                "the response's body max was increased from `100.00` to `200.00`",
                operation="GET",
                path="/score",
            )
        ]
        comparison = run.normalize_comparison(blood, oas)
        self.assertEqual(comparison["matched_keys_count"], 1)
        self.assertEqual(comparison["oasdiff_only_keys_count"], 0)
        self.assertEqual(comparison["bloodoas_only_keys_count"], 0)

    def test_different_semantic_changes_do_not_match(self):
        blood = [
            bos_finding(
                "schema-type-changed",
                "POST /reports request schema type changed (object -> array)",
            )
        ]
        oas = [
            oas_finding(
                "request-property-removed",
                "removed the request property `name`",
                path="/reports",
            )
        ]
        comparison = run.normalize_comparison(blood, oas)
        self.assertEqual(comparison["matched_keys_count"], 0)
        self.assertEqual(comparison["oasdiff_only_keys_count"], 1)
        self.assertEqual(comparison["bloodoas_only_keys_count"], 1)
        self.assertEqual(
            comparison["bloodoas_only"][0]["category"],
            "needs-review",
        )

    def test_required_response_property_write_only_matches(self):
        blood = [
            bos_finding(
                "response-property-write-only-added",
                "GET /pet/{petId} response 200 property 'name' is now writeOnly",
                method="get",
                path="/pet/{petId}",
                response="200",
            )
        ]
        oas = [
            oas_finding(
                "response-required-property-became-write-only",
                "the response required property `name` became write-only for the status `200`",
                operation="GET",
                path="/pet/{petId}",
            )
        ]
        comparison = run.normalize_comparison(blood, oas)
        self.assertEqual(comparison["matched_keys_count"], 1)
        self.assertEqual(comparison["oasdiff_only_keys_count"], 0)
        self.assertEqual(comparison["bloodoas_only_keys_count"], 0)

    def test_unmatched_new_body_rule_is_flagged_for_review(self):
        category, rationale = normalize.classify_blood_only(
            "response-body-constraint-loosened",
            {"target": "response:200:schema"},
            {"subject": "GET /score response 200 schema constraints loosened: minimum 10 -> 5"},
        )
        self.assertEqual(category, "needs-review")
        self.assertIn("expected", rationale)


if __name__ == "__main__":
    unittest.main()
