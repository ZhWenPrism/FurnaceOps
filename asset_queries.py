"""Read models for the asset dashboard."""
from __future__ import annotations

from asset_domain import STAGES, asset_payload, finite_observation, quality


class BadRequest(Exception):
    pass


def summary(db, metadata):
    counts = dict.fromkeys(("valid", "stale", "missing", "invalid"), 0)
    for row in db.execute("SELECT value, observed_at FROM assets"):
        counts[quality(row, metadata["snapshot"])] += 1
    return dict(mode="synthetic", source=metadata["source"], snapshot=metadata["snapshot"],
                total=sum(counts.values()), quality_counts=counts,
                records=db.execute("SELECT COUNT(*) FROM records").fetchone()[0])


def inventory(db, metadata, query):
    group = query.get("group", "")
    if group not in ("", "吊盘", "保护棚"):
        raise BadRequest("Unknown group")
    term = query.get("q", "").casefold()
    return [asset_payload(row, metadata["snapshot"]) for row in db.execute("SELECT * FROM assets ORDER BY id")
            if (not group or row["group_name"] == group)
            and (not term or term in (row["id"] + " " + row["name"]).casefold())]


def asset(db, identifier, snapshot):
    row = db.execute("SELECT * FROM assets WHERE id=?", (identifier,)).fetchone()
    return None if row is None else asset_payload(row, snapshot)


def series(db, identifier):
    rows = [dict(row) for row in db.execute(
        "SELECT timestamp,value FROM measurements WHERE asset_id=? ORDER BY iso_utc(timestamp),timestamp",
        (identifier,))]
    for row in rows:
        if not finite_observation(row["value"]):
            row["value"] = None
    return rows


def record_selection(db, query):
    identifier, stage = query.get("asset_id", ""), query.get("stage", "")
    if identifier and db.execute("SELECT 1 FROM assets WHERE id=?", (identifier,)).fetchone() is None:
        raise BadRequest("Unknown asset_id")
    if stage and stage not in STAGES:
        raise BadRequest("Unknown stage")
    conditions, parameters = [], []
    for name, value in (("asset_id", identifier), ("stage", stage)):
        if value:
            conditions.append(name + "=?")
            parameters.append(value)
    where = " WHERE " + " AND ".join(conditions) if conditions else ""
    return where, parameters


def record_sql(where):
    return "SELECT * FROM records" + where + " ORDER BY iso_utc(timestamp) DESC,timestamp DESC,id"


def record_page(db, query, where, parameters):
    limit, offset = int(query.get("limit", 100)), int(query.get("offset", 0))
    if not 1 <= limit <= 200 or not 0 <= offset <= 100000:
        raise BadRequest("Invalid pagination")
    db.execute("SAVEPOINT record_page_snapshot")
    try:
        total = db.execute("SELECT COUNT(*) FROM records" + where, parameters).fetchone()[0]
        rows = [dict(row) for row in db.execute(record_sql(where) + " LIMIT ? OFFSET ?", parameters + [limit, offset])]
        return dict(items=rows, total=total, limit=limit, offset=offset)
    finally:
        db.execute("RELEASE record_page_snapshot")
