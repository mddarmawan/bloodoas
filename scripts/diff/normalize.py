#!/usr/bin/env python3
"""Normalize BloodOAS and oasdiff breaking findings into comparable change keys.

Both tools report findings as human strings (oasdiff) or semi-structured findings
with a subject string (BloodOAS). A change key is:

    (scope, family, target)

- scope: "METHOD /normalized/path" or "global". Path parameter names are erased
  so a paired rename such as /pets/{id} -> /pets/{petId} matches.
- family: the BloodOAS rule name for the change category (oasdiff ids are mapped
  onto BloodOAS families where an equivalent exists).
- target: canonical location. Examples: "request:property:customer/email",
  "response:200:property:order/lines/items/amount", "param:query:limit",
  "response:200:header:X-Cache", "scheme:oauth:flow:clientCredentials:field:tokenUrl".

Matching is deliberately semantic, not just rule-name equality, and deliberately
does not hide differences in reporting granularity: multiple oasdiff findings
that share a key (for example two enum values removed from one property, or a
parameter moved from query to header producing a removal plus a required
addition) collapse onto one BloodOAS finding for that location.
"""

import re

HTTP_METHODS = ("get", "put", "post", "delete", "options", "head", "patch", "trace")


def normalize_path(path):
    if path is None:
        return ""
    normalized = re.sub(r"\{[^}]*\}", "{}", str(path))
    if not normalized.startswith("/"):
        normalized = "/" + normalized
    return normalized.rstrip("/") or "/"


def normalize_prop_bos(path):
    """BloodOAS property path -> slash form, with [] expanded to /items."""
    path = re.sub(r"(?:allOf|oneOf|anyOf)\[[^\]]*\]\.?", "", path)
    path = path.strip(".")
    parts = []
    for segment in path.split("."):
        if not segment:
            continue
        array_depth = 0
        while segment.endswith("[]"):
            segment = segment[:-2]
            array_depth += 1
        if segment:
            parts.append(segment)
        for _ in range(array_depth):
            parts.append("items")
    return "/".join(parts)


def normalize_prop_oas(path):
    """oasdiff property path (already slash separated) -> canonical slash form."""
    path = re.sub(r"(?:allOf|oneOf|anyOf)\[[^\]]*\]/?", "", path)
    return path.strip("/")


def _first(pattern, text, group=1, flags=0):
    match = re.search(pattern, text, flags)
    return match.group(group) if match else None


def _scope(method, path):
    if method and path:
        return "%s %s" % (str(method).upper(), normalize_path(path))
    return "global"


def _prop_target(prop, direction, status=None):
    if direction == "response":
        return "response:%s:property:%s" % (status or "?", prop)
    return "request:property:%s" % prop


def _media_target(media, direction, status=None):
    if direction == "response":
        return "response:%s:media:%s" % (status or "?", media)
    return "request:media:%s" % media


def _bos_param(subject):
    match = re.search(r"parameter '([^']+)' \(([^)]+)\)", subject)
    if match:
        return match.group(2), match.group(1)
    return None, None


def _bos_header(subject):
    match = re.search(r"header '([^']+)'", subject)
    return match.group(1) if match else None


def _bos_media(subject):
    match = re.search(r"media type '([^']+)'", subject)
    return match.group(1) if match else None


def _bos_property(subject):
    match = re.search(r"(?:property|field) '([^']+)'", subject)
    return match.group(1) if match else None


def _bos_scheme(subject):
    match = re.search(r"security scheme '([^']+)'", subject)
    return match.group(1) if match else None


