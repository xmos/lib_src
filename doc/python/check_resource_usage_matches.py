# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.

"""Compare regenerated resource usage documentation with the commit."""

import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DOCUMENTS = (
    "doc/rst/resource_usage_mips_asrc.rst",
    "doc/rst/resource_usage_mips_ssrc.rst",
    "doc/rst/multi_rate_hifi_src.rst",
    "doc/rst/fixed_ratio_src.rst",
    "doc/rst/asynchronous_fifo/asynchronous_fifo.rst",
    "doc/rst/asrc_task/asrc_task.rst",
)


if __name__ == "__main__":
    result = subprocess.run(
        ["git", "--no-pager", "diff", "--exit-code", "HEAD", "--", *DOCUMENTS],
        cwd=ROOT,
        check=False,
        stdout=subprocess.PIPE,
        text=True,
    )
    if result.returncode == 1:
        lines = result.stdout.splitlines()
        print("\n".join(lines[:20]), flush=True)
        if len(lines) > 20:
            print(
                "Diff truncated; run 'git diff HEAD -- doc/rst' "
                "for the full diff.",
                flush=True,
            )
        print(
            "Committed resource usage documentation does not match the "
            "generated measurements. MIPS CSV reports can be downloaded from "
            "the matching Jenkins run. If expected, regenerate and commit the "
            "updated documentation as described in doc/python/README.txt.",
            file=sys.stderr,
        )
    sys.exit(result.returncode)
