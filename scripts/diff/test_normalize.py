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


class ParameterObjectAndTypeListTests(unittest.TestCase):
    def test_oasdiff_parameter_property_mappings(self):
        cases = [
            (
                "request-parameter-property-became-required",
                "the property `status` of the `query` request parameter `filter` became required",
                "parameter-property-required-added",
                "param:query:filter:property:status",
            ),
            (
                "request-parameter-property-removed",
                "removed the property `sort` from the `query` request parameter `filter`",
                "parameter-property-removed",
                "param:query:filter:property:sort",
            ),
            (
                "request-parameter-property-type-changed",
                "for the `query` request parameter `filter`, the `type` of property "
                "`limit` was changed from `integer` to `string`",
                "parameter-property-type-changed",
                "param:query:filter:property:limit",
            ),
            (
                "request-parameter-property-type-specialized",
                "for the `header` request parameter `X-Filter`, the `type` of property "
                "`region` was narrowed from `string` to `integer`",
                "parameter-property-type-changed",
                "param:header:X-Filter:property:region",
            ),
            (
                "request-parameter-property-enum-value-removed",
                "removed the enum value `full` from the property `mode` of the "
                "`header` request parameter `X-Filter`",
                "parameter-property-enum-values-removed",
                "param:header:X-Filter:property:mode",
            ),
            (
                "request-parameter-property-became-not-nullable",
                "the `cursor` property of the `cookie` request parameter `prefs` "
                "became not nullable",
                "parameter-property-nullable-changed",
                "param:cookie:prefs:property:cursor",
            ),
        ]
        for oid, text, family, target in cases:
            with self.subTest(oid=oid):
                self.assertEqual(
                    oas_keys(oas_finding(oid, text, operation="GET", path="/search")),
                    [("GET /search", family, target)],
                )

    def test_oasdiff_parameter_property_added_and_header_ids(self):
        cases = [
            (
                "new-required-request-parameter-property",
                "added the new required property `window` to the `query` request parameter `filter`",
                "param:query:filter:property:window",
            ),
            (
                "new-required-request-header-property",
                "added the new required `X-Filter` request header's property `region`",
                "param:header:X-Filter:property:region",
            ),
            (
                "request-header-property-became-required",
                "the `X-Filter` request header's property `region` became required",
                "param:header:X-Filter:property:region",
            ),
        ]
        for oid, text, target in cases:
            with self.subTest(oid=oid):
                self.assertEqual(
                    oas_keys(oas_finding(oid, text, operation="GET", path="/search")),
                    [("GET /search", "parameter-property-required-added", target)],
                )

    def test_bloodoas_parameter_property_mappings(self):
        cases = [
            (
                "parameter-property-required-added",
                "GET /search parameter 'filter' (query) property 'status' is now required",
                "param:query:filter:property:status",
            ),
            (
                "parameter-property-removed",
                "GET /search parameter 'filter' (query) property 'sort' removed",
                "param:query:filter:property:sort",
            ),
            (
                "parameter-property-type-changed",
                "GET /search parameter 'filter' (query) property 'limit' type changed "
                "(integer -> string)",
                "param:query:filter:property:limit",
            ),
            (
                "parameter-property-enum-values-removed",
                "GET /search parameter 'X-Filter' (header) property 'mode' enum removed "
                "values: full",
                "param:header:X-Filter:property:mode",
            ),
            (
                "parameter-property-nullable-changed",
                "GET /search parameter 'prefs' (cookie) property 'cursor' is no longer nullable",
                "param:cookie:prefs:property:cursor",
            ),
        ]
        for rule, subject, target in cases:
            with self.subTest(rule=rule):
                self.assertEqual(
                    bos_keys(bos_finding(rule, subject, method="get", path="/search")),
                    [("GET /search", rule, target)],
                )

    def test_request_body_enum_added_mapping(self):
        self.assertEqual(
            oas_keys(
                oas_finding(
                    "request-body-became-enum",
                    "request body was restricted to a list of enum values",
                    path="/notes",
                )
            ),
            [("POST /notes", "request-body-enum-added", "request:schema")],
        )
        self.assertEqual(
            bos_keys(
                bos_finding(
                    "request-body-enum-added",
                    "POST /notes request schema enum restriction added: public, private",
                    path="/notes",
                )
            ),
            [("POST /notes", "request-body-enum-added", "request:schema")],
        )
        prop_keys = bos_keys(
            bos_finding(
                "request-body-enum-added",
                "POST /notes request property 'tags[]' enum restriction added: a",
                path="/notes",
            )
        )
        self.assertIn(
            ("POST /notes", "request-body-enum-added", "request:property:tags/items"),
            prop_keys,
        )
        self.assertIn(
            ("POST /notes", "request-property-enum-added", "request:property:tags/items"),
            prop_keys,
        )

    def test_type_list_oasdiff_mappings(self):
        cases = [
            (
                "request-property-type-changed",
                "the `tags/items` request property `type` changed from `string, boolean` "
                "to `string`",
                "POST",
                "/items",
                "type-list-narrowed",
                "request:property:tags/items",
            ),
            (
                "request-body-type-changed",
                "the request's body `type` changed from `string, number` to `string`",
                "POST",
                "/notes",
                "type-list-narrowed",
                "request:schema",
            ),
            (
                "response-property-type-generalized",
                "the `result` response's property `type` was widened from `string` to "
                "`string, number` for status `200`",
                "GET",
                "/items",
                "type-list-widened",
                "response:200:property:result",
            ),
            (
                "response-body-type-generalized",
                "the response's body `type` was widened from `string` to `string, number` "
                "for status `200`",
                "GET",
                "/value",
                "type-list-widened",
                "response:200:schema",
            ),
            (
                "request-property-list-of-types-narrowed",
                "the `value` request property list of types was narrowed from "
                "`string, integer` to `string`",
                "POST",
                "/items",
                "type-list-narrowed",
                "request:property:value",
            ),
            (
                "response-body-list-of-types-widened",
                "the response's body list of types was widened from `string` to "
                "`string, number` for status `200`",
                "GET",
                "/value",
                "type-list-widened",
                "response:200:schema",
            ),
        ]
        for oid, text, method, path, family, target in cases:
            with self.subTest(oid=oid):
                keys = oas_keys(oas_finding(oid, text, operation=method, path=path))
                self.assertIn((f"{method} {path}", family, target), keys)

    def test_scalar_type_changes_keep_existing_families(self):
        request_body = oas_keys(
            oas_finding(
                "request-body-type-changed",
                "the request's body `type` changed from `object` to `array<object>`",
                path="/reports",
            )
        )
        self.assertEqual(
            request_body,
            [("POST /reports", "schema-type-changed", "request:schema")],
        )
        response_prop = oas_keys(
            oas_finding(
                "response-property-type-changed",
                "the `items` response's property `type` changed from `string` to "
                "`integer` for status `200`",
                operation="GET",
                path="/tags",
            )
        )
        self.assertEqual(
            response_prop,
            [
                (
                    "GET /tags",
                    "property-type-changed",
                    "response:200:property:items",
                )
            ],
        )

    def test_bloodoas_type_list_mappings(self):
        cases = [
            (
                "type-list-narrowed",
                "POST /notes parameter 'filter' (query) type list narrowed "
                "(string | number -> string)",
                "post",
                "/notes",
                None,
                "param:query:filter",
            ),
            (
                "type-list-narrowed",
                "POST /notes request schema type list narrowed "
                "(string | number -> string)",
                "post",
                "/notes",
                None,
                "request:schema",
            ),
            (
                "type-list-narrowed",
                "POST /items request property 'tags[]' type list narrowed "
                "(string | boolean -> string)",
                "post",
                "/items",
                None,
                "request:property:tags/items",
            ),
            (
                "type-list-widened",
                "GET /value response 200 schema type list widened "
                "(string -> string | number)",
                "get",
                "/value",
                "200",
                "response:200:schema",
            ),
            (
                "type-list-widened",
                "GET /items response 200 property 'payload[]' type list widened "
                "(string -> string | integer)",
                "get",
                "/items",
                "200",
                "response:200:property:payload/items",
            ),
        ]
        for rule, subject, method, path, status, target in cases:
            with self.subTest(subject=subject):
                self.assertEqual(
                    bos_keys(
                        bos_finding(
                            rule,
                            subject,
                            method=method,
                            path=path,
                            response=status,
                        )
                    ),
                    [(f"{method.upper()} {path}", rule, target)],
                )