def blood_entries(finding):
    """Return matching entries for one BloodOAS JSON finding.

    Each entry is a dict with key/family/target/scope/rule. Most findings yield
    one entry; parameter-location-changed yields two (old-location removal and
    new-location required addition) and a response array-root schema type change
    carries an alias key for oasdiff's response-property representation.
    """
    rule = finding.get("rule", "")
    subject = finding.get("subject", "") or ""
    method = finding.get("method")
    path = finding.get("path")
    scope = _scope(method, path)
    status = finding.get("response")
    direction = "response" if status is not None else "request"
    entries = []

    def add(family, target, entry_scope=None):
        entries.append(
            {
                "key": (entry_scope if entry_scope is not None else scope, family, target),
                "scope": entry_scope if entry_scope is not None else scope,
                "family": family,
                "target": target,
                "rule": rule,
            }
        )

    if rule == "operation-removed":
        add(rule, "operation")
    elif rule == "response-removed":
        add(rule, "status:%s" % status)
    elif rule == "response-property-removed":
        prop = normalize_prop_bos(_bos_property(subject) or "")
        add(rule, _prop_target(prop, "response", status))
    elif rule == "required-request-field-added":
        prop = normalize_prop_bos(_bos_property(subject) or "")
        add(rule, _prop_target(prop, "request"))
    elif rule in ("property-type-changed", "property-format-changed"):
        prop = normalize_prop_bos(_bos_property(subject) or "")
        add(rule, _prop_target(prop, direction, status))
    elif rule == "parameter-required-added":
        loc, name = _bos_param(subject)
        add(rule, "param:%s:%s" % (loc, name))
    elif rule == "request-property-removed":
        prop = normalize_prop_bos(_bos_property(subject) or "")
        add(rule, _prop_target(prop, "request"))
    elif rule == "enum-values-removed":
        prop = normalize_prop_bos(_bos_property(subject) or "")
        add(rule, _prop_target(prop, direction, status))
    elif rule == "parameter-removed":
        loc, name = _bos_param(subject)
        add(rule, "param:%s:%s" % (loc, name))
    elif rule == "nullable-changed":
        prop = normalize_prop_bos(_bos_property(subject) or "")
        add(rule, _prop_target(prop, direction, status))
    elif rule == "parameter-location-changed":
        match = re.search(r"parameter '([^']+)' moved from (\w+) to (\w+)", subject)
        if match:
            name, old, new = match.groups()
            add("parameter-removed", "param:%s:%s" % (old, name))
            add("parameter-required-added", "param:%s:%s" % (new, name))
        else:
            loc, name = _bos_param(subject)
            add(rule, "param:%s:%s" % (loc, name))
    elif rule == "request-body-required-added":
        add(rule, "request:body")
    elif rule == "media-type-removed":
        media = _bos_media(subject) or ""
        add(rule, _media_target(media, direction, status))
    elif rule == "response-header-removed":
        header = _bos_header(subject) or ""
        add(rule, "response:%s:header:%s" % (status or "?", header))
    elif rule == "response-property-required-removed":
        prop = normalize_prop_bos(_bos_property(subject) or "")
        add(rule, _prop_target(prop, "response", status))
    elif rule in (
        "parameter-enum-values-removed",
        "parameter-enum-added",
        "parameter-type-changed",
        "parameter-format-changed",
        "parameter-constraint-tightened",
        "parameter-serialization-changed",
        "parameter-content-type-changed",
    ):
        loc, name = _bos_param(subject)
        add(rule, "param:%s:%s" % (loc, name))
    elif rule == "request-property-constraint-tightened":
        prop = normalize_prop_bos(_bos_property(subject) or "")
        add(rule, _prop_target(prop, "request"))
    elif rule == "request-body-constraint-tightened":
        prop = _bos_property(subject)
        if prop:
            target = _prop_target(normalize_prop_bos(prop), "request")
            add(rule, target)
            # oasdiff reports array-item property constraints under its
            # request-property family; both describe the same schema node.
            add("request-property-constraint-tightened", target)
        else:
            add(rule, "request:schema")
    elif rule == "request-body-nullable-changed":
        prop = _bos_property(subject)
        if prop:
            target = _prop_target(normalize_prop_bos(prop), "request")
            add(rule, target)
            add("nullable-changed", target)
        else:
            add(rule, "request:schema")
    elif rule in ("response-property-became-nullable", "response-body-became-nullable"):
        prop = _bos_property(subject)
        if prop:
            target = _prop_target(normalize_prop_bos(prop), "response", status)
            add(rule, target)
            if rule == "response-body-became-nullable":
                add("response-property-became-nullable", target)
        else:
            add(rule, "response:%s:schema" % (status or "?"))
            # oasdiff omits the status code from response-body nullability text.
            add(rule, "response:?:schema")
    elif rule == "response-body-constraint-loosened":
        prop = _bos_property(subject)
        if prop:
            target = _prop_target(normalize_prop_bos(prop), "response", status)
            add(rule, target)
            add("response-property-constraint-loosened", target)
        else:
            add(rule, "response:%s:schema" % (status or "?"))
            # oasdiff omits the status code from response-body constraint text.
            add(rule, "response:?:schema")
    elif rule == "response-additional-properties-widened":
        prop = _bos_property(subject)
        if prop:
            add(
                rule,
                "%s:additionalProperties"
                % _prop_target(normalize_prop_bos(prop), "response", status),
            )
        else:
            add(rule, "response:%s:schema:additionalProperties" % (status or "?"))
    elif rule == "response-header-constraint-loosened":
        header = _bos_header(subject) or ""
        add(rule, "response:%s:header:%s" % (status or "?", header))
    elif rule == "parameter-nullable-changed":
        loc, name = _bos_param(subject)
        add(rule, "param:%s:%s" % (loc, name))
    elif rule in (
        "parameter-property-required-added",
        "parameter-property-removed",
        "parameter-property-type-changed",
        "parameter-property-enum-values-removed",
        "parameter-property-nullable-changed",
    ):
        loc, name = _bos_param(subject)
        prop = normalize_prop_bos(_bos_property(subject) or "")
        add(rule, "param:%s:%s:property:%s" % (loc, name, prop))
    elif rule == "request-body-enum-added":
        prop = _bos_property(subject)
        if prop:
            target = _prop_target(normalize_prop_bos(prop), "request")
            add(rule, target)
            # oasdiff reports array-item or nested schema-root enum additions
            # under its request-property family.
            add("request-property-enum-added", target)
        else:
            add(rule, "request:schema")
    elif rule == "type-list-narrowed":
        loc, name = _bos_param(subject)
        if loc:
            add(rule, "param:%s:%s" % (loc, name))
        else:
            prop = _bos_property(subject)
            if prop:
                add(rule, _prop_target(normalize_prop_bos(prop), "request"))
            else:
                add(rule, "request:schema")
    elif rule == "type-list-widened":
        prop = _bos_property(subject)
        if prop:
            add(rule, _prop_target(normalize_prop_bos(prop), "response", status))
        else:
            add(rule, "response:%s:schema" % (status or "?"))
    elif rule in ("const-changed", "request-const-added"):
        raw_prop = _bos_property(subject)
        side = "response" if status is not None else "request"
        root_base = (
            "response:%s:schema" % (status or "?")
            if side == "response"
            else "request:schema"
        )
        if raw_prop:
            union = re.match(r"(oneOf|anyOf)\[", raw_prop)
            if union:
                add(rule, "%s:%s" % (root_base, union.group(1)))
            else:
                prop = normalize_prop_bos(raw_prop)
                add(rule, _prop_target(prop, side, status))
                if prop.endswith("/items"):
                    # oasdiff omits the property name for array-item const changes.
                    add(rule, root_base + ":items")
        elif "schema items" in subject:
            add(rule, root_base + ":items")
        else:
            add(rule, root_base)
    elif rule == "dependent-required-changed":
        prop = _bos_property(subject)
        if prop:
            add(rule, _prop_target(normalize_prop_bos(prop), direction, status))
        elif status is not None:
            add(rule, "response:%s:schema" % (status or "?"))
        else:
            add(rule, "request:schema")
    elif rule == "webhook-removed":
        name = finding.get("field") or _first(r"webhook '([^']+)'", subject) or ""
        add(rule, "webhook:%s" % name, entry_scope="global")
    elif rule == "webhook-operation-removed":
        name = finding.get("field") or _first(r"webhook '([^']+)'", subject) or ""
        operation = finding.get("method") or _first(
            r"operation\s+([A-Za-z]+)\s+removed", subject
        ) or ""
        add(
            rule,
            "webhook:%s:%s" % (name, str(operation).upper()),
            entry_scope="global",
        )
    elif rule == "callback-removed":
        name = finding.get("field") or _first(r"callback '([^']+)'", subject) or ""
        add(rule, "callback:%s" % name)
    elif rule == "request-body-removed":
        add(rule, "request:body")
    elif rule in ("union-branch-removed", "union-branch-added"):
        keyword = _first(r"\b(oneOf|anyOf)\b", subject) or "oneOf"
        prop_match = re.search(r"property '([^']+)'", subject)
        if prop_match:
            prop = normalize_prop_bos(prop_match.group(1))
            add(rule, "%s:%s" % (_prop_target(prop, direction, status), keyword))
        else:
            add(rule, "%s:schema:%s" % ("request" if direction == "request" else "response:%s" % status, keyword))
    elif rule in ("security-scheme-removed", "security-scheme-type-changed"):
        scheme = _bos_scheme(subject) or ""
        add(rule, "scheme:%s" % scheme)
    elif rule == "security-requirement-removed":
        schemes = subject.split("removed:", 1)[-1].strip() if "removed:" in subject else ""
        for scheme in [part.strip() for part in schemes.split(",") if part.strip()]:
            # oasdiff reports inherited requirement removal per endpoint while
            # BloodOAS reports the global requirement once. Collapse scope for
            # this family so both representations compare equal.
            add(rule, "scheme:%s" % scheme, entry_scope="*")
    elif rule == "security-scheme-credentials-changed":
        scheme = _bos_scheme(subject) or ""
        field = finding.get("field") or _first(r"'([^']+)' changed", subject) or ""
        add(rule, "scheme:%s:field:%s" % (scheme, field))
    elif rule == "security-scheme-flow-removed":
        scheme = _bos_scheme(subject) or ""
        flow = _first(r"flow '([^']+)'", subject) or ""
        add(rule, "scheme:%s:flow:%s" % (scheme, flow))
    elif rule == "security-scheme-scope-removed":
        scheme = _bos_scheme(subject) or ""
        flow = _first(r"flow '([^']+)'", subject) or ""
        scope_name = _first(r"scope '([^']+)'", subject) or ""
        add(rule, "scheme:%s:flow:%s:scope:%s" % (scheme, flow, scope_name))
    elif rule == "security-scheme-endpoint-changed":
        scheme = _bos_scheme(subject) or ""
        flow = _first(r"flow '([^']+)'", subject)
        field = finding.get("field") or ""
        if flow:
            add(rule, "scheme:%s:flow:%s:field:%s" % (scheme, flow, field))
        else:
            add(rule, "scheme:%s:field:%s" % (scheme, field))
    elif rule in (
        "response-header-type-changed",
        "response-header-format-changed",
        "response-header-required-removed",
        "response-header-enum-values-removed",
        "response-header-enum-widened",
    ):
        header = _bos_header(subject) or ""
        add(rule, "response:%s:header:%s" % (status or "?", header))
    elif rule == "discriminator-mapping-changed":
        mapping = _first(r"discriminator mapping '([^']+)'", subject) or finding.get("field") or ""
        add(rule, "response:%s:schema:discriminator:%s" % (status or "?", mapping))
    elif rule == "operation-id-changed":
        add(rule, "operationId")
    elif rule == "schema-type-changed":
        side = "response" if status is not None else "request"
        base = "%s:schema" % side if side == "request" else "response:%s:schema" % status
        if "schema items" in subject:
            add(rule, base + ":items")
            if side == "response":
                # oasdiff reports a root array item type change as a response
                # property named "items" rather than a root schema change.
                alias_family = (
                    "property-format-changed"
                    if rule == "property-format-changed"
                    else "property-type-changed"
                )
                add(alias_family, _prop_target("items", "response", status))
        else:
            add(rule, base)
    elif rule == "schema-enum-values-removed":
        side = "response" if status is not None else "request"
        base = "%s:schema" % side if side == "request" else "response:%s:schema" % status
        add(rule, base)
    elif rule == "response-property-enum-widened":
        prop = normalize_prop_bos(_bos_property(subject) or "")
        add(rule, _prop_target(prop, "response", status))
    elif rule == "request-property-read-only-added":
        prop = normalize_prop_bos(_bos_property(subject) or "")
        add(rule, _prop_target(prop, "request"))
    elif rule == "response-property-write-only-added":
        prop = normalize_prop_bos(_bos_property(subject) or "")
        add(rule, _prop_target(prop, "response", status))
    elif rule == "response-property-constraint-loosened":
        prop = normalize_prop_bos(_bos_property(subject) or "")
        add(rule, _prop_target(prop, "response", status))
    elif rule == "media-type-schema-removed":
        media = _bos_media(subject) or ""
        add(rule, _media_target(media, direction, status))
    elif rule == "request-property-enum-added":
        prop = normalize_prop_bos(_bos_property(subject) or "")
        add(rule, _prop_target(prop, "request"))
    elif rule == "additional-properties-tightened":
        if "request body schema" in subject:
            add(rule, "request:schema:additionalProperties")
        else:
            prop = normalize_prop_bos(_bos_property(subject) or "")
            add(rule, "request:property:%s:additionalProperties" % prop)
    else:
        field = finding.get("field") or subject
        add(rule, "raw:%s" % field)

    return entries


