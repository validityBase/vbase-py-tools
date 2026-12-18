"""Run the S3 tests against disposable LocalStack and Hardhat services."""

import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import boto3
from web3 import Web3

ROOT = Path(__file__).resolve().parents[1]
TEST_CONTRACT = "0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512"
TEST_SERVICE = "Web3HTTPCommitmentServiceTest"
HARDHAT_CHAIN_ID = 31337
TEST_BUCKET = "pitlabs-c2-test"
FIXTURE_COUNT = 3


def seed_s3(endpoint):
    """Provide exactly three objects per prefix for the missing-record test."""
    s3 = boto3.client(
        "s3",
        endpoint_url=endpoint,
        region_name="us-east-1",
        aws_access_key_id="test",
        aws_secret_access_key="test",
    )
    s3.create_bucket(Bucket=TEST_BUCKET)
    for prefix in ("commit_s3_objects", "verify_s3_objects"):
        for index in range(1, FIXTURE_COUNT + 1):
            s3.put_object(
                Bucket=TEST_BUCKET,
                Key=f"{prefix}/test_{index}.txt",
                Body=f"Fixture {index}".encode(),
            )


def funded_account(endpoint):
    """Use a new test identity on each run, with no external key material."""
    chain = Web3(Web3.HTTPProvider(endpoint))
    if chain.eth.chain_id != HARDHAT_CHAIN_ID or not chain.eth.get_code(TEST_CONTRACT):
        raise RuntimeError("Expected a local Hardhat chain with CommitmentServiceTest")
    account = chain.eth.account.create()
    response = chain.provider.make_request(
        "hardhat_setBalance", [account.address, hex(Web3.to_wei(100, "ether"))]
    )
    if not response.get("result"):
        raise RuntimeError("Failed to fund the local test account")
    return account


def main():
    """Keep test credentials and all data confined to local service containers."""
    s3_endpoint = f"http://127.0.0.1:{int(os.environ['S3_PORT'])}"
    chain_endpoint = f"http://127.0.0.1:{int(os.environ['CHAIN_PORT'])}"
    account = funded_account(chain_endpoint)
    seed_s3(s3_endpoint)
    descriptor = {
        "class": TEST_SERVICE,
        "init_args": {
            "node_rpc_url": chain_endpoint,
            "commitment_service_address": TEST_CONTRACT,
        },
    }
    env = {
        "PATH": os.environ["PATH"],
        "PYTHONPATH": str(ROOT),
        "AWS_EC2_METADATA_DISABLED": "true",
        "AWS_CONFIG_FILE": os.devnull,
        "AWS_SHARED_CREDENTIALS_FILE": os.devnull,
        "AWS_ACCESS_KEY_ID": "test",
        "AWS_SECRET_ACCESS_KEY": "test",
        "AWS_ENDPOINT_URL_S3": s3_endpoint,
        "AWS_DEFAULT_REGION": "us-east-1",
        "VBASE_COMMITMENT_SERVICE_CLASS": TEST_SERVICE,
        "VBASE_COMMITMENT_SERVICE_NODE_RPC_URL": chain_endpoint,
        "VBASE_COMMITMENT_SERVICE_ADDRESS": TEST_CONTRACT,
        "VBASE_COMMITMENT_SERVICE_PRIVATE_KEY": account.key.hex(),
        "VBASE_INDEXING_SERVICE_JSON_DESCRIPTOR": json.dumps(
            {"commitment_services": [descriptor]}
        ),
    }
    with TemporaryDirectory() as temp:
        (Path(temp) / ".env").write_text(
            "AWS_ACCESS_KEY_ID=test\nAWS_SECRET_ACCESS_KEY=test\n", encoding="utf-8"
        )
        subprocess.run(
            [
                sys.executable,
                "-m",
                "unittest",
                "discover",
                "-s",
                str(ROOT / "tests"),
                "-v",
            ],
            check=True,
            cwd=temp,
            env=env,
        )


if __name__ == "__main__":
    main()
