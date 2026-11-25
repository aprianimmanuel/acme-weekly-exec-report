.PHONY: setup kpi-layer dry-run lint pytest qa scan clean help

UV ?= uv
KPI_LAYER ?= ../acme-kpi-layer
DATA_REPO ?= ../acme-rewards-data
DENYLIST ?= $(HOME)/Documents/Project/side-hustle/.denylist-private.txt

help:
	@echo "make setup      uv sync"
	@echo "make kpi-layer  build the KPI layer DuckDB (input, read-only here): make gen in $(DATA_REPO), make build in $(KPI_LAYER)"
	@echo "make dry-run    build xlsx, PNG charts, Plotly HTML and the email; write out/week-*/weekly-report.eml; sends nothing"
	@echo "make lint       ruff check + format check"
	@echo "make pytest     pytest (integration tests skip when the KPI layer DuckDB is absent)"
	@echo "make qa         lint + pytest + dry-run"
	@echo "make scan       grep repo for denylisted words (denylist lives outside the repo)"
	@echo "make clean      remove out/"

setup:
	$(UV) sync

# Same route as acme-kpi-layer's CI: generate the synthetic parquet, then dbt build.
kpi-layer:
	$(MAKE) -C $(DATA_REPO) gen
	$(MAKE) -C $(KPI_LAYER) build

# Dry-run is the default. A real send needs `--send` AND ACME_REPORT_SEND=1 (see README); it is
# never part of any make target.
dry-run:
	$(UV) run python -m acme_exec_report

lint:
	$(UV) run ruff check .
	$(UV) run ruff format --check .

pytest:
	$(UV) run pytest -q

qa: lint pytest dry-run

# First pass of the NDA check. The denylist lives outside the repo.
# out/ is generated output and is skipped; .venv and caches are not source.
scan:
	@test -f "$(DENYLIST)" || { echo "Denylist not found: $(DENYLIST)"; exit 2; }
	@tmp=$$(mktemp); trap 'rm -f "$$tmp"' EXIT; \
	sed -e 's/\r$$//' -e 's/[[:space:]]*$$//' "$(DENYLIST)" | grep -vE '^(#|$$)' > "$$tmp"; \
	n=$$(wc -l < "$$tmp"); \
	[ "$$n" -gt 0 ] || { echo "Denylist has no usable terms"; exit 2; }; \
	echo "scanning with $$n terms (blank lines and # comments ignored)"; \
	if grep -rilIF -f "$$tmp" --exclude-dir=out --exclude-dir=.venv --exclude-dir=.git \
	  --exclude-dir=.pytest_cache --exclude-dir=.ruff_cache . ; then \
	  echo "SCAN FAILED: denylisted term found in the files listed above"; exit 1; \
	else echo "scan clean"; fi

clean:
	rm -rf out
