"""Start the installed manyan kernel, define a spec and check it.

The release job runs this against the wheel it built, outside the repo's venv.
"""

import sys

from jupyter_client.manager import KernelManager

CELLS = [
    "VARIABLE x\nInit == x = 0\nNext == x < 2 /\\ x' = x + 1\nInv == x <= 2",
    "%check\nINIT Init\nNEXT Next\nINVARIANT Inv\nCHECK_DEADLOCK FALSE",
]


def run(client, code):
    msg_id = client.execute(code)
    out = []
    while True:
        msg = client.get_iopub_msg(timeout=120)
        if msg["parent_header"].get("msg_id") != msg_id:
            continue
        if msg["msg_type"] == "stream":
            out.append(msg["content"]["text"])
        if msg["msg_type"] == "status" and msg["content"]["execution_state"] == "idle":
            break
    reply = client.get_shell_msg(timeout=120)
    return reply["content"]["status"], "".join(out)


def main():
    manager = KernelManager(kernel_name="manyan")
    manager.start_kernel()
    client = manager.client()
    client.start_channels()
    try:
        client.wait_for_ready(timeout=120)
        outputs = [run(client, code) for code in CELLS]
    finally:
        client.stop_channels()
        manager.shutdown_kernel(now=True)
    for status, text in outputs:
        print(text, end="")
        if status != "ok":
            sys.exit(f"cell failed: {status}")
    if "3 distinct states found" not in outputs[-1][1]:
        sys.exit("the check did not find the 3 states of x = 0, 1, 2")


main()
