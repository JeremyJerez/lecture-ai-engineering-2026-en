"""Parse every simplechat/terraform/*.tf file with python-hcl2 (syntax check only).

This is NOT terraform validate: it cannot check provider schemas, references or types.
Run with python-hcl2 on the path, for example:
    PYTHONPATH=.cache/rag/hcl2 python simplechat/local/check_hcl.py
"""

import sys
from pathlib import Path

import hcl2

TERRAFORM_DIR = Path(__file__).resolve().parents[1] / "terraform"


def main() -> int:
    """Return 0 if every file parses, 1 otherwise."""
    failures = 0
    for path in sorted(TERRAFORM_DIR.glob("*.tf")):
        try:
            with path.open(encoding="utf-8") as handle:
                parsed = hcl2.load(handle)
            blocks = {key: len(value) for key, value in parsed.items()}
            print(f"OK    {path.name}: {blocks}")
        except Exception as error:  # report every file, then fail
            failures += 1
            print(f"FAIL  {path.name}: {error}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
