from __future__ import annotations

import unittest
from unittest.mock import MagicMock, patch
from uuid import uuid4


class RegisterFanoutPacketTests(unittest.TestCase):
    def test_skips_non_trade_finance_sector(self) -> None:
        from idp_platform.runtime.segment_fanout import register_fanout_packet

        parent = uuid4()
        children = [
            {"child_run_id": str(uuid4()), "segment_index": 0, "document_type_id": "a", "pages": [1]},
            {"child_run_id": str(uuid4()), "segment_index": 1, "document_type_id": "b", "pages": [2]},
        ]
        self.assertIsNone(
            register_fanout_packet(
                MagicMock(),
                tenant_id="t1",
                sector_id="insurance",
                parent_run_id=parent,
                child_runs=children,
            )
        )

    def test_creates_packet_and_attaches_children(self) -> None:
        from idp_platform.runtime.segment_fanout import register_fanout_packet

        parent = uuid4()
        child_a, child_b = uuid4(), uuid4()
        children = [
            {"child_run_id": str(child_a), "segment_index": 0, "document_type_id": "commercial_invoice", "pages": [1]},
            {"child_run_id": str(child_b), "segment_index": 1, "document_type_id": "packing_list", "pages": [2]},
        ]
        packet_id = uuid4()
        mock_packets = MagicMock()
        mock_packets.submit_packet.return_value = MagicMock(packet_id=packet_id)
        with patch("idp_platform.runtime.segment_fanout.PacketRepository", return_value=mock_packets):
            result = register_fanout_packet(
                MagicMock(),
                tenant_id="t1",
                sector_id="trade_finance",
                parent_run_id=parent,
                child_runs=children,
            )
        self.assertEqual(result, str(packet_id))
        mock_packets.submit_packet.assert_called_once()
        self.assertEqual(mock_packets.attach_document.call_count, 2)
        attach_calls = mock_packets.attach_document.call_args_list
        self.assertEqual(str(attach_calls[0].args[2]), str(child_a))
        self.assertEqual(attach_calls[0].kwargs["provenance"]["origin"], "segment_fanout")


if __name__ == "__main__":
    unittest.main()