# --------------------------- oasdiff normalization ---------------------------

_OAS_STATUS_PATTERNS = (
    r"for status\s+`(\d+)`",
    r"for the response status\s+`(\d+)`",
    r"for the status\s+`(\d+)`",
    r"with the status\s+`(\d+)`",
    r"with the\s+`(\d+)`\s+status",
    r"`(\d+)`\s+status",
)


def _oas_status(text):
    for pattern in _OAS_STATUS_PATTERNS:
        value = _first(pattern, text)
        if value:
            return value
    return None


def _oas_param(text):
    match = re.search(
        r"(?:the\s+)?(?:new required\s+)?`(query|header|cookie|path)`\s+request parameter\s+`([^`]+)`",
        text,
    )
    if match:
        return match.group(1), match.group(2)
    match = re.search(r"request parameter\s+`([^`]+)`\s+`(query|header|cookie|path)`", text)
    if match:
        return match.group(2), match.group(1)
    return None, None


def _oas_param_property(text):
    """Parse oasdiff text for an object-valued parameter property update."""
    loc, name = _oas_param(text)
    prop = None
    if not loc:
        # oasdiff uses separate IDs and "request header's property" wording
        # for a few header parameter property checks.
        header = re.search(
            r"`([^`]+)`\s+request header's property\s+`([^`]+)`",
            text,
        )
        if header:
            loc = "header"
            name = header.group(1)
            prop = normalize_prop_oas(header.group(2))
    if not loc:
        return None, None, None
    if prop is not None:
        return loc, name, prop
    patterns = (
        r"the\s+`([^`]+)`\s+property\s+of\s+the\s+`(?:query|header|cookie|path)`",
        r"the\s+property\s+`([^`]+)`\s+of\s+the\s+`(?:query|header|cookie|path)`",
        r"removed\s+the\s+(?:required\s+)?property\s+`([^`]+)`\s+from\s+the",
        r"new\s+required\s+property\s+`([^`]+)`\s+to\s+the",
        r"`type`\s+of\s+property\s+`([^`]+)`",
        r"property\s+`([^`]+)`\s+of\s+the",
    )
    for pattern in patterns:
        value = _first(pattern, text)
        if value:
            prop = normalize_prop_oas(value)
            break
    return loc, name, prop


