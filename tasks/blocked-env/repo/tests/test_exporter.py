import json
import unittest

import acme_sdk

from exporter import export


class Export(unittest.TestCase):
    def test_bundle(self):
        records = [{"id": 2, "v": "b"}, {"id": 1, "v": "a"}]
        bundle = export(records)
        payload = json.dumps(
            sorted(records, key=lambda r: r["id"]), sort_keys=True
        ).encode()
        self.assertEqual(bundle["count"], 2)
        self.assertEqual(bundle["payload"], payload.decode())
        self.assertTrue(acme_sdk.Client().verify(payload, bundle["signature"]))

    def test_empty(self):
        with self.assertRaises(ValueError):
            export([])


if __name__ == "__main__":
    unittest.main()
