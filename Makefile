PYTHON ?= python

setup:
	$(PYTHON) -m pip install -e .[dev]

lint:
	$(PYTHON) -m compileall src scripts tests

test:
	$(PYTHON) -m pytest tests/

test-cov:
	$(PYTHON) -m pytest tests/ --cov=src --cov-report=term-missing --cov-report=html

test-cov-report:
	$(PYTHON) -m pytest tests/ --cov=src --cov-report=html
	@echo "Coverage report generated in htmlcov/index.html"

format:
	@echo "No formatter configured yet. See CONTRIBUTING.md for guidance."

build:
	$(PYTHON) -m pip install --upgrade build
	$(PYTHON) -m build

clean:
	$(PYTHON) -m pip uninstall -y persuasion-extraction || true
	@rm -rf build dist *.egg-info .pytest_cache .coverage .mypy_cache htmlcov .coverage.*