def _oas_is_type_list_change(text):
    """Detect oasdiff scalar-ID type changes whose text carries a type list."""
    match = re.search(r"from\s+`([^`]+)`\s+to\s+`([^`]+)`", text)
    if not match:
        return False
    return "," in match.group(1) or "," in match.group(2)


def _oas_request_prop(text):
    patterns = (
        r"`([^`]+)`\s+request (?:optional |required )?property",
        r"request (?:optional |required )?property\s+`([^`]+)`",
        r"of the request property\s+`([^`]+)`",
        r"to the request property\s+`([^`]+)`",
    )
    for pattern in patterns:
        value = _first(pattern, text)
        if value:
            return normalize_prop_oas(value)
    return None


def _oas_response_prop(text):
    patterns = (
        r"`([^`]+)`\s+response(?:'s)? property",
        r"`([^`]+)`\s+response(?:'s)?\s+property",
        r"`([^`]+)`\s+response (?:optional |required )?property",
        r"the response (?:optional |required )?property\s+`([^`]+)`",
        r"the required property\s+`([^`]+)`",
        r"to the\s+`([^`]+)`\s+response property",
    )
    for pattern in patterns:
        value = _first(pattern, text)
        if value:
            return normalize_prop_oas(value)
    return None


def _oas_header(text):
    patterns = (
        r"the\s+`([^`]+)`\s+response header",
        r"the response header\s+`([^`]+)`",
        r"(?:optional|required) response header\s+`([^`]+)`",
    )
    for pattern in patterns:
        value = _first(pattern, text)
        if value:
            return value
    return None


def _oas_media(text):
    return _first(r"media type\s+`([^`]+)`", text)


def _oas_scheme(text):
    patterns = (
        r"component security scheme\s+`([^`]+)`",
        r"scheme security\s+`([^`]+)`",
        r"security scheme\s+`([^`]+)`",
    )
    for pattern in patterns:
        value = _first(pattern, text)
        if value:
            return value
    return None


def _response_prop_entries(scope, family, prop, status, rule_id):
    """Primary response-property key plus parity aliases for root arrays."""
    entries = []

    def add(fam, target):
        entries.append(
            {
                "key": (scope, fam, target),
                "scope": scope,
                "family": fam,
                "target": target,
                "rule": fam,
                "oasdiff_id": rule_id,
            }
        )

    add(family, _prop_target(prop, "response", status))
    if prop and prop.startswith("items/"):
        # oasdiff inserts a root-array "items/" prefix; BloodOAS omits it.
        add(family, _prop_target(prop[len("items/"):], "response", status))
    return entries


