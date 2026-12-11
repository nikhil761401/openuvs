# Security Policy

OpenUVS is a local, offline evaluation CLI and library: it reads HDF5
reference files and prediction files you supply, and does not make
network calls, execute remote code, or handle credentials or user
accounts. Its practical attack surface is limited to file-parsing (HDF5,
`.npz`/`.npy`, CSV, JSON) of inputs you choose to pass it.

## Reporting a vulnerability

If you believe you've found a security issue (for example, a crafted
input file that causes unsafe behavior beyond a clean error), please open
a GitHub issue, or, if you'd prefer not to disclose details publicly
first, contact the repository owner directly via their GitHub profile
(`nikhil761401`) before filing a public issue.

Please include:
- A description of the issue and its potential impact.
- Steps to reproduce, including a minimal example input file if possible.
- The `openuvs` version (`openuvs --version` / `python3 -c "import openuvs; print(openuvs.__version__)"`) and Python version you tested with.

## Supported versions

As a pre-1.0 project, only the latest released version is supported with
fixes. There is no separate long-term-support branch at this time.
