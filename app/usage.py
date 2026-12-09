from app.domain.stacking import key, whole
from app.jsoncodec import text


def counts(db):
    """Cumulative dispatch usage per saddle, independent of any release generation."""
    return {row["saddle"]: row["uses"] for row in db.execute(
        "SELECT saddle,uses FROM usage_ledger ORDER BY saddle")}


def record(db, increments):
    """Apply dispatch usage exactly once per applied business operation.

    The caller runs inside the same write transaction that records the dispatch,
    so a failed or retried publish cannot leave a half-counted ledger.
    """
    if not isinstance(increments, list):
        return []
    applied = []
    for item in increments:
        if not isinstance(item, dict):
            continue
        saddle = key(item.get("saddle"), "托座")
        quantity = whole(item.get("quantity"), "使用件数", 1, 1000)
        db.execute(
            "INSERT INTO usage_ledger(saddle,uses) VALUES (?,?) "
            "ON CONFLICT(saddle) DO UPDATE SET uses=uses+excluded.uses",
            (saddle, quantity),
        )
        applied.append({"saddle": saddle, "quantity": quantity,
                        "dispatch": text(item.get("dispatch"), "交运单", 80)})
    return applied
