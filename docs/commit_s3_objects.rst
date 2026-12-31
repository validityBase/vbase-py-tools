.. sphinx_argparse_cli::
   :prog: commit_s3_objects
   :title: commit_s3_objects
   :module: tools.commit_s3_objects
   :func: build_argument_parser

Test mode
---------

The ``--test`` flag requires the local Hardhat deployment used by
``tests/run_local.py``. Set ``VBASE_COMMITMENT_SERVICE_CLASS`` to
``Web3HTTPCommitmentServiceTest``, ``VBASE_COMMITMENT_SERVICE_NODE_RPC_URL`` to
``http://127.0.0.1:<port>``, and ``VBASE_COMMITMENT_SERVICE_ADDRESS`` to
``0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512``. The command verifies the connected
chain ID (31337) before creating the dataset. It rejects all forwarders,
including test clients configured with a production URL. Test mode writes
to the local test contract.

Commitment receipts
-------------------

The command prints a JSON array after ``Commitment receipts:``. Binary transaction
hashes are printed as hexadecimal strings starting with ``0x``. Python callers
receive the original SDK receipts, including any additional metadata.

S3 read failures, empty single objects and failed writes stop the command.
Each batch must return one receipt per object. A count mismatch stops the run.
A failed batch does not roll back earlier writes. Check the dataset before
retrying a partially completed run.
