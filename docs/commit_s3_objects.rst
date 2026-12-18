.. sphinx_argparse_cli::
   :prog: commit_s3_objects
   :title: commit_s3_objects
   :module: tools.commit_s3_objects
   :func: build_argument_parser

Commitment receipts
-------------------

The command prints a JSON array after ``Commitment receipts:``. Binary transaction
hashes are printed as hexadecimal strings starting with ``0x``. Python callers
receive the original SDK receipts, including any additional metadata.

S3 read failures, empty single objects and failed writes stop the command.
A failed batch does not roll back earlier writes. Check the dataset before
retrying a partially completed run.
