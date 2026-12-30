"""Exact selection on authorized candidates, summary evidence and descendant paths."""
from collections import defaultdict

from .projection import NODE_LAYERS
from .query import BATCH_SIZE, EVENT, MAX_SCAN, PORTION, invalid, normalized


KINDS = {"cri": "REQUEST", "qi": "QUOTATION", "fi": "FACTOR", "order": "ORDER"}
PREFIX = {kind: prefix for prefix, kind in KINDS.items()}


def narrow(qs, kind, query):
    """Only push down identities guaranteed to describe this canonical root."""
    for test in query.filters.get("root", ()):
        if test.field.name == "type" and not test.matches(KINDS[kind]):
            return qs.none()
        if test.field.name in ("tracking_id", "row_id", "id"):
            values = test.value if test.operator == "in" else (test.value,)
            if test.field.name == "id":
                lookup = {"cri": "cr_id__in", "qi": "quotation_id__in",
                          "fi": "factor_id__in", "order": "pk__in"}[kind]
                qs = qs.filter(**{lookup: values})
                continue
            if test.field.name == "tracking_id":
                values = [int(v.split(":")[1]) for v in values if v.startswith(kind + ":")]
            qs = qs.filter(pk__in=values)
    return qs


def discovery_values(candidate):
    return dict(tracking_id=candidate.tracking_id, type=KINDS[candidate.source_type],
                row_id=candidate.source_id, created_at=candidate.created_at)


def check_budget(query, count):
    if query and query.scan and count > MAX_SCAN:
        invalid("filter_limit")


def candidate_matches(candidate, query):
    values = discovery_values(candidate)
    return all(c.matches(values[c.field.name]) for c in query.filters.get("root", ())
               if c.field.strategy == "candidate")


def ordered(pairs, descending):
    """Stable sort on top of unique (kind, integer PK) order. Nulls always last."""
    present = [pair for pair in pairs if pair[0] is not None]
    present.sort(key=lambda pair: pair[0], reverse=descending)
    return [row for _, row in present] + [row for key, row in pairs if key is None]


def product(item):
    return dict(product_id=item.get("id"), sku=item.get("sku"), part_number=item.get("part_number"))


def node_values(node, ctx):
    layer = NODE_LAYERS[node["type"]]
    pk = node["source_id"]
    doc = node.get("document", {})
    market = node["id"].startswith("market_order:")
    identity = ctx["cris"][pk].cr_id if layer == "request" else doc.get("id", pk)
    return dict(
        id=identity, row_id=pk, number=doc.get("number", node.get("number", identity)),
        tracking_id=None if market or layer == "warehouse" else f"{PREFIX[node['type']]}:{pk}",
        quantity=node["quantity"], status=node["status"]["code"], created_at=node.get("created_at"),
        commitment_date=node["delivery"]["commitment_date"], **product(node["item"]),
        document_type=doc.get("document_type", {}).get("code"),
        kind="ORDER_BAZAR" if market else "ORDER", supply_type=node.get("supply_type"),
        transportation_method=node.get("transportation", {}).get("method"),
        warehouse_code=node.get("warehouse_code"),
    )


def timeline_matches(query, timeline):
    """An event can witness a portion predicate only through its own IDs."""
    event_ids = None
    if EVENT in query.filters:
        event_ids = {pk for e in timeline["dated_events"] if query.matches(EVENT, e)
                     for pk in e["portion_ids"]}
    unknown = set(timeline["unknown_portions"])
    return {p["id"]: p for p in timeline["portions"]
            if (event_ids is None or p["id"] in event_ids)
            and query.matches(PORTION, dict(p, unknown_timing=p["id"] in unknown))}


