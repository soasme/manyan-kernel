import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from harness import Notebook, check_protocol, install_spec  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def kernelspec(tmp_path_factory):
    install_spec(tmp_path_factory.mktemp("jupyter"))


@pytest.fixture
def nb(kernelspec):
    notebook = Notebook()
    yield notebook
    notebook.close()
    check_protocol(notebook.cells)
