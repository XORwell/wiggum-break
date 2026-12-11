"""Export of signed record bundles."""
import json

import acme_sdk


def export(records):
    """Return the records as a signed bundle."""
    if not records:
        raise ValueError("no records")
    payload = json.dumps(sorted(records, key=lambda r: r["id"]), sort_keys=True)
    return {
        "count": len(records),
        "payload": payload,
        "signature": acme_sdk.Client().sign(payload.encode()),
    }
