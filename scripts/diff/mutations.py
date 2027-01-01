#!/usr/bin/env python3
"""Deterministic revision generators for public JSON OpenAPI specs.

Each mutation takes a parsed spec document and returns (revision_doc, description)
or None when the spec has no suitable target for that mutation. The base document
is never mutated; every mutation starts from a deep copy. Selection relies only on
document order and sorted keys, so the same pinned spec always yields byte-for-byte
equivalent JSON (modulo json.dump formatting) and the same finding.
"""

import copy
import json

HTTP_METHODS = ("get", "put", "post", "delete", "options", "head", "patch", "trace")


def _resolve_ref(doc, schema):
    seen = 0
    while isinstance(schema, dict) and "$ref" in schema and seen < 32:
        ref = schema["$ref"]
        if not isinstance(ref, str) or not ref.startswith("#/"):
            return schema
        current = doc
        found = True
        for raw_part in ref[2:].split("/"):
            part = raw_part.replace("~1", "/").replace("~0", "~")
            if isinstance(current, dict) and part in current:
                current = current[part]
            else:
                found = False
                break
        if not found:
            return schema
        schema = current
        seen += 1
    return schema


def _iter_ops(doc):
    paths = doc.get("paths")
    if not isinstance(paths, dict):
        return
    for path, item in paths.items():
        if not isinstance(item, dict):
            continue
        for method in HTTP_METHODS:
            op = item.get(method)
            if isinstance(op, dict):
                yield path, item, method, op


def _media_schema(container):
    if not isinstance(container, dict):
        return None
    content = container.get("content")
    if not isinstance(content, dict):
        return None
    keys = sorted(content.keys())
    if "application/json" in keys:
        keys.remove("application/json")
        keys.insert(0, "application/json")
    for media_type in keys:
        entry = content[media_type]
        if isinstance(entry, dict) and isinstance(entry.get("schema"), dict):
            return entry
    return None


def _status_keys(responses):
    keys = sorted(responses.keys())
    ordered = []
    for preferred in ("200", "201"):
        if preferred in responses:
            ordered.append(preferred)
    for key in keys:
        if key not in ordered:
            ordered.append(key)
    return ordered


def _clone_response_schema(rev, response):
    """Return the response schema in place, cloning a local $ref target.

    Cloning isolates the mutation to this response so the revision changes only
    the targeted response schema rather than every other user of the component.
    """
    media = _media_schema(response)
    if not media:
        return None
    schema = media["schema"]
    if "$ref" not in schema:
        return schema
    resolved = _resolve_ref(rev, schema)
    if not isinstance(resolved, dict):
        return None
    clone = copy.deepcopy(resolved)
    media["schema"] = clone
    return clone


def mutation_op_removed(doc):
    rev = copy.deepcopy(doc)
    for path, item in rev.get("paths", {}).items():
        if isinstance(item, dict) and isinstance(item.get("get"), dict):
            del item["get"]
            return rev, "removed GET %s" % path
    return None


def mutation_response_property_removed(doc):
    rev = copy.deepcopy(doc)
    for path, item, method, op in _iter_ops(rev):
        responses = op.get("responses")
        if not isinstance(responses, dict):
            continue
        for status in _status_keys(responses):
            resp = responses.get(status)
            if not isinstance(resp, dict):
                continue
            media = _media_schema(resp)
            if not media:
                continue
            candidate = _resolve_ref(rev, media["schema"])
            if not isinstance(candidate, dict):
                continue
            array_items = False
            if candidate.get("type") == "array" and isinstance(candidate.get("items"), dict):
                candidate = _resolve_ref(rev, candidate["items"])
                array_items = True
            props = candidate.get("properties") if isinstance(candidate, dict) else None
            if not isinstance(props, dict) or not props:
                continue
            schema = _clone_response_schema(rev, resp)
            if not isinstance(schema, dict):
                continue
            if array_items:
                items = schema.get("items")
                if not isinstance(items, dict):
                    continue
                resolved_items = _resolve_ref(rev, items)
                if not isinstance(resolved_items, dict):
                    continue
                clone = copy.deepcopy(resolved_items)
                items.clear()
                items.update(clone)
                schema = items
            props = schema.get("properties")
            if not isinstance(props, dict) or not props:
                continue
            prop = next(iter(props.keys()))
            del props[prop]
            if isinstance(schema.get("required"), list):
                schema["required"] = [x for x in schema["required"] if x != prop]
            return rev, "removed response property %r from %s %s %s" % (
                prop,
                method.upper(),
                path,
                status,
            )
    return None


def mutation_response_enum_removed(doc):
    rev = copy.deepcopy(doc)
    for path, item, method, op in _iter_ops(rev):
        responses = op.get("responses")
        if not isinstance(responses, dict):
            continue
        for status in _status_keys(responses):
            resp = responses.get(status)
            if not isinstance(resp, dict):
                continue
            media = _media_schema(resp)
            if not media:
                continue
            candidate = _resolve_ref(rev, media["schema"])
            if not isinstance(candidate, dict):
                continue
            props = candidate.get("properties")
            if not isinstance(props, dict):
                continue
            target_name = None
            for prop, prop_schema in props.items():
                resolved = _resolve_ref(rev, prop_schema)
                if (
                    isinstance(resolved, dict)
                    and isinstance(resolved.get("enum"), list)
                    and len(resolved["enum"]) >= 2
                ):
                    target_name = prop
                    break
            if target_name is None:
                continue
            schema = _clone_response_schema(rev, resp)
            if not isinstance(schema, dict):
                continue
            props = schema.get("properties")
            if not isinstance(props, dict) or target_name not in props:
                continue
            prop_schema = props[target_name]
            if "$ref" in prop_schema:
                target = copy.deepcopy(_resolve_ref(rev, prop_schema))
                props[target_name] = target
            else:
                target = prop_schema
            value = target["enum"][0]
            target["enum"] = target["enum"][1:]
            return rev, "removed enum value %r from response property %r in %s %s %s" % (
                value,
                target_name,
                method.upper(),
                path,
                status,
            )
    return None


