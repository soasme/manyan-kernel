# TLC's command, to check the design specs against it too (see specs/kernel/README.md).
TLC ?=

.PHONY: check-specs
check-specs:
	python3 specs/check.py manyan $(if $(TLC),--tlc "$(TLC)")
