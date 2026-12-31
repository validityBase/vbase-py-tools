"""Offline regression tests for the CLI contract with the vBase SDK."""

from contextlib import redirect_stdout
import io
import json
import unittest
from unittest.mock import Mock, patch

from botocore.exceptions import FlexibleChecksumError
from botocore.httpchecksum import Sha256Checksum, StreamingChecksumBody
from hexbytes import HexBytes
from vbase import (
    ForwarderCommitmentServiceTest,
    VBaseDataset,
    Web3HTTPCommitmentServiceTest,
)

from tools import utils
from tools.commit_s3_objects import build_argument_parser, commit_s3_objects


class TestReceipts(unittest.TestCase):
    """Exercise the CLI without contacting AWS or a blockchain."""

    def setUp(self):
        self.client = self.enterContext(
            patch("tools.commit_s3_objects.VBaseClient.create_instance_from_env")
        ).return_value
        self.s3 = self.enterContext(
            patch("tools.commit_s3_objects.get_s3_handle")
        ).return_value
        self.s3.get_object.side_effect = lambda **_: {"Body": io.BytesIO(b"data")}
        self.list_objects = self.enterContext(
            patch(
                "tools.commit_s3_objects.get_all_matching_objects",
                return_value=[{"Key": "a"}],
            )
        )
        self.client.get_default_user.return_value = "0xab"
        self.client.user_set_exists.return_value = False
        self.client.add_set.return_value = {
            "user": "0xAB",
            "setCid": VBaseDataset.get_set_cid_for_dataset("demo"),
            "chainId": 31337,
            "transactionHash": HexBytes("0x01"),
        }
        self.receipt = {"user": "0xab", "transactionHash": HexBytes("0x000abc")}
        self.client.add_set_object.return_value = self.receipt
        self.client.add_set_objects_batch.return_value = [self.receipt]
        self.output = self.enterContext(redirect_stdout(io.StringIO()))

    def commit(self, selector="--key=a", options=()):
        """Run the public command with parsed arguments."""
        args = build_argument_parser().parse_args(
            ["--dataset_name=demo", "--bucket=fixture", selector, *options]
        )
        return commit_s3_objects(
            args, {"AWS_ACCESS_KEY_ID": "test", "AWS_SECRET_ACCESS_KEY": "test"}
        )

    @staticmethod
    def local_service():
        """Model the provider and bound contract used by the SDK."""
        service = Mock(spec=Web3HTTPCommitmentServiceTest, w3=Mock(), csc=Mock())
        service.w3.provider.endpoint_uri = "http://127.0.0.1:8545"
        service.w3.eth.chain_id = 31337
        service.csc.address = "0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512"
        return service

    def test_reject_live_service_in_test_mode(self):
        """Block unknown deployments before dataset creation with either AWS mode."""
        forwarder = Mock(spec=ForwarderCommitmentServiceTest)
        forwarder.forwarder_url = "https://api.vbase.com/forwarder/"
        remote = self.local_service()
        remote.w3.provider.endpoint_uri = "http://127.0.0.1.example.com:8545"
        other_chain = self.local_service()
        other_chain.w3.eth.chain_id = 1
        other_contract = self.local_service()
        other_contract.csc.address = "0x" + "0" * 40
        for service in (Mock(), forwarder, remote, other_chain, other_contract):
            self.client.commitment_service = service
            for options in ((), ("--use_aws_access_key",)):
                with self.subTest(
                    service=service, options=options
                ), self.assertRaisesRegex(RuntimeError, "--test"):
                    self.commit(options=("--test", *options))
        self.client.get_default_user.assert_not_called()
        self.client.add_set.assert_not_called()
        self.client.add_set_object.assert_not_called()
        self.client.add_set_objects_batch.assert_not_called()
        self.assertNotIn("Successfully posted", self.output.getvalue())

    def test_configured_test_service(self):
        """Allow the local Hardhat deployment with either AWS credential source."""
        self.client.commitment_service = self.local_service()
        self.client.user_set_exists.return_value = True
        for options in ((), ("--use_aws_access_key",)):
            with self.subTest(options=options):
                self.assertEqual(
                    self.commit(options=("--test", *options)), [self.receipt]
                )

    def test_incomplete_batch(self):
        """Stop at the first mismatch even after a successful full batch."""
        self.list_objects.return_value = [{"Key": str(i)} for i in range(21)]
        for sizes in ([19], [20, 0], [20, 2]):
            batch = self.client.add_set_objects_batch
            batch.reset_mock()
            batch.side_effect = [[self.receipt] * size for size in sizes]
            with self.subTest(sizes=sizes), self.assertRaisesRegex(
                RuntimeError, "receipts"
            ):
                self.commit("--key_prefix=a")
            self.assertEqual(batch.call_count, len(sizes))
            self.assertNotIn("Successfully posted", self.output.getvalue())

    def test_extended_receipt(self):
        """Accept SDK metadata and preserve binary hashes for Python callers."""
        receipts = self.commit()
        self.assertEqual(receipts[0]["transactionHash"], HexBytes("0x000abc"))
        self.assertIsInstance(receipts[0]["transactionHash"], HexBytes)
        self.assertIn('"transactionHash": "0x000abc"', self.output.getvalue())

    def test_batch_output(self):
        """Print valid JSON for a batch on an existing set."""
        self.client.user_set_exists.return_value = True
        self.commit("--key_prefix=a")
        self.client.add_set.assert_not_called()
        output = self.output.getvalue().split("Commitment receipts: ")[1]
        self.assertEqual(
            json.loads(output), [{"user": "0xab", "transactionHash": "0x000abc"}]
        )

    def test_wrong_set(self):
        """Never commit objects against a mismatched or malformed receipt."""
        for receipt in (
            {"user": "0xab"},
            {"setCid": "bad", "user": "0xab"},
            {**self.client.add_set.return_value, "user": "0xcd"},
            None,
        ):
            with self.subTest(receipt=receipt), self.assertRaises(RuntimeError):
                self.client.add_set.return_value = receipt
                self.commit()
        self.s3.get_object.assert_not_called()

    def test_concurrent_creation(self):
        """An empty receipt is valid only if the set now exists."""
        self.client.add_set.return_value = {}
        self.client.user_set_exists.side_effect = [False, False, False, True]
        with self.assertRaises(RuntimeError):
            self.commit()
        self.client.add_set_object.assert_not_called()
        self.commit()
        self.client.add_set_object.assert_called_once()

    def test_failed_commit(self):
        """A failed write must not produce an empty success receipt."""
        self.client.user_set_exists.return_value = True
        self.client.add_set_object.side_effect = RuntimeError("write failed")
        with self.assertRaisesRegex(RuntimeError, "write failed"):
            self.commit()
        self.assertNotIn("Successfully posted", self.output.getvalue())

    def test_failed_batch(self):
        """Surface a batch failure before reporting success."""
        self.client.add_set_objects_batch.side_effect = RuntimeError("batch failed")
        with self.assertRaisesRegex(RuntimeError, "batch failed"):
            self.commit("--key_pattern=*")
        self.assertNotIn("Successfully posted", self.output.getvalue())

    def _s3_stream(self, payload):
        checksum = Sha256Checksum()
        checksum.update(b"verified data")
        raw = io.BytesIO(payload)
        body = StreamingChecksumBody(
            raw, len(payload), Sha256Checksum(), checksum.b64digest()
        )
        self.s3.get_object.side_effect = None
        self.s3.get_object.return_value = {"Body": body}
        return raw

    def test_checksum_mismatch(self):
        """Reject valid UTF-8 with the wrong digest before posting an object."""
        raw = self._s3_stream(b"tampered data")
        with self.assertRaises(FlexibleChecksumError):
            self.commit()
        self.client.add_set_object.assert_not_called()
        self.assertTrue(raw.closed)

    def test_checksum_matches(self):
        """A validated object is committed once and the stream is closed."""
        raw = self._s3_stream(b"verified data")
        self.commit()
        self.client.add_set_object.assert_called_once()
        self.assertTrue(raw.closed)

    def test_failed_read(self):
        """Never commit a placeholder when reading an S3 key fails."""
        self.s3.get_object.side_effect = OSError("read failed")
        with self.assertRaisesRegex(OSError, "read failed"):
            self.commit()
        self.client.add_set_object.assert_not_called()

    def test_empty_object(self):
        """Empty inputs must not create an object commitment."""
        self.s3.get_object.side_effect = lambda **_: {"Body": io.BytesIO()}
        with self.assertRaisesRegex(ValueError, "Empty S3 object"):
            self.commit()
        self.client.add_set_object.assert_not_called()

    def test_default_aws_credentials(self):
        """An available dotenv mapping does not opt in to explicit AWS keys."""
        with patch.object(utils.boto3, "client") as client:
            utils.get_s3_handle(False, {"AWS_ACCESS_KEY_ID": "ignored"})
        client.assert_called_once_with("s3")
