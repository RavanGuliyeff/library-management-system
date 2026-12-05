# Runs lint, all tests and the coverage report with one command (Windows PowerShell).
$ErrorActionPreference = "Stop"
ruff check src tests
python -m pytest --cov --cov-report=term --cov-report=html:docs/coverage-html --cov-fail-under=80 @args
