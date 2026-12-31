# `make test` runs everything. `make check-specs` runs the design spec alone.
UV = uv run
TLA_URL = https://github.com/tlaplus/tlaplus/releases/download/v1.7.4/tla2tools.jar
TLA_SHA256 = 936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88
TLA_JAR = .tools/tla2tools.jar
# TLC, the oracle: the specs' state counts and the goldens' verdicts must be its.
TLC ?= java -XX:+UseParallelGC -cp $(CURDIR)/$(TLA_JAR) tlc2.TLC

.PHONY: test test-unit test-protocol test-golden check-specs check-specs-tlc bless lint types \
	mutants tla-tools sync clean

test: lint types test-unit test-protocol test-golden check-specs-tlc

sync:
	uv sync

lint: sync
	$(UV) ruff check src tests
	$(UV) ruff format --check src tests

types: sync
	$(UV) ty check src

test-unit: sync
	$(UV) pytest -m "not kernel"

test-protocol: sync
	$(UV) pytest -m kernel tests/test_protocol.py

# The goldens, and the verdict of TLC on each %check.
test-golden: sync tla-tools
	MANYAN_KERNEL_TLC="$(TLC)" $(UV) pytest tests/test_golden.py

# Write the goldens: from Manyan in a kernel, with each %check checked against TLC.
bless: sync tla-tools
	$(UV) python tests/golden.py --bless --tlc "$(TLC)" $(NAME)

check-specs: sync
	$(UV) python specs/check.py $(CURDIR)/.venv/bin/manyan

check-specs-tlc: sync tla-tools
	$(UV) python specs/check.py $(CURDIR)/.venv/bin/manyan --tlc "$(TLC)"

tla-tools: $(TLA_JAR)
$(TLA_JAR):
	@mkdir -p $(dir $@)
	curl -fsSL -o $@.tmp $(TLA_URL)
	echo "$(TLA_SHA256)  $@.tmp" | shasum -a 256 -c -
	mv $@.tmp $@

# Mutation testing of the cell-module logic: the tests must fail on each change to it.
mutants: sync
	$(UV) mutmut run
	$(UV) mutmut results

clean:
	rm -rf .tools mutants .pytest_cache .ruff_cache .venv
