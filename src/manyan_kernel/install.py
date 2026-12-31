"""Install the kernelspec."""

import json
import sys
import tempfile
from pathlib import Path

from jupyter_client.kernelspec import KernelSpecManager

NAME = "manyan"


def install(user: bool = True, prefix: str | None = None) -> str:
    """Install the kernelspec; the path of the directory."""
    spec = {
        "argv": [sys.executable, "-m", "manyan_kernel", "-f", "{connection_file}"],
        "display_name": "TLA+ (Manyan)",
        "language": "tla",
        "interrupt_mode": "signal",
    }
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "kernel.json").write_text(json.dumps(spec, indent=1))
        return KernelSpecManager().install_kernel_spec(
            tmp, NAME, user=user and prefix is None, prefix=prefix
        )
