import json
from unittest import TestCase
import httpx
from harness.adapter import select_evidence


class ModelBoundaryTest(TestCase):
    def test_selector_can_only_return_authorized_complete_bundles(self):
        packet = {
            "items": [
                {"id": "a", "kind": "instruction", "governed_by": "b"},
                {"id": "b", "kind": "condition"},
            ]
        }

        def reply(ids):
            def handler(request):
                return httpx.Response(
                    200,
                    json={"message": {"content": json.dumps({"evidence_ids": ids})}},
                )

            with httpx.Client(transport=httpx.MockTransport(handler)) as client:
                return select_evidence(packet, "appointment", "fixture", client=client)

        self.assertEqual(reply(["a"]), packet["items"])
        self.assertEqual(reply(["other-patient"]), [])
        self.assertEqual(reply(["b"]), [])
        with self.assertRaises(ValueError):
            select_evidence(packet, "appointment", "fixture", "https://outside.invalid")
