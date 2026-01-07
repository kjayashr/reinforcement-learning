# Contributing

Thanks for helping improve the persuasion principle extraction pipeline. This guide keeps contributions small, safe, and easy to review.

## Quick setup

```bash
pip install -e .[dev]
cp .env.example .env
# Add your API keys to .env
```

## Local workflow

```bash
make setup
make lint
make test
make build
```

Notes:
- `make lint` runs a syntax check via `compileall`.
- `make format` is currently a no-op until a formatter is chosen.

## Project layout

- `src/` core library
- `scripts/` pipeline entrypoints
- `prompts/` LLM prompts
- `data/` local input/output (gitignored)

## Pull request checklist

- Keep changes small and focused.
- Update or add docs for any change in behavior or usage.
- Add tests when fixing bugs or adding features.
- Run `make lint` and `make test` before opening a PR.
- Update `CHANGELOG.md` for user-facing changes.
- Ensure all CI checks pass (GitHub Actions will run automatically).

## Code style

- Follow PEP 8 for Python code.
- Use type hints where appropriate (see existing code for examples).
- Keep functions focused and well-documented with docstrings.
- Use meaningful variable and function names.

## Reporting issues

Please include:
- OS and Python version
- Steps to reproduce
- Relevant logs or stack traces

## Release notes

We use `CHANGELOG.md` in Keep a Changelog format. If your change is user-facing, add an entry under `Unreleased`.
