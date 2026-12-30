"""Restrict already authorized output. Fields are existing response keys only."""
FIELDS = {}


def register(layer, keys):
    FIELDS[layer] = frozenset(keys.split())


register("detail", "tracking_id summary tree timeline")
register("summary", "tracking_id customer origin item quantity pricing delivery supply transportation "
                    "documents branches remaining_at_origin statuses is_partial")
common = "id type source_id children quantity item status delivery"
documents = common + " customer created_at pricing"
register("request", documents)
register("quotation", documents + " document events")
register("invoice", documents + " document events")
register("order", common + " number supply_type legacy_supply_link status_breakdown created_at "
                  "transportation prepayment gios packings events")
register("warehouse", common + " warehouse_code")
register("branch", "factor row_id quantity status factor_status statuses supply_statuses supply")
register("direct_order", "id number quantity supply_type")
register("supply", "types reconciliation availability")
register("reconciliation", "allocated unallocated ready received unknown discrepancy")
register("availability", "portions dated_events unknown_portions summary")
register("availability.summary", "required ready forecasted unknown_timing first_date next_date "
                                 "next_quantity complete_date status discrepancy pending_refresh provisional")
register("availability.portion", "id quantity source order_id packing_id order_bazar_id warehouse_code "
                                 "received receipt_date ready readiness_evidence declared_date estimated_date "
                                 "arrival_date effective_date forecast_status date_source scope pending_refresh qualifications")
register("availability.event", "date quantity cumulative_quantity portion_ids forecast_statuses qualifications")
register("timeline", "type title at node_id raw")
register("gio", "id quantity date")
register("packing", "id number quantity shipment_type status raw_state departure_date arrival_date delivery")

NODE_LAYERS = {"REQUEST": "request", "QUOTATION": "quotation", "FACTOR": "invoice",
               "ORDER": "order", "WAREHOUSE": "warehouse"}


def wants(fields, layer, name):
    return layer not in fields or name in fields[layer]


def needs_availability(fields, *, detail=False):
    if detail and not wants(fields, "detail", "summary"):
        return False
    return (wants(fields, "supply", "availability") and (
        wants(fields, "summary", "supply") or
        (not detail and wants(fields, "summary", "branches") and wants(fields, "branch", "supply"))))


class Projection:
    def __init__(self, fields):
        self.fields = fields

    def select(self, layer, row, *required):
        keys = self.fields.get(layer, FIELDS[layer]) | set(required)
        return {k: v for k, v in row.items() if k in keys}

    def supply(self, row):
        if "supply" not in row:
            return
        supply = row["supply"] = self.select("supply", row["supply"])
        if "reconciliation" in supply:
            supply["reconciliation"] = self.select("reconciliation", supply["reconciliation"])
        if "availability" not in supply:
            return
        source = supply["availability"]
        data = supply["availability"] = self.select("availability", source)
        if "summary" in data:
            data["summary"] = self.select("availability.summary", data["summary"])
        if "portions" in data:
            data["portions"] = [self.select("availability.portion", r, "id") for r in data["portions"]]
        elif "dated_events" in data or "unknown_portions" in data:
            data["portions"] = [{"id": r["id"]} for r in source["portions"]]
        if "dated_events" in data:
            data["dated_events"] = [self.select("availability.event", r, "date", "portion_ids")
                                    for r in data["dated_events"]]

    def summary(self, source):
        row = self.select("summary", source, "tracking_id")
        self.supply(row)
        if "branches" in row:
            branches = row["branches"]
            factors = [self.select("branch", b, "factor", "row_id") for b in branches["factors"]]
            for branch in factors:
                self.supply(branch)
            row["branches"] = {
                "factors": factors,
                "direct_orders": [self.select("direct_order", o, "id") for o in branches["direct_orders"]],
            }
        return row

    def timeline(self, rows):
        return [self.select("timeline", r, "node_id", "type", "at") for r in rows]

    def tree(self, source):
        node = self.select(NODE_LAYERS[source["type"]], source, "id", "type", "source_id", "children")
        node["children"] = [self.tree(c) for c in node["children"]]
        if "events" in node:
            node["events"] = self.timeline(node["events"])
        if "gios" in node:
            node["gios"] = [self.select("gio", g, "id") for g in node["gios"]]
        if "packings" in node:
            node["packings"] = [self.select("packing", p, "id") for p in node["packings"]]
        return node

    def detail(self, source):
        data = self.select("detail", source, "tracking_id")
        if "summary" in data:
            data["summary"] = self.summary(data["summary"])
        if "tree" in data:
            data["tree"] = self.tree(data["tree"])
        if "timeline" in data:
            data["timeline"] = self.timeline(data["timeline"])
        return data