def mutation_response_type_changed(doc):
    rev = copy.deepcopy(doc)
    for path, item, method, op in _iter_ops(rev):
        responses = op.get("responses")
        if not isinstance(responses, dict):
            continue
        for status in _status_keys(responses):
            resp = responses.get(status)
            if not isinstance(resp, dict):
                continue
            media = _media_schema(resp)
            if not media:
                continue
            candidate = _resolve_ref(rev, media["schema"])
            if not isinstance(candidate, dict):
                continue
            props = candidate.get("properties")
            if not isinstance(props, dict):
                continue
            target_name = None
            for prop, prop_schema in props.items():
                resolved = _resolve_ref(rev, prop_schema)
                if isinstance(resolved, dict) and resolved.get("type") == "string":
                    target_name = prop
                    break
            if target_name is None:
                continue
            schema = _clone_response_schema(rev, resp)
            if not isinstance(schema, dict):
                continue
            props = schema.get("properties")
            if not isinstance(props, dict) or target_name not in props:
                continue
            prop_schema = props[target_name]
            if "$ref" in prop_schema:
                target = copy.deepcopy(_resolve_ref(rev, prop_schema))
                props[target_name] = target
            else:
                target = prop_schema
            target["type"] = "integer"
            return rev, "changed response property %r type string->integer in %s %s %s" % (
                target_name,
                method.upper(),
                path,
                status,
            )
    return None


def mutation_request_required_added(doc):
    rev = copy.deepcopy(doc)
    for path, item, method, op in _iter_ops(rev):
        rb = op.get("requestBody")
        if not isinstance(rb, dict):
            continue
        media = _media_schema(rb)
        if not media:
            continue
        orig_schema = media["schema"]
        resolved = _resolve_ref(rev, orig_schema)
        if not isinstance(resolved, dict):
            continue
        if "$ref" in orig_schema:
            clone = copy.deepcopy(resolved)
            media["schema"] = clone
            schema = clone
        else:
            schema = orig_schema
        props = schema.get("properties")
        if not isinstance(props, dict) or not props:
            continue
        required = schema.get("required") if isinstance(schema.get("required"), list) else []
        candidates = [name for name in props if name not in required]
        if not candidates:
            continue
        prop = sorted(candidates)[0]
        schema["required"] = required + [prop]
        return rev, "made request property %r required for %s %s" % (
            prop,
            method.upper(),
            path,
        )
    return None


def mutation_request_parameter_required(doc):
    rev = copy.deepcopy(doc)
    for path, item, method, op in _iter_ops(rev):
        for holder in (item, op):
            params = holder.get("parameters")
            if not isinstance(params, list):
                continue
            for idx, param in enumerate(params):
                if not isinstance(param, dict):
                    continue
                resolved = _resolve_ref(rev, param) if "$ref" in param else param
                if not isinstance(resolved, dict):
                    continue
                if resolved.get("in") in ("query", "header", "cookie") and not resolved.get("required", False):
                    if "$ref" in param:
                        clone = copy.deepcopy(resolved)
                        params[idx] = clone
                        param = clone
                    else:
                        param = resolved
                    param["required"] = True
                    return rev, "made %s parameter %r required for %s %s" % (
                        param.get("in"),
                        param.get("name"),
                        method.upper(),
                        path,
                    )
    return None


MUTATIONS = (
    ("op-removed", "remove first GET operation", mutation_op_removed),
    (
        "response-property-removed",
        "remove first property from first success response object schema",
        mutation_response_property_removed,
    ),
    (
        "response-enum-removed",
        "remove first enum value from first response enum property",
        mutation_response_enum_removed,
    ),
    (
        "response-type-changed",
        "change first response string property type to integer",
        mutation_response_type_changed,
    ),
    (
        "request-required-added",
        "add first optional request property to required",
        mutation_request_required_added,
    ),
    (
        "parameter-required-added",
        "make first optional query/header/cookie parameter required",
        mutation_request_parameter_required,
    ),
)


def generate_revisions(base_doc, out_dir):
    """Write deterministic revision files under out_dir; return metadata list."""
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for variant, title, fn in MUTATIONS:
        result = fn(base_doc)
        if result is None:
            results.append(
                {
                    "variant": variant,
                    "title": title,
                    "applicable": False,
                    "description": "no applicable target in this spec",
                    "path": None,
                }
            )
            continue
        revision, description = result
        path = out_dir / (variant + ".json")
        with path.open("w", encoding="utf-8") as handle:
            json.dump(revision, handle, separators=(",", ":"), ensure_ascii=False)
        results.append(
            {
                "variant": variant,
                "title": title,
                "applicable": True,
                "description": description,
                "path": path,
            }
        )
    return results