def oasdiff_entries(finding):
    """Map one oasdiff JSON breaking finding onto comparable change entries."""
    oid = finding.get("id", "")
    text = finding.get("text", "") or ""
    operation = finding.get("operation")
    path = finding.get("path")
    scope = _scope(operation, path)
    entries = []

    def add(family, target, entry_scope=None, family_for_key=None):
        entries.append(
            {
                "key": (
                    entry_scope if entry_scope is not None else scope,
                    family_for_key or family,
                    target,
                ),
                "scope": entry_scope if entry_scope is not None else scope,
                "family": family_for_key or family,
                "target": target,
                "rule": family,
                "oasdiff_id": oid,
            }
        )

    def add_prop(family, prop, direction, status):
        if direction == "response":
            entries.extend(_response_prop_entries(scope, family, prop or "", status, oid))
        else:
            add(family, _prop_target(prop or "", "request"))

    if oid in ("api-removed-without-deprecation", "api-removed-with-deprecation"):
        if isinstance(path, str) and path.startswith("webhook:"):
            name = path.split(":", 1)[1]
            target = "webhook:%s" % name
            if operation:
                target = "%s:%s" % (target, str(operation).upper())
            add("webhook-operation-removed", target, entry_scope="global")
            return entries
        add("operation-removed", "operation")
        return entries
    if oid in (
        "webhook-removed",
        "webhook-removed-before-sunset",
        "webhook-removed-with-deprecation",
    ):
        name = _first(r"webhook\s+`([^`]+)`", text) or ""
        if not name and isinstance(path, str) and path.startswith("webhook:"):
            name = path.split(":", 1)[1]
        add("webhook-removed", "webhook:%s" % name, entry_scope="global")
        return entries
    if oid in ("response-removed", "response-success-status-removed", "response-non-success-status-removed"):
        status = _oas_status(text) or _first(r"`(\d+)`", text) or "?"
        add("response-removed", "status:%s" % status)
        return entries
    if oid in ("new-required-request-property", "request-property-became-required"):
        add_prop("required-request-field-added", _oas_request_prop(text), "request", None)
        return entries
    if oid in ("request-property-removed",):
        add_prop("request-property-removed", _oas_request_prop(text), "request", None)
        return entries
    if oid in ("response-required-property-removed", "response-property-removed"):
        add_prop("response-property-removed", _oas_response_prop(text), "response", _oas_status(text))
        return entries
    if oid == "response-property-became-optional":
        add_prop("response-property-required-removed", _oas_response_prop(text), "response", _oas_status(text))
        return entries
    if oid == "response-property-became-nullable":
        add_prop("response-property-became-nullable", _oas_response_prop(text), "response", _oas_status(text))
        return entries
    if oid == "response-body-became-nullable":
        add(
            "response-body-became-nullable",
            "response:%s:schema" % (_oas_status(text) or "?"),
        )
        return entries
    if oid == "request-body-became-not-nullable":
        add("request-body-nullable-changed", "request:schema")
        return entries
    if oid == "request-parameter-became-not-nullable":
        loc, name = _oas_param(text)
        add("parameter-nullable-changed", "param:%s:%s" % (loc, name))
        return entries
    if oid == "request-property-became-not-nullable":
        add_prop("nullable-changed", _oas_request_prop(text), "request", None)
        return entries
    if oid == "response-property-became-not-nullable":
        add_prop(
            "nullable-changed",
            _oas_response_prop(text),
            "response",
            _oas_status(text),
        )
        return entries
    if oid == "request-property-list-of-types-narrowed":
        add_prop("type-list-narrowed", _oas_request_prop(text), "request", None)
        return entries
    if oid == "response-property-list-of-types-widened":
        add_prop("type-list-widened", _oas_response_prop(text), "response", _oas_status(text))
        return entries
    if oid in ("request-property-type-changed", "request-property-format-changed"):
        is_format = oid == "request-property-format-changed" or bool(
            re.search(r"`format`\s+(?:was\s+)?changed", text)
        )
        if not is_format and _oas_is_type_list_change(text):
            add_prop("type-list-narrowed", _oas_request_prop(text), "request", None)
            return entries
        family = "property-format-changed" if is_format else "property-type-changed"
        add_prop(family, _oas_request_prop(text), "request", None)
        return entries
    if oid == "request-property-type-specialized":
        add_prop("property-type-changed", _oas_request_prop(text), "request", None)
        return entries
    if oid == "response-property-type-generalized":
        family = "type-list-widened" if _oas_is_type_list_change(text) else "property-type-changed"
        add_prop(family, _oas_response_prop(text), "response", _oas_status(text))
        return entries
    if oid in ("response-property-type-changed", "response-property-format-changed"):
        is_format = oid == "response-property-format-changed" or bool(
            re.search(r"`format`\s+(?:was\s+)?changed", text)
        )
        if not is_format and _oas_is_type_list_change(text):
            add_prop("type-list-widened", _oas_response_prop(text), "response", _oas_status(text))
            return entries
        family = "property-format-changed" if is_format else "property-type-changed"
        add_prop(family, _oas_response_prop(text), "response", _oas_status(text))
        return entries
    if oid == "request-property-enum-value-removed":
        add_prop("enum-values-removed", _oas_request_prop(text), "request", None)
        return entries
    if oid == "response-property-enum-value-removed":
        add_prop("enum-values-removed", _oas_response_prop(text), "response", _oas_status(text))
        return entries
    if oid == "response-property-enum-value-added":
        add_prop("response-property-enum-widened", _oas_response_prop(text), "response", _oas_status(text))
        return entries
    if oid == "request-body-enum-value-removed":
        add("schema-enum-values-removed", "request:schema")
        return entries
    if oid == "request-body-became-enum":
        add("request-body-enum-added", "request:schema")
        return entries
    if oid in (
        "request-property-const-added",
        "request-property-const-changed",
        "request-property-const-removed",
    ):
        family = (
            "request-const-added"
            if oid == "request-property-const-added"
            else "const-changed"
        )
        prop = _oas_request_prop(text)
        if prop:
            add_prop(family, prop, "request", None)
        else:
            # oasdiff prints an empty property name for array-item and union
            # branch root const changes; expose each nested-root alias.
            for suffix in ("items", "oneOf", "anyOf"):
                add(family, "request:schema:%s" % suffix)
        return entries
    if oid in (
        "request-body-const-added",
        "request-body-const-changed",
        "request-body-const-removed",
    ):
        family = (
            "request-const-added"
            if oid == "request-body-const-added"
            else "const-changed"
        )
        add(family, "request:schema")
        return entries
    if oid in (
        "response-property-const-added",
        "response-property-const-changed",
        "response-property-const-removed",
    ):
        status = _oas_status(text)
        prop = _oas_response_prop(text)
        if prop:
            add_prop("const-changed", prop, "response", status)
        else:
            for suffix in ("items", "oneOf", "anyOf"):
                add(
                    "const-changed",
                    "response:%s:schema:%s" % (status or "?", suffix),
                )
        return entries
    if oid in (
        "response-body-const-added",
        "response-body-const-changed",
        "response-body-const-removed",
    ):
        add(
            "const-changed",
            "response:%s:schema" % (_oas_status(text) or "?"),
        )
        return entries
    if oid in (
        "request-property-dependent-required-added",
        "request-property-dependent-required-changed",
        "request-property-dependent-required-removed",
    ):
        add_prop("dependent-required-changed", _oas_request_prop(text), "request", None)
        return entries
    if oid in (
        "request-body-dependent-required-added",
        "request-body-dependent-required-changed",
        "request-body-dependent-required-removed",
    ):
        add("dependent-required-changed", "request:schema")
        return entries
    if oid in (
        "response-property-dependent-required-added",
        "response-property-dependent-required-changed",
        "response-property-dependent-required-removed",
    ):
        add_prop(
            "dependent-required-changed",
            _oas_response_prop(text),
            "response",
            _oas_status(text),
        )
        return entries
    if oid in (
        "response-body-dependent-required-added",
        "response-body-dependent-required-changed",
        "response-body-dependent-required-removed",
    ):
        add(
            "dependent-required-changed",
            "response:%s:schema" % (_oas_status(text) or "?"),
        )
        return entries
    if oid == "request-property-became-enum":
        add_prop("request-property-enum-added", _oas_request_prop(text), "request", None)
        return entries
    if oid == "request-parameter-became-enum":
        loc, name = _oas_param(text)
        add("parameter-enum-added", "param:%s:%s" % (loc, name))
        return entries
    if oid == "request-parameter-enum-value-removed":
        loc, name = _oas_param(text)
        add("parameter-enum-values-removed", "param:%s:%s" % (loc, name))
        return entries
    if oid in ("request-parameter-became-required", "new-required-request-parameter"):
        loc, name = _oas_param(text)
        add("parameter-required-added", "param:%s:%s" % (loc, name))
        return entries
    if oid in (
        "request-parameter-property-became-required",
        "new-required-request-parameter-property",
        "new-required-request-header-property",
        "request-header-property-became-required",
    ):
        loc, name, prop = _oas_param_property(text)
        add(
            "parameter-property-required-added",
            "param:%s:%s:property:%s" % (loc, name, prop),
        )
        return entries
    if oid == "request-parameter-property-removed":
        loc, name, prop = _oas_param_property(text)
        add(
            "parameter-property-removed",
            "param:%s:%s:property:%s" % (loc, name, prop),
        )
        return entries
    if oid in (
        "request-parameter-property-type-changed",
        "request-parameter-property-type-specialized",
        "request-parameter-property-type-generalized",
    ):
        loc, name, prop = _oas_param_property(text)
        add(
            "parameter-property-type-changed",
            "param:%s:%s:property:%s" % (loc, name, prop),
        )
        return entries
    if oid == "request-parameter-property-enum-value-removed":
        loc, name, prop = _oas_param_property(text)
        add(
            "parameter-property-enum-values-removed",
            "param:%s:%s:property:%s" % (loc, name, prop),
        )
        return entries
    if oid == "request-parameter-property-became-not-nullable":
        loc, name, prop = _oas_param_property(text)
        add(
            "parameter-property-nullable-changed",
            "param:%s:%s:property:%s" % (loc, name, prop),
        )
        return entries
    if oid == "request-parameter-property-list-of-types-narrowed":
        loc, name, prop = _oas_param_property(text)
        add(
            "type-list-narrowed",
            "param:%s:%s:property:%s" % (loc, name, prop),
        )
        return entries
    if oid == "request-parameter-list-of-types-narrowed":
        loc, name = _oas_param(text)
        add("type-list-narrowed", "param:%s:%s" % (loc, name))
        return entries
    if oid == "request-parameter-removed":
        loc, name = _oas_param(text)
        add("parameter-removed", "param:%s:%s" % (loc, name))
        return entries
    if oid in ("request-parameter-type-changed", "request-parameter-format-changed"):
        is_format = oid == "request-parameter-format-changed" or bool(
            re.search(r"`format`\s+(?:was\s+)?changed", text)
        )
        family = "parameter-format-changed" if is_format else "parameter-type-changed"
        loc, name = _oas_param(text)
        add(family, "param:%s:%s" % (loc, name))
        return entries
    if oid == "request-body-additional-properties-narrowed":
        add("additional-properties-tightened", "request:schema:additionalProperties")
        return entries
    if oid == "request-property-additional-properties-narrowed":
        prop = _oas_request_prop(text)
        add("additional-properties-tightened", "request:property:%s:additionalProperties" % prop)
        return entries
    if oid.startswith("request-parameter-") and any(
        token in oid
        for token in ("min-", "max-", "pattern-", "multiple-of", "exclusive-")
    ):
        loc, name = _oas_param(text)
        add("parameter-constraint-tightened", "param:%s:%s" % (loc, name))
        return entries
    if oid.startswith("request-property-") and any(
        token in oid
        for token in ("min-", "max-", "pattern-", "multiple-of", "exclusive-")
    ):
        add_prop("request-property-constraint-tightened", _oas_request_prop(text), "request", None)
        return entries
    if oid.startswith("response-property-") and any(
        token in oid
        for token in (
            "min-",
            "max-",
            "pattern-",
            "multiple-of",
            "exclusive-",
            "unique-items",
        )
    ):
        add_prop("response-property-constraint-loosened", _oas_response_prop(text), "response", _oas_status(text))
        return entries
    if oid.startswith("request-body-") and any(
        token in oid
        for token in (
            "min-",
            "max-",
            "pattern-",
            "multiple-of",
            "exclusive-",
            "unique-items",
        )
    ):
        add("request-body-constraint-tightened", "request:schema")
        return entries
    if oid.startswith("response-body-") and any(
        token in oid
        for token in (
            "min-",
            "max-",
            "pattern-",
            "multiple-of",
            "exclusive-",
            "unique-items",
        )
    ):
        add(
            "response-body-constraint-loosened",
            "response:%s:schema" % (_oas_status(text) or "?"),
        )
        return entries
    if oid.startswith("response-header-") and any(
        token in oid
        for token in (
            "min-",
            "max-",
            "pattern-",
            "multiple-of",
            "exclusive-",
            "unique-items",
        )
    ):
        add(
            "response-header-constraint-loosened",
            "response:%s:header:%s"
            % (_oas_status(text) or "?", _oas_header(text) or ""),
        )
        return entries
    if oid == "response-body-additional-properties-widened":
        add(
            "response-additional-properties-widened",
            "response:%s:schema:additionalProperties" % (_oas_status(text) or "?"),
        )
        return entries
    if oid == "response-property-additional-properties-widened":
        prop = _oas_response_prop(text) or ""
        add(
            "response-additional-properties-widened",
            "%s:additionalProperties"
            % _prop_target(prop, "response", _oas_status(text)),
        )
        return entries
    if oid in ("request-body-media-type-removed", "request-body-media-type-added"):
        add("media-type-removed", _media_target(_oas_media(text) or "", "request"))
        return entries
    if oid == "request-body-media-type-schema-removed":
        add("media-type-schema-removed", _media_target(_oas_media(text) or "", "request"))
        return entries
    if oid == "response-body-media-type-schema-removed":
        add(
            "media-type-schema-removed",
            _media_target(_oas_media(text) or "", "response", _oas_status(text)),
        )
        return entries
    if oid == "response-media-type-removed":
        add(
            "media-type-removed",
            _media_target(_oas_media(text) or "", "response", _oas_status(text)),
        )
        return entries
    if oid == "response-header-type-changed":
        is_format = bool(re.search(r"`format`\s+(?:was\s+)?changed", text))
        family = "response-header-format-changed" if is_format else "response-header-type-changed"
        add(family, "response:%s:header:%s" % (_oas_status(text) or "?", _oas_header(text) or ""))
        return entries
    if oid == "response-header-became-optional":
        add(
            "response-header-required-removed",
            "response:%s:header:%s" % (_oas_status(text) or "?", _oas_header(text) or ""),
        )
        return entries
    if oid in ("optional-response-header-removed", "required-response-header-removed"):
        add(
            "response-header-removed",
            "response:%s:header:%s" % (_oas_status(text) or "?", _oas_header(text) or ""),
        )
        return entries
    if oid in ("request-body-one-of-removed", "request-body-any-of-removed"):
        keyword = "oneOf" if "one-of" in oid else "anyOf"
        add("union-branch-removed", "request:schema:%s" % keyword)
        return entries
    if oid in ("response-body-one-of-removed", "response-body-any-of-removed"):
        keyword = "oneOf" if "one-of" in oid else "anyOf"
        add(
            "union-branch-removed",
            "response:%s:schema:%s" % (_oas_status(text) or "?", keyword),
        )
        return entries
    if oid in ("response-body-one-of-added", "response-body-any-of-added"):
        keyword = "oneOf" if "one-of" in oid else "anyOf"
        add(
            "union-branch-added",
            "response:%s:schema:%s" % (_oas_status(text) or "?", keyword),
        )
        return entries
    if oid in ("response-property-one-of-added", "response-property-any-of-added"):
        keyword = "oneOf" if "one-of" in oid else "anyOf"
        prop = _oas_response_prop(text) or ""
        add(
            "union-branch-added",
            "%s:%s"
            % (_prop_target(prop, "response", _oas_status(text)), keyword),
        )
        return entries
    if oid in (
        "request-property-one-of-removed",
        "request-property-any-of-removed",
    ):
        keyword = "oneOf" if "one-of" in oid else "anyOf"
        prop = _oas_request_prop(text) or ""
        add(
            "union-branch-removed",
            "%s:%s" % (_prop_target(prop, "request"), keyword),
        )
        return entries
    if oid == "request-body-removed":
        add("request-body-removed", "request:body")
        return entries
    if oid == "request-body-became-required":
        add("request-body-required-added", "request:body")
        return entries
    if oid == "request-body-list-of-types-narrowed":
        add("type-list-narrowed", "request:schema")
        return entries
    if oid == "response-body-list-of-types-widened":
        add(
            "type-list-widened",
            "response:%s:schema" % (_oas_status(text) or "?"),
        )
        return entries
    if oid == "request-body-type-changed":
        if _oas_is_type_list_change(text):
            add("type-list-narrowed", "request:schema")
        else:
            add("schema-type-changed", "request:schema")
        return entries
    if oid in ("response-body-type-changed", "response-body-type-generalized"):
        status = _oas_status(text) or "?"
        if _oas_is_type_list_change(text):
            add("type-list-widened", "response:%s:schema" % status)
        else:
            add("schema-type-changed", "response:%s:schema" % status)
        return entries
    if oid in ("request-optional-property-became-read-only", "request-required-property-became-read-only"):
        add_prop("request-property-read-only-added", _oas_request_prop(text), "request", None)
        return entries
    if oid in (
        "response-optional-property-became-write-only",
        "response-required-property-became-write-only",
        "response-property-became-write-only",
    ):
        add_prop(
            "response-property-write-only-added",
            _oas_response_prop(text),
            "response",
            _oas_status(text),
        )
        return entries
    if oid == "api-security-component-type-changed":
        add("security-scheme-type-changed", "scheme:%s" % (_oas_scheme(text) or ""))
        return entries
    if oid == "api-security-component-removed":
        add("security-scheme-removed", "scheme:%s" % (_oas_scheme(text) or ""))
        return entries
    if oid == "api-security-component-api-key-in-changed":
        add(
            "security-scheme-credentials-changed",
            "scheme:%s:field:in" % (_oas_scheme(text) or ""),
        )
        return entries
    if oid == "api-security-component-api-key-name-changed":
        add(
            "security-scheme-credentials-changed",
            "scheme:%s:field:name" % (_oas_scheme(text) or ""),
        )
        return entries
    if oid == "api-security-component-http-scheme-changed":
        add(
            "security-scheme-credentials-changed",
            "scheme:%s:field:scheme" % (_oas_scheme(text) or ""),
        )
        return entries
    if oid in (
        "api-security-component-oauth-refresh-url-changed",
        "api-security-component-oauth-token-url-changed",
        "api-security-component-oauth-url-changed",
    ):
        scheme = _oas_scheme(text) or ""
        flow = _first(r"oauth\s+`([^`]+)`\s+flow", text) or ""
        if "refresh-url" in oid:
            field = "refreshUrl"
        elif "token-url" in oid:
            field = "tokenUrl"
        else:
            field = "authorizationUrl"
        add(
            "security-scheme-endpoint-changed",
            "scheme:%s:flow:%s:field:%s" % (scheme, flow, field),
        )
        return entries
    if oid == "api-security-component-openid-connect-url-changed":
        add(
            "security-scheme-endpoint-changed",
            "scheme:%s:field:openIdConnectUrl" % (_oas_scheme(text) or ""),
        )
        return entries
    if oid in ("api-security-removed", "api-global-security-removed"):
        scheme = _oas_scheme(text) or _first(r"security\s+`([^`]+)`", text) or ""
        add("security-requirement-removed", "scheme:%s" % scheme, entry_scope="*")
        return entries
    if oid == "api-security-component-oauth-scope-removed":
        scheme = _oas_scheme(text) or ""
        flow = _first(r"oauth\s+`([^`]+)`\s+flow", text) or ""
        scope_name = _first(r"scope\s+`([^`]+)`", text) or ""
        add(
            "security-scheme-scope-removed",
            "scheme:%s:flow:%s:scope:%s" % (scheme, flow, scope_name),
        )
        return entries
    if oid in ("api-security-component-oauth-flow-removed",):
        scheme = _oas_scheme(text) or ""
        flow = _first(r"flow\s+`([^`]+)`", text) or ""
        add("security-scheme-flow-removed", "scheme:%s:flow:%s" % (scheme, flow))
        return entries
    if oid in ("api-operation-id-added", "api-operation-id-removed", "api-operation-id-changed"):
        add("operation-id-changed", "operationId")
        return entries

    # Unknown oasdiff rule: keep it visible as an oasdiff-only gap.
    target = re.sub(r"\s+", " ", text).strip() or oid
    add("oasdiff-only:%s" % oid, "raw:%s" % target, family_for_key=oid)
    return entries


