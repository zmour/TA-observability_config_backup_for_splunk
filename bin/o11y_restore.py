"""Restores one object of Splunk Observability Cloud from a saved copy. Dry run unless mode=apply."""
import json

import ta_core

PATHS = {"detector": "detector", "dashboard": "dashboard", "dashboard_group": "dashboardgroup", "chart": "chart"}
READ_ONLY = ("id", "created", "creator", "lastUpdated", "lastUpdatedBy", "overMTSLimit", "status", "labelResolutions", "sf_metricsInObjectProgramText", "discoveryOptions")


def payload(config):
    return {k: v for k, v in config.items() if k not in READ_ONLY and v is not None}


def restore(record, account, http, apply):
    """Returns (result, detail, id). Updates the object if it exists, creates it again if it was deleted."""
    kind, config = record.get("kind"), record.get("config")
    if kind not in PATHS or not isinstance(config, dict) or not config:
        return "Not restored", "This copy holds no configuration", ""
    base = "%s/v2/%s" % (account["url"].rstrip("/"), PATHS[kind])
    headers = {"X-SF-TOKEN": account["api_token"], "Accept": "application/json"}
    oid = str(record["id"])
    if not oid.replace("-", "").replace("_", "").isalnum():
        return "Not restored", "Unexpected identifier", ""
    current = None
    try:
        current = http.json("GET", base + "/" + oid, headers=headers)
    except ta_core.ApiError as exc:
        if exc.status != 404:
            raise
    want = payload(config)
    if current is not None:
        now = payload(current)
        diff = sorted(k for k in set(want) | set(now) if want.get(k) != now.get(k))
        if not diff:
            return "Nothing to do", "The object is already like this copy", oid
        if not apply:
            return "Dry run", "Would update: " + ", ".join(diff), oid
        http.json("PUT", base + "/" + oid, headers=headers, json=dict(now, **want))
        return "Restored", "Updated: " + ", ".join(diff), oid
    if not apply:
        return "Dry run", "The object no longer exists: it would be created again, with a new identifier", oid
    made = http.json("POST", base, headers=headers, json=want) or {}
    return "Restored", "Created again", str(made.get("id") or "")


def read(raw):
    try:
        rec = json.loads(raw or "")
    except ValueError:
        return {}
    return rec if isinstance(rec, dict) else {}