def path_matches(query, ctx, summary, tree, eligible):
    """Walk one authorized ancestry at a time. Never join sibling invoices or Orders."""
    layers = query.filters.keys() - {"root", "availability", "reconciliation", PORTION, EVENT}
    # Retain exact allocation lineage even for repeated claims on the same Order.
    by_part = defaultdict(list)
    by_invoice = set()
    if eligible is not None:
        for pk, portion in eligible.items():
            if pk in ctx["part_keys"]:
                by_part[ctx["part_keys"][pk]].append(portion)
        for branch in summary.get("branches", {}).get("factors", []):
            if any(p["id"] in eligible for p in branch["supply"]["availability"]["portions"]):
                by_invoice.add(branch["row_id"])

    def visit(node, needed, part=None):
        layer = NODE_LAYERS[node["type"]]
        values = node_values(node, ctx)
        if not query.matches(layer, values):
            return False
        rest = needed - {layer}
        if layer == "order" and values["kind"] == "ORDER_BAZAR":
            if not query.matches("domestic", values):
                return False
            rest -= {"domestic"}
        if part is not None:
            if not query.matches("allocation", dict(source=part.source, quantity=part.amount,
                                                    ready=part.ready, received=part.received)):
                return False
            rest -= {"allocation"}
        if layer in ("order", "warehouse"):
            if rest - {"gio", "packing"}:
                return False
            portions = None
            if eligible is not None:
                if part is not None:
                    portions = by_part[part.key]
                elif node is tree:
                    portions = eligible.values()
                else:
                    # An associated but unallocated Order cannot witness this demand's timing.
                    return False
                if not portions:
                    return False
            if "gio" in rest and not any(query.matches("gio", g) for g in node.get("gios", [])):
                return False
            if "packing" in rest:
                ids = None if portions is None else {p["packing_id"] for p in portions}
                return any((ids is None or p["id"] in ids) and query.matches(
                    "packing", dict(p, status=(p["status"] or {}).get("code")))
                    for p in node.get("packings", []))
            return True

        if not rest:
            if eligible is None or node is tree:
                return True
            if layer == "invoice":
                return node["source_id"] in by_invoice
            # A quotation must reach the matching invoice, not a sibling's portion.
            rest = {"invoice"}
        if layer == "invoice":
            parts = ctx["portions"][node["source_id"]]
            return any(visit(child, rest, claim) for child, claim in zip(node["children"], parts))
        return any(visit(child, rest) for child in node["children"])

    return visit(tree, layers)


def evaluate(query, candidate, row, service):
    root = dict(discovery_values(candidate), id=row["origin"]["id"], number=row["origin"]["number"],
                quantity=row["quantity"], is_partial=row["is_partial"], **product(row["item"]),
                commitment_date=row["delivery"]["commitment_date"])
    for condition in query.filters.get("root", ()):
        if condition.field.name == "status":
            if not any(condition.matches(s["code"]) for s in row["statuses"]):
                return False, None
        elif not condition.matches(root[condition.field.name]):
            return False, None
    timeline = row["supply"].get("availability")
    values = {"root": root, "reconciliation": row["supply"]["reconciliation"],
              "availability": timeline["summary"] if timeline else {}}
    if not all(query.matches(layer, values[layer]) for layer in ("availability", "reconciliation")):
        return False, None
    eligible = None
    if PORTION in query.filters or EVENT in query.filters:
        eligible = timeline_matches(query, timeline)
        if not eligible:
            return False, None
    if query.graph:
        tree = service._build_candidate(candidate, include_events=False)
        if not path_matches(query, service.ctx, row, tree, eligible):
            return False, None
    field = query.sort_field
    value = values[field.layer][field.name]
    return True, value if field.name == "created_at" else normalized(field, value)


def scan(service, query, candidates, offset, limit, project, with_timing):
    """Evaluate every bounded candidate once, before count, order or slicing."""
    # No timing predicates or sort? Defer the heavier evidence reads to the page.
    hydrate_page = with_timing and not query.timeline
    pairs = []
    for start in range(0, len(candidates), BATCH_SIZE):
        chunk = candidates[start:start + BATCH_SIZE]
        rows = service.batch.build(chunk, retain_context=query.graph, with_timing=query.timeline,
                                   trace=query.graph and (PORTION in query.filters or EVENT in query.filters))
        if query.graph:
            service.ctx = service.batch.context
            service._load_shipments(gios="gio" in query.filters, packings="packing" in query.filters)
        for candidate, row in zip(chunk, rows):
            if row is not None:
                match, key = evaluate(query, candidate, row, service)
                if match:
                    pairs.append((key, candidate if hydrate_page else row))
    rows = ordered(pairs, query.ordering.startswith("-"))
    page = rows[offset:] if limit is None else rows[offset:offset + limit]
    if hydrate_page:
        page = service.batch.build(page)
    return {"count": len(rows), "results": [project(r) for r in page if r is not None]}