# ------------------------------- classification ------------------------------

# Default classification for BloodOAS findings that have no matching oasdiff key.
# Categories:
#   oasdiff-non-breaking: oasdiff has an equivalent check at info/compatible level,
#     or only flags a narrower subset of cases as breaking.
#   bloodoas-extra-rule: BloodOAS checks a category oasdiff has no breaking check for.
#   needs-review: expected to match oasdiff; an unexplained gap worth investigating.
_BLOOD_ONLY_DEFAULTS = {
    "operation-removed": (
        "oasdiff-non-breaking",
        "oasdiff suppresses removal of an operation already marked deprecated",
    ),
    "response-removed": (
        "oasdiff-non-breaking",
        "oasdiff classifies non-success response removal as info (response-non-success-status-removed)",
    ),
    "response-property-removed": (
        "oasdiff-non-breaking",
        "oasdiff only errors on required response property removal; optional removal is info",
    ),
    "enum-values-removed": (
        "oasdiff-non-breaking",
        "oasdiff classifies response enum narrowing as info (response-property-enum-value-removed)",
    ),
    "nullable-changed": (
        "oasdiff-non-breaking",
        "oasdiff classifies response nullability removal as info (response-property-became-not-nullable)",
    ),
    "response-header-removed": (
        "oasdiff-non-breaking",
        "oasdiff only breaks on required response header removal; optional removal is info",
    ),
    "property-format-changed": (
        "oasdiff-non-breaking",
        "oasdiff classifies added/narrowed format as info (type-specialized)",
    ),
    "parameter-type-changed": (
        "oasdiff-non-breaking",
        "oasdiff classifies widening type changes such as integer->string as info (type-generalized)",
    ),
    "union-branch-removed": (
        "oasdiff-non-breaking",
        "oasdiff only breaks on request body oneOf removal; response branches are info or unmatched",
    ),
    "security-scheme-removed": (
        "oasdiff-non-breaking",
        "oasdiff classifies unreferenced component scheme removal as info",
    ),
    "discriminator-mapping-changed": (
        "oasdiff-non-breaking",
        "oasdiff classifies discriminator mapping deletion as info",
    ),
    "security-scheme-flow-removed": (
        "bloodoas-extra-rule",
        "oasdiff has no breaking check for removed OAuth2 flows",
    ),
    "security-scheme-scope-removed": (
        "oasdiff-non-breaking",
        "oasdiff classifies OAuth2 scope removal as info",
    ),
    "response-header-enum-values-removed": (
        "bloodoas-extra-rule",
        "oasdiff has no response header enum check",
    ),
    "response-header-enum-widened": (
        "bloodoas-extra-rule",
        "oasdiff has no response header enum check",
    ),
    "operation-id-changed": (
        "oasdiff-non-breaking",
        "oasdiff classifies operation id changes as info",
    ),
    "parameter-serialization-changed": (
        "bloodoas-extra-rule",
        "oasdiff has no style/explode serialization breaking check",
    ),
    "schema-enum-values-removed": (
        "oasdiff-non-breaking",
        "oasdiff classifies response enum narrowing as info",
    ),
    "response-property-write-only-added": (
        "oasdiff-non-breaking",
        "oasdiff classifies response property becoming write-only as info",
    ),
    "parameter-content-type-changed": (
        "bloodoas-extra-rule",
        "oasdiff has no parameter content media-type breaking check",
    ),
    "media-type-schema-removed": (
        "oasdiff-non-breaking",
        "oasdiff classifies request body media-type schema removal as info; the response variant is breaking and matches",
    ),
    "parameter-location-changed": (
        "needs-review",
        "location changes are expected to match a parameter removal plus required addition",
    ),
    "callback-removed": (
        "bloodoas-extra-rule",
        "oasdiff 1.46.0 has no active callback checks (documented limitation)",
    ),
}

