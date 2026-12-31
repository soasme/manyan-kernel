"""`python -m manyan_kernel install [--user|--sys-prefix|--prefix DIR]` installs the kernelspec;
`python -m manyan_kernel -f FILE` is what Jupyter runs."""

import argparse
import sys


def main(argv: list[str]) -> None:
    if argv[:1] != ["install"]:
        from ipykernel.kernelapp import IPKernelApp

        from .kernel import ManyanKernel

        IPKernelApp.launch_instance(kernel_class=ManyanKernel, argv=argv)
        return
    from .install import install

    parser = argparse.ArgumentParser(prog="python -m manyan_kernel install")
    where = parser.add_mutually_exclusive_group()
    where.add_argument("--user", action="store_true", help="for the current user (the default)")
    where.add_argument(
        "--sys-prefix", action="store_true", help="in this Python's prefix, as for a virtualenv"
    )
    where.add_argument("--prefix", help="in this prefix")
    args = parser.parse_args(argv[1:])
    prefix = sys.prefix if args.sys_prefix else args.prefix
    print(f"Installed the manyan kernelspec in {install(prefix=prefix)}")


if __name__ == "__main__":
    main(sys.argv[1:])
