# GitHub Actions

## Policy
- Third-party actions are pinned by full commit SHA for reproducibility.
- Shared vBase-owned actions and reusable workflows use `validityBase/vbase-github-actions` with reviewed release tags such as `@v1`.
- Workflow permissions are declared explicitly and kept minimal.
- Secrets must come from GitHub Secrets or deployment configuration, never from committed files or logs.

## Workflows

### `.github/workflows/update-main-docs.yml`
- Runs on pushes to `main` and manual dispatch.
- Delegates to `validityBase/vbase-github-actions/.github/workflows/publish-docs.yml@v1`.
- Installs `requirements/docs.txt` with Python 3.11.
- Builds Sphinx Markdown docs into `docs/_build/markdown`.
- Publishes `docs/_build/markdown` to the `main` branch of the central docs repository.
- Uses `DOCS_REPO_ACCESS_TOKEN` for the central docs repository.

### `.github/workflows/python-dependency-locks.yml`
- Runs on pull requests that modify Python dependency inputs or generated locks.
- Uses `validityBase/vbase-github-actions/.github/actions/setup-python-deps@v1`.
- Regenerates development, docs, and lock-tooling requirement locks with hashes.
- Installs generated locks with `require-hashes: "true"` and checks package metadata with `pip check`.

### `.github/workflows/python-tests.yml`
- Runs on pull requests, pushes to `main` and manual dispatch with Python 3.11.
- Reuses `python-lint.yml@v1` and `setup-python-deps@v1` from
  `validityBase/vbase-github-actions` with the hash-locked development environment.
- Runs the offline receipt tests independently of service availability.
- The integration job is local to this repository because it needs both an S3
  fixture and the SDK test contract. Only this job has `packages: read`.
  The repository needs read access to the GHCR package
  `validitybase/commitment-service-localhost`.
- LocalStack and Hardhat run in ephemeral containers. The health check waits for
  the deployed test contract. The runner seeds three objects per prefix, funds
  a temporary account on chain 31337 and runs the full suite in a temporary
  working directory. No cloud credentials or developer `.env` file are needed.
- To reproduce locally with disposable containers from the workflow, run
  `S3_PORT=4566 CHAIN_PORT=8545 python tests/run_local.py` using their mapped
  localhost ports. This creates a test bucket and writes to the local chain.
