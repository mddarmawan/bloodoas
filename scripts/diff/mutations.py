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



def _media_entry(container):
    if not isinstance(container, dict):
        return None, None
    content = container.get("content")
    if not isinstance(content, dict):
        return None, None
    keys = sorted(content.keys())
    if "application/json" in keys:
        keys.remove("application/json")
        keys.insert(0, "application/json")
    for media_type in keys:
        entry = content[media_type]
        if isinstance(entry, dict) and isinstance(entry.get("schema"), dict):
            return media_type, entry
    return None, None


def _request_body_resolved(doc, op):
    rb = op.get("requestBody")
    if not isinstance(rb, dict):
        return None
    if "$ref" in rb:
        resolved = _resolve_ref(doc, rb)
        return resolved if isinstance(resolved, dict) else None
    return rb


def _prepare_request_schema(rev, op):
    rb = op.get("requestBody")
    if not isinstance(rb, dict):
        return None
    if "$ref" in rb:
        resolved = _resolve_ref(rev, rb)
        if not isinstance(resolved, dict):
            return None
        body = copy.deepcopy(resolved)
        op["requestBody"] = body
    else:
        body = rb
    _media_type, entry = _media_entry(body)
    if entry is None:
        return None
    schema = entry.get("schema")
    if not isinstance(schema, dict):
        return None
    if "$ref" in schema:
        resolved = _resolve_ref(rev, schema)
        if not isinstance(resolved, dict):
            return None
        clone = copy.deepcopy(resolved)
        entry["schema"] = clone
        return clone
    return schema


def _inline_dict(rev, parent, key):
    if not isinstance(parent, dict):
        return None
    value = parent.get(key)
    if not isinstance(value, dict):
        return None
    if "$ref" in value:
        resolved = _resolve_ref(rev, value)
        if not isinstance(resolved, dict):
            return None
        clone = copy.deepcopy(resolved)
        parent[key] = clone
        return clone
    return value


def _inline_property(rev, schema, prop_name):
    if not isinstance(schema, dict):
        return None
    props = schema.get("properties")
    if not isinstance(props, dict):
        return None
    prop_schema = props.get(prop_name)
    if not isinstance(prop_schema, dict):
        return None
    if "$ref" in prop_schema:
        resolved = _resolve_ref(rev, prop_schema)
        if not isinstance(resolved, dict):
            return None
        clone = copy.deepcopy(resolved)
        props[prop_name] = clone
        return clone
    return prop_schema


def _inline_items(rev, schema):
    if not isinstance(schema, dict):
        return None
    items = schema.get("items")
    if not isinstance(items, dict):
        return None
    if "$ref" in items:
        resolved = _resolve_ref(rev, items)
        if not isinstance(resolved, dict):
            return None
        clone = copy.deepcopy(resolved)
        schema["items"] = clone
        return clone
    return items


def _tighten_root_plan(node):
    if not isinstance(node, dict):
        return None
    schema_type = node.get("type")
    if not isinstance(schema_type, str):
        if isinstance(node.get("properties"), dict):
            schema_type = "object"
        elif isinstance(node.get("items"), dict):
            schema_type = "array"
        else:
            return None
    if schema_type == "object":
        key, max_key = "minProperties", "maxProperties"
    elif schema_type == "array":
        key, max_key = "minItems", "maxItems"
    elif schema_type == "string":
        key, max_key = "minLength", "maxLength"
    elif schema_type in ("integer", "number"):
        key, max_key = "minimum", "maximum"
    else:
        return None
    max_value = node.get(max_key)
    if key not in node:
        new_value = 1
        if (
            isinstance(max_value, (int, float))
            and not isinstance(max_value, bool)
            and new_value > max_value
        ):
            return None
        return key, None, new_value
    old_value = node.get(key)
    if isinstance(old_value, bool) or not isinstance(old_value, (int, float)):
        return None
    new_value = old_value + 1
    if (
        isinstance(max_value, (int, float))
        and not isinstance(max_value, bool)
        and new_value > max_value
    ):
        return None
    return key, old_value, new_value


