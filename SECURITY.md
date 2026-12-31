# Security

## Reporting

Report a vulnerability in private, with the "Report a vulnerability" form of this repository's
Security tab, and not in a public issue. Say what you did, what happened, and the versions of
`manyan-kernel` and `manyan` (`%version`).

This is a pre-1.0 project. Only the latest commit on `main` is supported.

## What the kernel trusts

A notebook is code, and a TLA+ notebook is too:

* `%check` options go to Manyan as they are written. With `-allow-io`, a specification
  can run programs and read and write files, as it can on Manyan's command line. Open
  a notebook you did not write with the care you give a Python notebook.
* The kernel starts Manyan only as a child of its own, with the arguments it builds, no shell.
* It writes the notebook's module and config to a temporary directory it makes and removes
  (`MANYAN_KERNEL_DIR`, if set, is kept, as the [guide](docs/guide.md#files-the-kernel-makes) says),
  and finds modules in the directory it was started in.
* Jupyter's own channels (the connection file, its ports and key) are Jupyter's to secure.