class BacklogFamilyMappingTests(unittest.TestCase):
    def test_const_mappings_use_structured_targets(self):
        cases = [
            (
                "request-property-const-added",
                "the `id` request property const value `1.00` was added "
                "(media type: application/json)",
                "PUT",
                "/pet",
                "request-const-added",
                "request:property:id",
            ),
            (
                "request-body-const-added",
                "the request body `application/json` const value `fixed` was added",
                "POST",
                "/root-add",
                "request-const-added",
                "request:schema",
            ),
            (
                "request-property-const-changed",
                "the `type` request property const value changed from `realtime` "
                "to `realtime_changed`",
                "POST",
                "/calls",
                "const-changed",
                "request:property:type",
            ),
            (
                "request-body-const-changed",
                "the request body `application/json` const value changed from `a` to `b`",
                "POST",
                "/a",
                "const-changed",
                "request:schema",
            ),
            (
                "response-property-const-changed",
                "the `z` response property const value changed from `old` to `new` "
                "for the status `200`",
                "GET",
                "/items",
                "const-changed",
                "response:200:property:z",
            ),
            (
                "response-body-const-removed",
                "the response body `application/json` const value `a` was removed "
                "for the status `200`",
                "GET",
                "/items",
                "const-changed",
                "response:200:schema",
            ),
        ]
        for oid, text, method, path, family, target in cases:
            with self.subTest(oid=oid):
                self.assertEqual(
                    oas_keys(oas_finding(oid, text, operation=method, path=path)),
                    [(f"{method} {path}", family, target)],
                )

    def test_const_empty_property_maps_to_nested_root_aliases(self):
        request_keys = oas_keys(
            oas_finding(
                "request-property-const-added",
                "the `` request property const value `v1` was added",
                operation="POST",
                path="/job",
            )
        )
        self.assertEqual(
            request_keys,
            [
                ("POST /job", "request-const-added", "request:schema:items"),
                ("POST /job", "request-const-added", "request:schema:oneOf"),
                ("POST /job", "request-const-added", "request:schema:anyOf"),
            ],
        )
        response_keys = oas_keys(
            oas_finding(
                "response-property-const-changed",
                "the `` response property const value changed from `x` to `y` "
                "for the status `200`",
                operation="GET",
                path="/list",
            )
        )
        self.assertEqual(
            response_keys,
            [
                ("GET /list", "const-changed", "response:200:schema:items"),
                ("GET /list", "const-changed", "response:200:schema:oneOf"),
                ("GET /list", "const-changed", "response:200:schema:anyOf"),
            ],
        )

    def test_bloodoas_const_mappings(self):
        cases = [
            (
                "const-changed",
                "GET /item response 200 property 'state' const changed (open -> closed)",
                "get",
                "/item",
                "200",
                ["response:200:property:state"],
            ),
            (
                "const-changed",
                "GET /list response 200 schema items const changed (x -> y)",
                "get",
                "/list",
                "200",
                ["response:200:schema:items"],
            ),
            (
                "const-changed",
                "POST /value request property 'oneOf[0]' const changed (a -> b)",
                "post",
                "/value",
                None,
                ["request:schema:oneOf"],
            ),
            (
                "const-changed",
                "POST /mode request schema const changed (batch -> stream)",
                "post",
                "/mode",
                None,
                ["request:schema"],
            ),
            (
                "request-const-added",
                "POST /job request property 'kind' const restriction added: batch",
                "post",
                "/job",
                None,
                ["request:property:kind"],
            ),
            (
                "request-const-added",
                "POST /job request property 'tags[]' const restriction added: v1",
                "post",
                "/job",
                None,
                ["request:property:tags/items", "request:schema:items"],
            ),
            (
                "request-const-added",
                "POST /root-add request schema const restriction added: fixed",
                "post",
                "/root-add",
                None,
                ["request:schema"],
            ),
        ]
        for rule, subject, method, path, status, targets in cases:
            with self.subTest(subject=subject):
                keys = bos_keys(
                    bos_finding(
                        rule,
                        subject,
                        method=method,
                        path=path,
                        response=status,
                    )
                )
                self.assertEqual(
                    keys,
                    [(f"{method.upper()} {path}", rule, target) for target in targets],
                )

    def test_bloodoas_dependent_required_and_extension_mappings(self):
        dep_cases = [
            (
                "POST /orders request property 'payment' dependentRequired added: "
                "method requires cvv",
                "post",
                "/orders",
                None,
                "request:property:payment",
            ),
            (
                "POST /orders request schema dependentRequired added: card requires bank",
                "post",
                "/orders",
                None,
                "request:schema",
            ),
            (
                "POST /orders response 200 schema dependentRequired removed: "
                "kind no longer requires details",
                "post",
                "/orders",
                "200",
                "response:200:schema",
            ),
            (
                "GET /profile response 200 property 'prefs' dependentRequired removed: "
                "theme no longer requires contrast",
                "get",
                "/profile",
                "200",
                "response:200:property:prefs",
            ),
        ]
        for subject, method, path, status, target in dep_cases:
            with self.subTest(subject=subject):
                self.assertEqual(
                    bos_keys(
                        bos_finding(
                            "dependent-required-changed",
                            subject,
                            method=method,
                            path=path,
                            response=status,
                        )
                    ),
                    [(f"{method.upper()} {path}", "dependent-required-changed", target)],
                )
        webhook_removed = bos_finding(
            "webhook-removed",
            "webhook 'orderCancelled' removed",
            method="",
            path="",
            field="orderCancelled",
        )
        self.assertEqual(
            bos_keys(webhook_removed),
            [("global", "webhook-removed", "webhook:orderCancelled")],
        )
        webhook_operation = bos_finding(
            "webhook-operation-removed",
            "webhook 'orderCreated' operation POST removed",
            method="post",
            path="",
            field="orderCreated",
        )
        self.assertEqual(
            bos_keys(webhook_operation),
            [("global", "webhook-operation-removed", "webhook:orderCreated:POST")],
        )
        callback = bos_finding(
            "callback-removed",
            "POST /orders callback 'onEvent' removed",
            method="post",
            path="/orders",
            field="onEvent",
        )
        self.assertEqual(
            bos_keys(callback),
            [("POST /orders", "callback-removed", "callback:onEvent")],
        )
        category, rationale = normalize.classify_blood_only(
            "callback-removed",
            {"target": "callback:onEvent"},
            {"subject": "POST /orders callback 'onEvent' removed"},
        )
        self.assertEqual(category, "bloodoas-extra-rule")
        self.assertIn("callback", rationale)

    def test_dependent_required_mappings_use_structured_targets(self):
        cases = [
            (
                "request-body-dependent-required-added",
                "the request body dependentRequired was added: when `category` is "
                "present, `id` are required (media type: application/json)",
                "PUT",
                "/pet",
                "request:schema",
            ),
            (
                "request-body-dependent-required-changed",
                "the request body dependentRequired for `x` was updated: `z added`",
                "POST",
                "/a",
                "request:schema",
            ),
            (
                "request-property-dependent-required-added",
                "the `x` request property dependentRequired was added: when `a` is "
                "present, `b` are required",
                "POST",
                "/a",
                "request:property:x",
            ),
            (
                "response-property-dependent-required-removed",
                "the `x` response property dependentRequired for `a` was removed "
                "for the status `200`",
                "GET",
                "/a",
                "response:200:property:x",
            ),
            (
                "response-body-dependent-required-changed",
                "the response body dependentRequired for `x` was updated: `z added` "
                "for the status `200`",
                "GET",
                "/a",
                "response:200:schema",
            ),
        ]
        for oid, text, method, path, target in cases:
            with self.subTest(oid=oid):
                self.assertEqual(
                    oas_keys(oas_finding(oid, text, operation=method, path=path)),
                    [(f"{method} {path}", "dependent-required-changed", target)],
                )

    def test_webhook_findings_use_global_webhook_scope(self):
        removed = oas_keys(
            oas_finding(
                "webhook-removed",
                "webhook `agent_environment_expired` removed",
                operation="POST",
                path="webhook:agent_environment_expired",
            )
        )
        self.assertEqual(
            removed,
            [
                (
                    "global",
                    "webhook-removed",
                    "webhook:agent_environment_expired",
                )
            ],
        )
        operation_removed = oas_keys(
            oas_finding(
                "api-removed-without-deprecation",
                "API removed without deprecation",
                operation="POST",
                path="webhook:agent_environment_expired",
            )
        )
        self.assertEqual(
            operation_removed,
            [
                (
                    "global",
                    "webhook-operation-removed",
                    "webhook:agent_environment_expired:POST",
                )
            ],
        )

    def test_batch6_rules_match_oasdiff_equivalents(self):
        comparison = run.normalize_comparison(
            [
                bos_finding(
                    "request-const-added",
                    "POST /job request property 'tags[]' const restriction added: v1",
                    method="post",
                    path="/job",
                    field="tags[]",
                ),
                bos_finding(
                    "const-changed",
                    "GET /list response 200 schema items const changed (x -> y)",
                    method="get",
                    path="/list",
                    response="200",
                    field="items",
                ),
                bos_finding(
                    "dependent-required-changed",
                    "POST /orders request property 'payment' dependentRequired added: "
                    "method requires cvv",
                    method="post",
                    path="/orders",
                    field="payment",
                ),
                bos_finding(
                    "webhook-removed",
                    "webhook 'orderCancelled' removed",
                    method="",
                    path="",
                    field="orderCancelled",
                ),
                bos_finding(
                    "webhook-operation-removed",
                    "webhook 'orderCreated' operation POST removed",
                    method="post",
                    path="",
                    field="orderCreated",
                ),
            ],
            [
                oas_finding(
                    "request-property-const-added",
                    "the `` request property const value `v1` was added",
                    operation="POST",
                    path="/job",
                ),
                oas_finding(
                    "response-property-const-changed",
                    "the `` response property const value changed from `x` to `y` "
                    "for the status `200`",
                    operation="GET",
                    path="/list",
                ),
                oas_finding(
                    "request-property-dependent-required-changed",
                    "the `payment` request property dependentRequired for `method` "
                    "was updated: `cvv added`",
                    operation="POST",
                    path="/orders",
                ),
                oas_finding(
                    "webhook-removed",
                    "webhook `orderCancelled` removed",
                    operation="POST",
                    path="webhook:orderCancelled",
                ),
                oas_finding(
                    "api-removed-without-deprecation",
                    "API removed without deprecation",
                    operation="POST",
                    path="webhook:orderCreated",
                ),
            ],
        )
        self.assertEqual(comparison["matched_keys_count"], 5)
        self.assertEqual(comparison["oasdiff_only_keys_count"], 0)
        self.assertEqual(comparison["bloodoas_only_keys_count"], 0)

    def test_callback_removal_is_extra_rule_not_needs_review(self):
        comparison = run.normalize_comparison(
            [
                bos_finding(
                    "callback-removed",
                    "POST /orders callback 'onEvent' removed",
                    method="post",
                    path="/orders",
                    field="onEvent",
                )
            ],
            [],
        )
        self.assertEqual(comparison["bloodoas_only_keys_count"], 1)
        self.assertEqual(
            comparison["bloodoas_only"][0]["category"],
            "bloodoas-extra-rule",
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

    def test_parameter_type_list_narrowing_is_classified_extra_rule(self):
        category, rationale = normalize.classify_blood_only(
            "type-list-narrowed",
            {"target": "param:query:filter"},
            {"subject": "POST /notes parameter 'filter' (query) type list narrowed"},
        )
        self.assertEqual(category, "bloodoas-extra-rule")
        self.assertIn("parameter type-list", rationale)

    def test_unmatched_type_list_request_change_needs_review(self):
        category, _rationale = normalize.classify_blood_only(
            "type-list-narrowed",
            {"target": "request:property:value"},
            {"subject": "POST /items request property 'value' type list narrowed"},
        )
        self.assertEqual(category, "needs-review")
        category, _rationale = normalize.classify_blood_only(
            "request-body-enum-added",
            {"target": "request:schema"},
            {"subject": "POST /notes request schema enum restriction added: a, b"},
        )
        self.assertEqual(category, "needs-review")

    def test_parameter_object_property_changes_match(self):
        blood = [
            bos_finding(
                "parameter-property-required-added",
                "GET /search parameter 'filter' (query) property 'status' is now required",
                method="get",
                path="/search",
            ),
            bos_finding(
                "parameter-property-enum-values-removed",
                "GET /search parameter 'filter' (query) property 'status' enum removed "
                "values: closed, pending",
                method="get",
                path="/search",
            ),
        ]
        oas = [
            oas_finding(
                "request-parameter-property-became-required",
                "the property `status` of the `query` request parameter `filter` became required",
                operation="GET",
                path="/search",
            ),
            oas_finding(
                "request-parameter-property-enum-value-removed",
                "removed the enum value `closed` from the property `status` of the "
                "`query` request parameter `filter`",
                operation="GET",
                path="/search",
            ),
            oas_finding(
                "request-parameter-property-enum-value-removed",
                "removed the enum value `pending` from the property `status` of the "
                "`query` request parameter `filter`",
                operation="GET",
                path="/search",
            ),
        ]
        comparison = run.normalize_comparison(blood, oas)
        self.assertEqual(comparison["matched_keys_count"], 2)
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