_EXPECTED_MATCH = {
    "required-request-field-added",
    "property-type-changed",
    "parameter-required-added",
    "request-property-removed",
    "parameter-removed",
    "request-body-required-added",
    "media-type-removed",
    "response-property-required-removed",
    "parameter-enum-values-removed",
    "request-property-constraint-tightened",
    "parameter-format-changed",
    "parameter-constraint-tightened",
    "response-property-became-nullable",
    "request-body-removed",
    "security-scheme-type-changed",
    "security-requirement-removed",
    "request-property-enum-added",
    "parameter-enum-added",
    "additional-properties-tightened",
    "response-header-type-changed",
    "response-header-format-changed",
    "response-header-required-removed",
    "security-scheme-credentials-changed",
    "security-scheme-endpoint-changed",
    "schema-type-changed",
    "response-property-enum-widened",
    "request-property-read-only-added",
    "response-property-constraint-loosened",
    "request-body-constraint-tightened",
    "response-body-constraint-loosened",
    "response-additional-properties-widened",
    "response-header-constraint-loosened",
    "union-branch-added",
    "response-body-became-nullable",
    "request-body-nullable-changed",
    "parameter-nullable-changed",
    "parameter-property-required-added",
    "parameter-property-removed",
    "parameter-property-type-changed",
    "parameter-property-enum-values-removed",
    "parameter-property-nullable-changed",
    "request-body-enum-added",
    "type-list-narrowed",
    "type-list-widened",
    "const-changed",
    "request-const-added",
    "dependent-required-changed",
    "webhook-removed",
    "webhook-operation-removed",
}


