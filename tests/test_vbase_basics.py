"""
Tests basic validityBase (vBase) connectivity.
"""

import unittest

from vbase import (
    VBaseClient,
    Web3HTTPCommitmentService,
    Web3HTTPCommitmentServiceTest,
    ForwarderCommitmentService,
    ForwarderCommitmentServiceTest,
)


class TestVBaseBasics(unittest.TestCase):
    """Smoke tests for the installed SDK and configured service."""

    def test_package_installed(self):
        """The public SDK exposes the client factory."""
        self.assertTrue(callable(VBaseClient.create_instance_from_env))

    def test_commitment_service_connection(self):
        """Read service data through the public SDK."""
        vbc = VBaseClient.create_instance_from_env(".env")
        service = vbc.commitment_service
        if isinstance(
            service, (Web3HTTPCommitmentService, Web3HTTPCommitmentServiceTest)
        ):
            self.assertTrue(service.w3.is_connected())
        else:
            self.assertIsInstance(
                service, (ForwarderCommitmentService, ForwarderCommitmentServiceTest)
            )
            self.assertTrue(service.get_commitment_service_data())


if __name__ == "__main__":
    unittest.main()