def _loosening_plan(node):
    if not isinstance(node, dict):
        return None
    numeric_keys = (
        "maxLength",
        "minLength",
        "maximum",
        "minimum",
        "maxItems",
        "minItems",
        "maxProperties",
        "minProperties",
        "multipleOf",
    )
    for key in numeric_keys:
        if key not in node:
            continue
        value = node[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        if key in ("minLength", "minItems", "minProperties") and value <= 0:
            continue
        if key in ("maxLength", "maxItems", "maxProperties") and value < 0:
            continue
        return key, value
    if node.get("uniqueItems") is True:
        return "uniqueItems", True
    pattern = node.get("pattern")
    if isinstance(pattern, str) and pattern:
        return "pattern", pattern
    return None


def mutation_security_scheme_removed(doc):
    rev = copy.deepcopy(doc)
    components = rev.get("components")
    schemes = components.get("securitySchemes") if isinstance(components, dict) else None
    if not isinstance(schemes, dict) or not schemes:
        return None
    target = None
    where = ""
    for path, item, method, op in _iter_ops(rev):
        security = op.get("security")
        if not isinstance(security, list):
            continue
        for requirement in security:
            if not isinstance(requirement, dict):
                continue
            for name in requirement.keys():
                if name in schemes:
                    target = name
                    where = "%s %s" % (method.upper(), path)
                    break
            if target is not None:
                break
        if target is not None:
            break
    if target is None:
        security = rev.get("security")
        if isinstance(security, list):
            for requirement in security:
                if not isinstance(requirement, dict):
                    continue
                for name in requirement.keys():
                    if name in schemes:
                        target = name
                        where = "global security"
                        break
                if target is not None:
                    break
    if target is None:
        return None
    del schemes[target]
    return rev, "removed security scheme %r referenced by %s" % (target, where)


def mutation_response_header_removed(doc):
    rev = copy.deepcopy(doc)
    for path, item, method, op in _iter_ops(rev):
        responses = op.get("responses")
        if not isinstance(responses, dict):
            continue
        for status in _status_keys(responses):
            raw = responses.get(status)
            if not isinstance(raw, dict):
                continue
            resp = _resolve_ref(rev, raw)
            if not isinstance(resp, dict):
                continue
            headers = resp.get("headers")
            if not isinstance(headers, dict) or not headers:
                continue
            header_name = next(iter(headers.keys()))
            live_resp = _inline_dict(rev, responses, status)
            if not isinstance(live_resp, dict):
                continue
            live_headers = live_resp.get("headers")
            if not isinstance(live_headers, dict) or header_name not in live_headers:
                continue
            del live_headers[header_name]
            return rev, "removed response header %r from %s %s %s" % (
                header_name,
                method.upper(),
                path,
                status,
            )
    return None


def mutation_response_union_branch_removed(doc):
    rev = copy.deepcopy(doc)
    for path, item, method, op in _iter_ops(rev):
        responses = op.get("responses")
        if not isinstance(responses, dict):
            continue
        for status in _status_keys(responses):
            raw = responses.get(status)
            if not isinstance(raw, dict):
                continue
            resp = _resolve_ref(rev, raw)
            if not isinstance(resp, dict):
                continue
            media = _media_schema(resp)
            if not media:
                continue
            root = _resolve_ref(rev, media["schema"])
            if not isinstance(root, dict):
                continue
            target = None
            for keyword in ("oneOf", "anyOf"):
                branches = root.get(keyword)
                if isinstance(branches, list) and len(branches) >= 2:
                    target = ("root", None, keyword)
                    break
            if target is None:
                props = root.get("properties")
                if isinstance(props, dict):
                    for prop_name, prop_schema in props.items():
                        resolved_prop = _resolve_ref(rev, prop_schema)
                        if not isinstance(resolved_prop, dict):
                            continue
                        for keyword in ("oneOf", "anyOf"):
                            branches = resolved_prop.get(keyword)
                            if isinstance(branches, list) and len(branches) >= 2:
                                target = ("property", prop_name, keyword)
                                break
                        if target is not None:
                            break
            if target is None:
                continue
            live_resp = _inline_dict(rev, responses, status)
            schema = _clone_response_schema(rev, live_resp)
            if not isinstance(schema, dict):
                continue
            kind, prop_name, keyword = target
            if kind == "root":
                branches = schema.get(keyword)
                if not isinstance(branches, list) or len(branches) < 2:
                    continue
                branches.pop()
                where = "response body"
            else:
                live_prop = _inline_property(rev, schema, prop_name)
                if not isinstance(live_prop, dict):
                    continue
                branches = live_prop.get(keyword)
                if not isinstance(branches, list) or len(branches) < 2:
                    continue
                branches.pop()
                where = "response property %r" % prop_name
            return rev, "removed last %s branch from %s in %s %s %s" % (
                keyword,
                where,
                method.upper(),
                path,
                status,
            )
    return None


def mutation_nested_response_property_removed(doc):
    rev = copy.deepcopy(doc)
    for path, item, method, op in _iter_ops(rev):
        responses = op.get("responses")
        if not isinstance(responses, dict):
            continue
        for status in _status_keys(responses):
            raw = responses.get(status)
            if not isinstance(raw, dict):
                continue
            resp = _resolve_ref(rev, raw)
            if not isinstance(resp, dict):
                continue
            media = _media_schema(resp)
            if not media:
                continue
            root = _resolve_ref(rev, media["schema"])
            if not isinstance(root, dict):
                continue
            props = root.get("properties")
            if not isinstance(props, dict):
                continue
            found = None
            for parent_name, prop_schema in props.items():
                resolved_prop = _resolve_ref(rev, prop_schema)
                if not isinstance(resolved_prop, dict):
                    continue
                nested_props = resolved_prop.get("properties")
                if not isinstance(nested_props, dict) or not nested_props:
                    continue
                nested_name = None
                required = resolved_prop.get("required")
                if isinstance(required, list):
                    for req in required:
                        if isinstance(req, str) and req in nested_props:
                            nested_name = req
                            break
                if nested_name is None:
                    nested_name = next(iter(nested_props.keys()))
                found = (parent_name, nested_name)
                break
            if found is None:
                continue
            parent_name, nested_name = found
            live_resp = _inline_dict(rev, responses, status)
            schema = _clone_response_schema(rev, live_resp)
            live_prop = _inline_property(rev, schema, parent_name)
            if not isinstance(live_prop, dict):
                continue
            nested_props = live_prop.get("properties")
            if not isinstance(nested_props, dict) or nested_name not in nested_props:
                continue
            del nested_props[nested_name]
            if isinstance(live_prop.get("required"), list):
                live_prop["required"] = [
                    value for value in live_prop["required"] if value != nested_name
                ]
            return rev, "removed nested response property %r from %r in %s %s %s" % (
                nested_name,
                parent_name,
                method.upper(),
                path,
                status,
            )
    return None


def mutation_parameter_serialization_changed(doc):
    rev = copy.deepcopy(doc)
    for path, item, method, op in _iter_ops(rev):
        for holder_label, holder in (("operation", op), ("path", item)):
            params = holder.get("parameters")
            if not isinstance(params, list):
                continue
            for idx, param in enumerate(params):
                if not isinstance(param, dict):
                    continue
                resolved = _resolve_ref(rev, param) if "$ref" in param else param
                if not isinstance(resolved, dict):
                    continue
                location = resolved.get("in")
                if location not in ("query", "header", "cookie", "path"):
                    continue
                style = resolved.get("style")
                if not isinstance(style, str) or not style:
                    style = "simple" if location in ("path", "header") else "form"
                explode = resolved.get("explode")
                if not isinstance(explode, bool):
                    explode = style == "form"
                new_explode = not explode
                if "$ref" in param:
                    clone = copy.deepcopy(resolved)
                    params[idx] = clone
                    live = clone
                else:
                    live = resolved
                live["explode"] = new_explode
                return rev, "changed %s parameter %r explode %s -> %s for %s %s" % (
                    "%s-level %s" % (holder_label, location),
                    resolved.get("name"),
                    str(explode).lower(),
                    str(new_explode).lower(),
                    method.upper(),
                    path,
                )
    return None


def mutation_request_property_enum_added(doc):
    rev = copy.deepcopy(doc)
    for path, item, method, op in _iter_ops(rev):
        body = _request_body_resolved(rev, op)
        if not isinstance(body, dict):
            continue
        _media_type, entry = _media_entry(body)
        if entry is None:
            continue
        root = _resolve_ref(rev, entry["schema"])
        if not isinstance(root, dict):
            continue
        props = root.get("properties")
        if not isinstance(props, dict):
            continue
        chosen = None
        for prop_name, prop_schema in props.items():
            resolved_prop = _resolve_ref(rev, prop_schema)
            if not isinstance(resolved_prop, dict):
                continue
            if "enum" in resolved_prop or resolved_prop.get("readOnly") is True:
                continue
            prop_type = resolved_prop.get("type")
            if prop_type in ("string", "integer", "number", "boolean"):
                chosen = (prop_name, prop_type)
                break
        if chosen is None:
            continue
        schema = _prepare_request_schema(rev, op)
        if not isinstance(schema, dict):
            continue
        prop_name, prop_type = chosen
        live_prop = _inline_property(rev, schema, prop_name)
        if not isinstance(live_prop, dict):
            continue
        if prop_type == "string":
            value = "bloodoas_only"
        elif prop_type in ("integer", "number"):
            value = 1
        else:
            value = True
        live_prop["enum"] = [value]
        return rev, "restricted request property %r to enum [%r] for %s %s" % (
            prop_name,
            value,
            method.upper(),
            path,
        )
    return None


def mutation_request_additional_properties_tightened(doc):
    rev = copy.deepcopy(doc)
    for path, item, method, op in _iter_ops(rev):
        body = _request_body_resolved(rev, op)
        if not isinstance(body, dict):
            continue
        _media_type, entry = _media_entry(body)
        if entry is None:
            continue
        root = _resolve_ref(rev, entry["schema"])
        if not isinstance(root, dict):
            continue
        if not (root.get("type") == "object" or isinstance(root.get("properties"), dict)):
            continue
        if "additionalProperties" in root:
            existing = root.get("additionalProperties")
            if existing is True:
                pass
            else:
                continue
        schema = _prepare_request_schema(rev, op)
        if not isinstance(schema, dict):
            continue
        schema["additionalProperties"] = False
        return rev, "set additionalProperties: false on request body schema of %s %s" % (
            method.upper(),
            path,
        )
    return None


def mutation_request_body_constraint_tightened(doc):
    rev = copy.deepcopy(doc)
    for path, item, method, op in _iter_ops(rev):
        body = _request_body_resolved(rev, op)
        if not isinstance(body, dict):
            continue
        _media_type, entry = _media_entry(body)
        if entry is None:
            continue
        root = _resolve_ref(rev, entry["schema"])
        plan = _tighten_root_plan(root)
        if plan is None:
            continue
        schema = _prepare_request_schema(rev, op)
        if not isinstance(schema, dict):
            continue
        key, old_value, new_value = plan
        schema[key] = new_value
        old_text = "(unset)" if old_value is None else str(old_value)
        return rev, "tightened request body %s %s -> %s for %s %s" % (
            key,
            old_text,
            new_value,
            method.upper(),
            path,
        )
    return None


def mutation_response_body_constraint_loosened(doc):
    rev = copy.deepcopy(doc)
    for path, item, method, op in _iter_ops(rev):
        responses = op.get("responses")
        if not isinstance(responses, dict):
            continue
        for status in _status_keys(responses):
            raw = responses.get(status)
            if not isinstance(raw, dict):
                continue
            resp = _resolve_ref(rev, raw)
            if not isinstance(resp, dict):
                continue
            media = _media_schema(resp)
            if not media:
                continue
            root = _resolve_ref(rev, media["schema"])
            if not isinstance(root, dict):
                continue
            target_kind = None
            target_prop = None
            plan = _loosening_plan(root)
            if plan is not None:
                target_kind = "root"
            else:
                if root.get("type") == "array":
                    items = _resolve_ref(rev, root.get("items"))
                    plan = _loosening_plan(items)
                    if plan is not None:
                        target_kind = "root-items"
                if plan is None:
                    props = root.get("properties")
                    if isinstance(props, dict):
                        for prop_name, prop_schema in props.items():
                            resolved_prop = _resolve_ref(rev, prop_schema)
                            if not isinstance(resolved_prop, dict):
                                continue
                            if resolved_prop.get("type") != "array":
                                continue
                            items = _resolve_ref(rev, resolved_prop.get("items"))
                            plan = _loosening_plan(items)
                            if plan is not None:
                                target_kind = "property-items"
                                target_prop = prop_name
                                break
            if plan is None:
                continue
            live_resp = _inline_dict(rev, responses, status)
            schema = _clone_response_schema(rev, live_resp)
            if not isinstance(schema, dict):
                continue
            if target_kind == "root":
                target = schema
                where = "response body"
            elif target_kind == "root-items":
                target = _inline_items(rev, schema)
                where = "response body items"
            else:
                live_prop = _inline_property(rev, schema, target_prop)
                if not isinstance(live_prop, dict):
                    continue
                target = _inline_items(rev, live_prop)
                where = "response property %r items" % target_prop
            if not isinstance(target, dict):
                continue
            key, old_value = plan
            if key not in target:
                continue
            del target[key]
            return rev, "loosened %s %s from %r on %s %s %s" % (
                where,
                key,
                old_value,
                method.upper(),
                path,
                status,
            )
    return None


def mutation_request_property_read_only_added(doc):
    rev = copy.deepcopy(doc)
    for path, item, method, op in _iter_ops(rev):
        body = _request_body_resolved(rev, op)
        if not isinstance(body, dict):
            continue
        _media_type, entry = _media_entry(body)
        if entry is None:
            continue
        root = _resolve_ref(rev, entry["schema"])
        if not isinstance(root, dict):
            continue
        props = root.get("properties")
        if not isinstance(props, dict):
            continue
        chosen = None
        for prop_name, prop_schema in props.items():
            resolved_prop = _resolve_ref(rev, prop_schema)
            if not isinstance(resolved_prop, dict):
                continue
            if resolved_prop.get("readOnly") is True:
                continue
            if resolved_prop.get("writeOnly") is True:
                continue
            chosen = prop_name
            break
        if chosen is None:
            continue
        schema = _prepare_request_schema(rev, op)
        live_prop = _inline_property(rev, schema, chosen)
        if not isinstance(live_prop, dict):
            continue
        live_prop["readOnly"] = True
        return rev, "marked request property %r readOnly for %s %s" % (
            chosen,
            method.upper(),
            path,
        )
    return None


def mutation_response_property_write_only_added(doc):
    rev = copy.deepcopy(doc)
    for path, item, method, op in _iter_ops(rev):
        responses = op.get("responses")
        if not isinstance(responses, dict):
            continue
        for status in _status_keys(responses):
            raw = responses.get(status)
            if not isinstance(raw, dict):
                continue
            resp = _resolve_ref(rev, raw)
            if not isinstance(resp, dict):
                continue
            media = _media_schema(resp)
            if not media:
                continue
            root = _resolve_ref(rev, media["schema"])
            if not isinstance(root, dict):
                continue
            props = root.get("properties")
            if not isinstance(props, dict):
                continue
            required = root.get("required")
            required_names = set()
            if isinstance(required, list):
                for value in required:
                    if isinstance(value, str):
                        required_names.add(value)
            chosen = None
            for prop_name, prop_schema in props.items():
                if prop_name not in required_names:
                    continue
                resolved_prop = _resolve_ref(rev, prop_schema)
                if isinstance(resolved_prop, dict) and resolved_prop.get("writeOnly") is not True:
                    chosen = prop_name
                    break
            if chosen is None:
                for prop_name, prop_schema in props.items():
                    resolved_prop = _resolve_ref(rev, prop_schema)
                    if isinstance(resolved_prop, dict) and resolved_prop.get("writeOnly") is not True:
                        chosen = prop_name
                        break
            if chosen is None:
                continue
            live_resp = _inline_dict(rev, responses, status)
            schema = _clone_response_schema(rev, live_resp)
            live_prop = _inline_property(rev, schema, chosen)
            if not isinstance(live_prop, dict):
                continue
            live_prop["writeOnly"] = True
            return rev, "marked response property %r writeOnly in %s %s %s" % (
                chosen,
                method.upper(),
                path,
                status,
            )
    return None


def mutation_response_header_type_changed(doc):
    rev = copy.deepcopy(doc)
    for path, item, method, op in _iter_ops(rev):
        responses = op.get("responses")
        if not isinstance(responses, dict):
            continue
        for status in _status_keys(responses):
            raw = responses.get(status)
            if not isinstance(raw, dict):
                continue
            resp = _resolve_ref(rev, raw)
            if not isinstance(resp, dict):
                continue
            headers = resp.get("headers")
            if not isinstance(headers, dict):
                continue
            chosen = None
            for header_name, header_value in headers.items():
                resolved_header = _resolve_ref(rev, header_value)
                if not isinstance(resolved_header, dict):
                    continue
                header_schema = resolved_header.get("schema")
                if not isinstance(header_schema, dict):
                    continue
                resolved_schema = _resolve_ref(rev, header_schema)
                if not isinstance(resolved_schema, dict):
                    continue
                header_type = resolved_schema.get("type")
                if header_type == "string":
                    chosen = (header_name, "string", "integer")
                    break
                if header_type == "integer":
                    chosen = (header_name, "integer", "string")
                    break
            if chosen is None:
                continue
            header_name, old_type, new_type = chosen
            live_resp = _inline_dict(rev, responses, status)
            live_headers = live_resp.get("headers") if isinstance(live_resp, dict) else None
            live_header = _inline_dict(rev, live_headers, header_name)
            if not isinstance(live_header, dict):
                continue
            live_schema = live_header.get("schema")
            if isinstance(live_schema, dict) and "$ref" in live_schema:
                resolved_schema = _resolve_ref(rev, live_schema)
                if not isinstance(resolved_schema, dict):
                    continue
                clone = copy.deepcopy(resolved_schema)
                live_header["schema"] = clone
                live_schema = clone
            if not isinstance(live_schema, dict):
                continue
            live_schema["type"] = new_type
            return rev, "changed response header %r type %s -> %s in %s %s %s" % (
                header_name,
                old_type,
                new_type,
                method.upper(),
                path,
                status,
            )
    return None


def mutation_request_media_type_removed(doc):
    rev = copy.deepcopy(doc)
    for path, item, method, op in _iter_ops(rev):
        body = _request_body_resolved(rev, op)
        if not isinstance(body, dict):
            continue
        content = body.get("content")
        if not isinstance(content, dict) or len(content) < 2:
            continue
        media_type = sorted(content.keys())[-1]
        rb = op.get("requestBody")
        if isinstance(rb, dict) and "$ref" in rb:
            live_body = copy.deepcopy(body)
            op["requestBody"] = live_body
        else:
            live_body = rb
        live_content = live_body.get("content") if isinstance(live_body, dict) else None
        if not isinstance(live_content, dict) or media_type not in live_content:
            continue
        del live_content[media_type]
        return rev, "removed request media type %r from %s %s" % (
            media_type,
            method.upper(),
            path,
        )
    return None


def mutation_response_content_schema_removed(doc):
    rev = copy.deepcopy(doc)
    for path, item, method, op in _iter_ops(rev):
        responses = op.get("responses")
        if not isinstance(responses, dict):
            continue
        for status in _status_keys(responses):
            raw = responses.get(status)
            if not isinstance(raw, dict):
                continue
            resp = _resolve_ref(rev, raw)
            if not isinstance(resp, dict):
                continue
            media_type, entry = _media_entry(resp)
            if entry is None:
                continue
            live_resp = _inline_dict(rev, responses, status)
            live_content = live_resp.get("content") if isinstance(live_resp, dict) else None
            live_entry = live_content.get(media_type) if isinstance(live_content, dict) else None
            if not isinstance(live_entry, dict) or "schema" not in live_entry:
                continue
            del live_entry["schema"]
            return rev, "removed schema from response media type %r in %s %s %s" % (
                media_type,
                method.upper(),
                path,
                status,
            )
    return None


def _is_openapi_31(doc):
    version = doc.get("openapi")
    return isinstance(version, str) and version.startswith("3.1")


def _type_list_label(values):
    return " | ".join(str(value) for value in values)


def _scalar_value(schema_type):
    if schema_type == "string":
        return "bloodoas_only"
    if schema_type in ("integer", "number"):
        return 1
    if schema_type == "boolean":
        return True
    return None


def _allows_null(schema):
    if not isinstance(schema, dict):
        return False
    if schema.get("nullable") is True:
        return True
    schema_type = schema.get("type")
    return isinstance(schema_type, list) and "null" in schema_type


def _iter_object_parameters(rev):
    """Yield non-path parameters whose resolved schema is an object with properties."""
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
                location = resolved.get("in")
                if location not in ("query", "header", "cookie"):
                    continue
                schema = resolved.get("schema")
                if not isinstance(schema, dict):
                    continue
                resolved_schema = _resolve_ref(rev, schema) if "$ref" in schema else schema
                if not isinstance(resolved_schema, dict):
                    continue
                props = resolved_schema.get("properties")
                if not isinstance(props, dict) or not props:
                    continue
                yield (
                    path,
                    method,
                    op,
                    holder,
                    params,
                    idx,
                    param,
                    resolved,
                    resolved_schema,
                )


def _live_parameter(params, idx, param, resolved):
    if "$ref" in param:
        clone = copy.deepcopy(resolved)
        params[idx] = clone
        return clone
    return resolved


def _live_parameter_schema(rev, live_param):
    schema = live_param.get("schema")
    if not isinstance(schema, dict):
        return None
    if "$ref" in schema:
        resolved = _resolve_ref(rev, schema)
        if not isinstance(resolved, dict):
            return None
        clone = copy.deepcopy(resolved)
        live_param["schema"] = clone
        return clone
    return schema


def _object_parameter_props(resolved_schema):
    props = resolved_schema.get("properties")
    if not isinstance(props, dict):
        return {}
    return props


def mutation_parameter_property_required_added(doc):
    rev = copy.deepcopy(doc)
    for (
        path,
        method,
        _op,
        _holder,
        params,
        idx,
        param,
        resolved,
        resolved_schema,
    ) in _iter_object_parameters(rev):
        props = _object_parameter_props(resolved_schema)
        required = resolved_schema.get("required")
        required_names = (
            {name for name in required if isinstance(name, str)}
            if isinstance(required, list)
            else set()
        )
        candidates = sorted(name for name in props if name not in required_names)
        if not candidates:
            continue
        prop = candidates[0]
        live_param = _live_parameter(params, idx, param, resolved)
        live_schema = _live_parameter_schema(rev, live_param)
        if not isinstance(live_schema, dict):
            continue
        live_required = live_schema.get("required")
        if isinstance(live_required, list):
            live_schema["required"] = list(live_required) + [prop]
        else:
            live_schema["required"] = [prop]
        return rev, "made property %r of %s parameter %r required for %s %s" % (
            prop,
            resolved.get("in"),
            resolved.get("name"),
            method.upper(),
            path,
        )
    return None


def mutation_parameter_property_removed(doc):
    rev = copy.deepcopy(doc)
    for (
        path,
        method,
        _op,
        _holder,
        params,
        idx,
        param,
        resolved,
        resolved_schema,
    ) in _iter_object_parameters(rev):
        props = _object_parameter_props(resolved_schema)
        if len(props) < 2:
            continue
        prop = sorted(props.keys())[0]
        live_param = _live_parameter(params, idx, param, resolved)
        live_schema = _live_parameter_schema(rev, live_param)
        if not isinstance(live_schema, dict):
            continue
        live_props = live_schema.get("properties")
        if not isinstance(live_props, dict) or prop not in live_props:
            continue
        del live_props[prop]
        if isinstance(live_schema.get("required"), list):
            live_schema["required"] = [
                name for name in live_schema["required"] if name != prop
            ]
        return rev, "removed property %r from %s parameter %r for %s %s" % (
            prop,
            resolved.get("in"),
            resolved.get("name"),
            method.upper(),
            path,
        )
    return None


def mutation_parameter_property_type_changed(doc):
    rev = copy.deepcopy(doc)
    toggles = {
        "string": "integer",
        "integer": "string",
        "number": "string",
        "boolean": "string",
    }
    for (
        path,
        method,
        _op,
        _holder,
        params,
        idx,
        param,
        resolved,
        resolved_schema,
    ) in _iter_object_parameters(rev):
        props = _object_parameter_props(resolved_schema)
        chosen = None
        for prop_name in sorted(props.keys()):
            prop_schema = _resolve_ref(rev, props[prop_name])
            if not isinstance(prop_schema, dict):
                continue
            old_type = prop_schema.get("type")
            if old_type in toggles:
                chosen = (prop_name, old_type, toggles[old_type])
                break
        if chosen is None:
            continue
        prop_name, old_type, new_type = chosen
        live_param = _live_parameter(params, idx, param, resolved)
        live_schema = _live_parameter_schema(rev, live_param)
        live_prop = _inline_property(rev, live_schema, prop_name)
        if not isinstance(live_prop, dict):
            continue
        live_prop["type"] = new_type
        return rev, "changed property %r type %s -> %s of %s parameter %r for %s %s" % (
            prop_name,
            old_type,
            new_type,
            resolved.get("in"),
            resolved.get("name"),
            method.upper(),
            path,
        )
    return None


def mutation_parameter_property_enum_values_removed(doc):
    rev = copy.deepcopy(doc)
    for (
        path,
        method,
        _op,
        _holder,
        params,
        idx,
        param,
        resolved,
        resolved_schema,
    ) in _iter_object_parameters(rev):
        props = _object_parameter_props(resolved_schema)
        chosen = None
        for prop_name in sorted(props.keys()):
            prop_schema = _resolve_ref(rev, props[prop_name])
            if not isinstance(prop_schema, dict):
                continue
            enum = prop_schema.get("enum")
            if isinstance(enum, list) and len(enum) >= 2:
                chosen = (prop_name, enum[0])
                break
        if chosen is None:
            continue
        prop_name, removed_value = chosen
        live_param = _live_parameter(params, idx, param, resolved)
        live_schema = _live_parameter_schema(rev, live_param)
        live_prop = _inline_property(rev, live_schema, prop_name)
        if not isinstance(live_prop, dict):
            continue
        enum = live_prop.get("enum")
        if not isinstance(enum, list) or len(enum) < 2:
            continue
        live_prop["enum"] = enum[1:]
        return rev, (
            "removed enum value %r from property %r of %s parameter %r for %s %s"
            % (
                removed_value,
                prop_name,
                resolved.get("in"),
                resolved.get("name"),
                method.upper(),
                path,
            )
        )
    return None


def mutation_parameter_property_nullable_changed(doc):
    rev = copy.deepcopy(doc)
    for (
        path,
        method,
        _op,
        _holder,
        params,
        idx,
        param,
        resolved,
        resolved_schema,
    ) in _iter_object_parameters(rev):
        props = _object_parameter_props(resolved_schema)
        chosen = None
        for prop_name in sorted(props.keys()):
            prop_schema = _resolve_ref(rev, props[prop_name])
            if _allows_null(prop_schema):
                chosen = prop_name
                break
        if chosen is None:
            continue
        live_param = _live_parameter(params, idx, param, resolved)
        live_schema = _live_parameter_schema(rev, live_param)
        live_prop = _inline_property(rev, live_schema, chosen)
        if not isinstance(live_prop, dict):
            continue
        if live_prop.get("nullable") is True:
            live_prop["nullable"] = False
        schema_type = live_prop.get("type")
        if isinstance(schema_type, list) and "null" in schema_type:
            remaining = [value for value in schema_type if value != "null"]
            if not remaining:
                continue
            live_prop["type"] = remaining[0] if len(remaining) == 1 else remaining
        if _allows_null(live_prop):
            continue
        return rev, (
            "made property %r of %s parameter %r non-nullable for %s %s"
            % (
                chosen,
                resolved.get("in"),
                resolved.get("name"),
                method.upper(),
                path,
            )
        )
    return None


def mutation_type_list_narrowed(doc):
    if not _is_openapi_31(doc):
        return None
    rev = copy.deepcopy(doc)
    for path, item, method, op in _iter_ops(rev):
        body = _request_body_resolved(rev, op)
        if not isinstance(body, dict):
            continue
        _media_type, entry = _media_entry(body)
        if entry is None:
            continue
        root = _resolve_ref(rev, entry["schema"])
        if not isinstance(root, dict):
            continue
        target = None
        root_type = root.get("type")
        if isinstance(root_type, list):
            non_null = [value for value in root_type if value != "null"]
            if non_null and len(root_type) > 1:
                target = ("root", None, non_null[0], list(root_type))
        if target is None:
            props = root.get("properties")
            if isinstance(props, dict):
                for prop_name in sorted(props.keys()):
                    prop_schema = _resolve_ref(rev, props[prop_name])
                    if not isinstance(prop_schema, dict):
                        continue
                    prop_type = prop_schema.get("type")
                    if not isinstance(prop_type, list):
                        continue
                    non_null = [value for value in prop_type if value != "null"]
                    if non_null and len(prop_type) > 1:
                        target = ("property", prop_name, non_null[0], list(prop_type))
                        break
        if target is None:
            continue
        kind, prop_name, removed_type, old_types = target
        new_types = list(old_types)
        new_types.remove(removed_type)
        if not new_types:
            continue
        schema = _prepare_request_schema(rev, op)
        if not isinstance(schema, dict):
            continue
        if kind == "root":
            schema["type"] = new_types
            where = "request schema"
        else:
            live_prop = _inline_property(rev, schema, prop_name)
            if not isinstance(live_prop, dict):
                continue
            live_prop["type"] = new_types
            where = "request property %r" % prop_name
        return rev, "narrowed %s type list %s -> %s for %s %s" % (
            where,
            _type_list_label(old_types),
            _type_list_label(new_types),
            method.upper(),
            path,
        )
    return None


def mutation_type_list_widened(doc):
    if not _is_openapi_31(doc):
        return None
    rev = copy.deepcopy(doc)
    scalar_types = ("string", "integer", "number", "boolean")
    for path, item, method, op in _iter_ops(rev):
        responses = op.get("responses")
        if not isinstance(responses, dict):
            continue
        for status in _status_keys(responses):
            raw = responses.get(status)
            if not isinstance(raw, dict):
                continue
            resp = _resolve_ref(rev, raw)
            if not isinstance(resp, dict):
                continue
            media = _media_schema(resp)
            if not media:
                continue
            root = _resolve_ref(rev, media["schema"])
            if not isinstance(root, dict):
                continue
            target = None
            root_type = root.get("type")
            if isinstance(root_type, str) and root_type in scalar_types:
                target = ("root", None, root_type)
            if target is None:
                props = root.get("properties")
                if isinstance(props, dict):
                    for prop_name in sorted(props.keys()):
                        prop_schema = _resolve_ref(rev, props[prop_name])
                        if not isinstance(prop_schema, dict):
                            continue
                        prop_type = prop_schema.get("type")
                        if isinstance(prop_type, str) and prop_type in scalar_types:
                            target = ("property", prop_name, prop_type)
                            break
            if target is None:
                continue
            kind, prop_name, old_type = target
            added_type = "number" if old_type != "number" else "string"
            new_types = [old_type, added_type]
            live_resp = _inline_dict(rev, responses, status)
            schema = _clone_response_schema(rev, live_resp)
            if not isinstance(schema, dict):
                continue
            if kind == "root":
                schema["type"] = new_types
                where = "response schema"
            else:
                live_prop = _inline_property(rev, schema, prop_name)
                if not isinstance(live_prop, dict):
                    continue
                live_prop["type"] = new_types
                where = "response property %r" % prop_name
            return rev, "widened %s type list %s -> %s in %s %s %s" % (
                where,
                old_type,
                _type_list_label(new_types),
                method.upper(),
                path,
                status,
            )
    return None


def mutation_request_body_enum_added(doc):
    rev = copy.deepcopy(doc)
    for path, item, method, op in _iter_ops(rev):
        body = _request_body_resolved(rev, op)
        if not isinstance(body, dict):
            continue
        _media_type, entry = _media_entry(body)
        if entry is None:
            continue
        root = _resolve_ref(rev, entry["schema"])
        if not isinstance(root, dict):
            continue
        target = None
        root_type = root.get("type")
        if isinstance(root_type, str) and root_type in ("string", "integer", "number", "boolean"):
            if "enum" not in root:
                target = ("root", None, root_type)
        if target is None and root_type == "array":
            items = _resolve_ref(rev, root.get("items"))
            if isinstance(items, dict):
                item_type = items.get("type")
                if (
                    isinstance(item_type, str)
                    and item_type in ("string", "integer", "number", "boolean")
                    and "enum" not in items
                ):
                    target = ("items", None, item_type)
        if target is None:
            for keyword in ("oneOf", "anyOf"):
                branches = root.get(keyword)
                if not isinstance(branches, list):
                    continue
                for index, branch in enumerate(branches):
                    resolved_branch = _resolve_ref(rev, branch)
                    if not isinstance(resolved_branch, dict):
                        continue
                    branch_type = resolved_branch.get("type")
                    if (
                        isinstance(branch_type, str)
                        and branch_type in ("string", "integer", "number", "boolean")
                        and "enum" not in resolved_branch
                    ):
                        target = (keyword, index, branch_type)
                        break
                if target is not None:
                    break
        if target is None:
            continue
        kind, branch_index, value_type = target
        value = _scalar_value(value_type)
        schema = _prepare_request_schema(rev, op)
        if not isinstance(schema, dict):
            continue
        if kind == "root":
            schema["enum"] = [value]
            where = "request body schema"
        elif kind == "items":
            live_items = _inline_items(rev, schema)
            if not isinstance(live_items, dict):
                continue
            live_items["enum"] = [value]
            where = "request body array items"
        else:
            branches = schema.get(kind)
            if not isinstance(branches, list) or branch_index >= len(branches):
                continue
            branch = branches[branch_index]
            if isinstance(branch, dict) and "$ref" in branch:
                resolved_branch = _resolve_ref(rev, branch)
                if not isinstance(resolved_branch, dict):
                    continue
                branch = copy.deepcopy(resolved_branch)
                branches[branch_index] = branch
            if not isinstance(branch, dict):
                continue
            branch["enum"] = [value]
            where = "request body %s branch" % kind
        return rev, "added enum [%r] to %s of %s %s" % (
            value,
            where,
            method.upper(),
            path,
        )
    return None


def mutation_const_added(doc):
    rev = copy.deepcopy(doc)
    for path, item, method, op in _iter_ops(rev):
        body = _request_body_resolved(rev, op)
        if not isinstance(body, dict):
            continue
        _media_type, entry = _media_entry(body)
        if entry is None:
            continue
        root = _resolve_ref(rev, entry["schema"])
        if not isinstance(root, dict):
            continue
        props = root.get("properties")
        if not isinstance(props, dict):
            continue
        chosen = None
        for prop_name, prop_schema in props.items():
            resolved_prop = _resolve_ref(rev, prop_schema)
            if not isinstance(resolved_prop, dict):
                continue
            if "const" in resolved_prop or "enum" in resolved_prop:
                continue
            if resolved_prop.get("readOnly") is True:
                continue
            prop_type = resolved_prop.get("type")
            if prop_type in ("string", "integer", "number", "boolean"):
                chosen = (prop_name, prop_type)
                break
        if chosen is None:
            continue
        prop_name, prop_type = chosen
        value = _scalar_value(prop_type)
        if prop_type == "string":
            value = "bloodoas_const"
        schema = _prepare_request_schema(rev, op)
        live_prop = _inline_property(rev, schema, prop_name)
        if not isinstance(live_prop, dict):
            continue
        live_prop["const"] = value
        return rev, "added const %r to request property %r for %s %s" % (
            value,
            prop_name,
            method.upper(),
            path,
        )
    return None


def mutation_const_changed(doc):
    rev = copy.deepcopy(doc)
    for path, item, method, op in _iter_ops(rev):
        body = _request_body_resolved(rev, op)
        if not isinstance(body, dict):
            continue
        _media_type, entry = _media_entry(body)
        if entry is None:
            continue
        root = _resolve_ref(rev, entry["schema"])
        if not isinstance(root, dict):
            continue
        props = root.get("properties")
        if not isinstance(props, dict):
            continue
        chosen = None
        for prop_name, prop_schema in props.items():
            resolved_prop = _resolve_ref(rev, prop_schema)
            if not isinstance(resolved_prop, dict) or "const" not in resolved_prop:
                continue
            old_value = resolved_prop.get("const")
            if isinstance(old_value, str):
                new_value = old_value + "_changed"
            elif isinstance(old_value, bool):
                new_value = not old_value
            elif isinstance(old_value, (int, float)):
                new_value = old_value + 1
            else:
                continue
            chosen = (prop_name, old_value, new_value)
            break
        if chosen is None:
            continue
        prop_name, old_value, new_value = chosen
        schema = _prepare_request_schema(rev, op)
        live_prop = _inline_property(rev, schema, prop_name)
        if not isinstance(live_prop, dict):
            continue
        live_prop["const"] = new_value
        return rev, "changed request property %r const %r -> %r for %s %s" % (
            prop_name,
            old_value,
            new_value,
            method.upper(),
            path,
        )
    for path, item, method, op in _iter_ops(rev):
        responses = op.get("responses")
        if not isinstance(responses, dict):
            continue
        for status in _status_keys(responses):
            raw = responses.get(status)
            if not isinstance(raw, dict):
                continue
            resp = _resolve_ref(rev, raw)
            if not isinstance(resp, dict):
                continue
            media = _media_schema(resp)
            if not media:
                continue
            root = _resolve_ref(rev, media["schema"])
            if not isinstance(root, dict):
                continue
            props = root.get("properties")
            if not isinstance(props, dict):
                continue
            chosen = None
            for prop_name, prop_schema in props.items():
                resolved_prop = _resolve_ref(rev, prop_schema)
                if not isinstance(resolved_prop, dict) or "const" not in resolved_prop:
                    continue
                old_value = resolved_prop.get("const")
                if isinstance(old_value, str):
                    new_value = old_value + "_changed"
                elif isinstance(old_value, bool):
                    new_value = not old_value
                elif isinstance(old_value, (int, float)):
                    new_value = old_value + 1
                else:
                    continue
                chosen = (prop_name, old_value, new_value)
                break
            if chosen is None:
                continue
            prop_name, old_value, new_value = chosen
            live_resp = _inline_dict(rev, responses, status)
            schema = _clone_response_schema(rev, live_resp)
            live_prop = _inline_property(rev, schema, prop_name)
            if not isinstance(live_prop, dict):
                continue
            live_prop["const"] = new_value
            return rev, (
                "changed response property %r const %r -> %r in %s %s %s"
                % (
                    prop_name,
                    old_value,
                    new_value,
                    method.upper(),
                    path,
                    status,
                )
            )
    return None


def mutation_dependent_required_added(doc):
    rev = copy.deepcopy(doc)
    for path, item, method, op in _iter_ops(rev):
        body = _request_body_resolved(rev, op)
        if not isinstance(body, dict):
            continue
        _media_type, entry = _media_entry(body)
        if entry is None:
            continue
        root = _resolve_ref(rev, entry["schema"])
        if not isinstance(root, dict):
            continue
        props = root.get("properties")
        if not isinstance(props, dict) or len(props) < 2:
            continue
        if "dependentRequired" in root:
            continue
        names = sorted(props.keys())
        trigger, dependent = names[0], names[1]
        schema = _prepare_request_schema(rev, op)
        if not isinstance(schema, dict):
            continue
        schema["dependentRequired"] = {trigger: [dependent]}
        return rev, (
            "added request body dependentRequired %r -> [%r] for %s %s"
            % (trigger, dependent, method.upper(), path)
        )
    return None


def mutation_dependent_required_changed(doc):
    rev = copy.deepcopy(doc)
    for path, item, method, op in _iter_ops(rev):
        body = _request_body_resolved(rev, op)
        if not isinstance(body, dict):
            continue
        _media_type, entry = _media_entry(body)
        if entry is None:
            continue
        root = _resolve_ref(rev, entry["schema"])
        if not isinstance(root, dict):
            continue
        deps = root.get("dependentRequired")
        if not isinstance(deps, dict) or not deps:
            continue
        trigger = next(iter(deps.keys()))
        current = deps.get(trigger)
        if not isinstance(current, list) or not current:
            continue
        props = root.get("properties") if isinstance(root.get("properties"), dict) else {}
        replacement = None
        for name in sorted(props.keys()):
            if name != trigger and name not in current:
                replacement = name
                break
        if replacement is None:
            continue
        schema = _prepare_request_schema(rev, op)
        if not isinstance(schema, dict):
            continue
        live_deps = schema.get("dependentRequired")
        if not isinstance(live_deps, dict) or trigger not in live_deps:
            continue
        live_deps[trigger] = list(live_deps[trigger]) + [replacement]
        return rev, (
            "changed request body dependentRequired %r to also require %r for %s %s"
            % (trigger, replacement, method.upper(), path)
        )
    return None


def mutation_webhook_removed(doc):
    rev = copy.deepcopy(doc)
    webhooks = rev.get("webhooks")
    if not isinstance(webhooks, dict) or not webhooks:
        return None
    name = next(iter(webhooks.keys()))
    del webhooks[name]
    return rev, "removed webhook %r" % name


def mutation_webhook_operation_removed(doc):
    rev = copy.deepcopy(doc)
    webhooks = rev.get("webhooks")
    if not isinstance(webhooks, dict) or not webhooks:
        return None
    for name, item in webhooks.items():
        if not isinstance(item, dict):
            continue
        for method in HTTP_METHODS:
            if isinstance(item.get(method), dict):
                del item[method]
                return rev, "removed %s operation from webhook %r" % (
                    method.upper(),
                    name,
                )
    return None


def mutation_callback_removed(doc):
    rev = copy.deepcopy(doc)
    for path, item, method, op in _iter_ops(rev):
        callbacks = op.get("callbacks")
        if not isinstance(callbacks, dict) or not callbacks:
            continue
        name = next(iter(callbacks.keys()))
        del callbacks[name]
        return rev, "removed callback %r from %s %s" % (
            name,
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
    (
        "security-scheme-removed",
        "remove first security scheme referenced by security",
        mutation_security_scheme_removed,
    ),
    (
        "response-header-removed",
        "remove first response header from first response that documents one",
        mutation_response_header_removed,
    ),
    (
        "response-union-branch-removed",
        "remove last branch from first response oneOf/anyOf with at least two branches",
        mutation_response_union_branch_removed,
    ),
    (
        "nested-response-property-removed",
        "remove first nested property from first response object with a nested object property",
        mutation_nested_response_property_removed,
    ),
    (
        "parameter-serialization-changed",
        "flip effective explode on first query/header/cookie/path parameter",
        mutation_parameter_serialization_changed,
    ),
    (
        "request-property-enum-added",
        "restrict first unenumerated scalar request property to a single-value enum",
        mutation_request_property_enum_added,
    ),
    (
        "request-additional-properties-tightened",
        "set additionalProperties false on first open request body object schema",
        mutation_request_additional_properties_tightened,
    ),
    (
        "request-body-constraint-tightened",
        "add or tighten a root constraint on first eligible request body schema",
        mutation_request_body_constraint_tightened,
    ),
    (
        "response-body-constraint-loosened",
        "remove a root or array-item constraint from first eligible response body schema",
        mutation_response_body_constraint_loosened,
    ),
    (
        "request-property-read-only-added",
        "mark first writable request property readOnly",
        mutation_request_property_read_only_added,
    ),
    (
        "response-property-write-only-added",
        "mark first response property (preferring required) writeOnly",
        mutation_response_property_write_only_added,
    ),
    (
        "response-header-type-changed",
        "change first string/integer response header schema type to the other type",
        mutation_response_header_type_changed,
    ),
    (
        "request-media-type-removed",
        "remove one media type from first request body with multiple media types",
        mutation_request_media_type_removed,
    ),
    (
        "response-content-schema-removed",
        "remove the schema from first response media type that has one",
        mutation_response_content_schema_removed,
    ),
    (
        "parameter-property-required-added",
        "make first optional property of first object query/header/cookie parameter required",
        mutation_parameter_property_required_added,
    ),
    (
        "parameter-property-removed",
        "remove first property from first object query/header/cookie parameter with multiple properties",
        mutation_parameter_property_removed,
    ),
    (
        "parameter-property-type-changed",
        "toggle scalar type of first property in first object query/header/cookie parameter",
        mutation_parameter_property_type_changed,
    ),
    (
        "parameter-property-enum-values-removed",
        "remove first enum value from first enum property of an object query/header/cookie parameter",
        mutation_parameter_property_enum_values_removed,
    ),
    (
        "parameter-property-nullable-changed",
        "make first nullable property of an object query/header/cookie parameter non-nullable",
        mutation_parameter_property_nullable_changed,
    ),
    (
        "type-list-narrowed",
        "remove a non-null type from first OpenAPI 3.1 request schema/property type list",
        mutation_type_list_narrowed,
    ),
    (
        "type-list-widened",
        "convert first OpenAPI 3.1 response scalar schema/property to a wider type list",
        mutation_type_list_widened,
    ),
    (
        "request-body-enum-added",
        "add a single-value enum to first unenumerated scalar request body root, array items or union branch",
        mutation_request_body_enum_added,
    ),
    (
        "const-added",
        "add const to first unenumerated scalar request property",
        mutation_const_added,
    ),
    (
        "const-changed",
        "change first existing const on a request or response body property",
        mutation_const_changed,
    ),
    (
        "dependent-required-added",
        "add dependentRequired entry to first request body object schema with two properties",
        mutation_dependent_required_added,
    ),
    (
        "dependent-required-changed",
        "extend first existing dependentRequired entry in a request body object schema",
        mutation_dependent_required_changed,
    ),
    (
        "webhook-removed",
        "remove first top-level webhook",
        mutation_webhook_removed,
    ),
    (
        "webhook-operation-removed",
        "remove first operation from first top-level webhook",
        mutation_webhook_operation_removed,
    ),
    (
        "callback-removed",
        "remove first callback from first operation that declares callbacks",
        mutation_callback_removed,
    ),
)


def _validate_revision(base_doc, revision):
    """Validate a generated revision and return its canonical JSON text."""
    if not isinstance(revision, dict):
        raise ValueError("mutation did not produce a JSON object")
    if "openapi" in base_doc and revision.get("openapi") != base_doc.get("openapi"):
        raise ValueError("mutation changed the openapi version")
    if "info" in base_doc and not isinstance(revision.get("info"), dict):
        raise ValueError("mutation removed the info object")
    if "paths" in base_doc and not isinstance(revision.get("paths"), dict):
        raise ValueError("mutation removed the paths object")
    encoded = json.dumps(revision, separators=(",", ":"), ensure_ascii=False)
    decoded = json.loads(encoded)
    if decoded == base_doc:
        raise ValueError("mutation produced no change")
    return encoded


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
        try:
            encoded = _validate_revision(base_doc, revision)
        except ValueError as exc:
            raise RuntimeError("%s: invalid generated revision: %s" % (variant, exc))
        path = out_dir / (variant + ".json")
        path.write_text(encoded, encoding="utf-8")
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