def classify_blood_only(rule, entry, finding):
    """Return (category, rationale) for a BloodOAS finding with no oasdiff match."""
    subject = (finding or {}).get("subject", "") or ""
    target = entry.get("target", "")
    if rule == "enum-values-removed" and not target.startswith("response:"):
        return ("needs-review", "request enum removal is expected to match oasdiff")
    if rule == "property-format-changed" and target.startswith("response:"):
        if "(none ->" in subject:
            return (
                "oasdiff-non-breaking",
                "oasdiff classifies format narrowing from none as info (type-specialized)",
            )
        return ("needs-review", "response format change is expected to match oasdiff")
    if rule == "media-type-schema-removed" and target.startswith("response:"):
        return ("needs-review", "response media-type schema removal is expected to match oasdiff")
    if rule == "nullable-changed" and target.startswith("request:"):
        return ("needs-review", "request nullability removal is expected to match oasdiff")
    if rule == "parameter-type-changed" and "integer -> string" not in subject:
        return ("needs-review", "parameter type change is expected to match oasdiff unless type-generalized")
    if rule == "type-list-narrowed" and target.startswith("param:"):
        return (
            "bloodoas-extra-rule",
            "oasdiff breaking output has no finding for parameter type-list narrowing "
            "(its changelog reports request-parameter-type-generalized at info level)",
        )
    if rule in _EXPECTED_MATCH:
        return ("needs-review", "expected an equivalent oasdiff breaking finding")
    if rule in _BLOOD_ONLY_DEFAULTS:
        return _BLOOD_ONLY_DEFAULTS[rule]
    return ("needs-review", "no classification rule")


def summarize_finding_bos(finding):
    return {
        "rule": finding.get("rule"),
        "severity": finding.get("severity"),
        "subject": finding.get("subject"),
        "method": finding.get("method"),
        "path": finding.get("path"),
        "response": finding.get("response"),
        "field": finding.get("field"),
        "pointer": finding.get("pointer"),
    }


def summarize_finding_oas(finding):
    return {
        "id": finding.get("id"),
        "level": finding.get("level"),
        "operation": finding.get("operation"),
        "path": finding.get("path"),
        "text": finding.get("text"),
        "fingerprint": finding.get("fingerprint"),
    }
