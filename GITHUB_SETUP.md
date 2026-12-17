# AgentTest — GitHub Repository Setup

This repo is `github.com/MilanSharma/agenttest`. Local copy: `agenttest-working/` on Desktop.

## Push to GitHub

The local repo is already initialized with commits on `main`.

```bash
cd C:\Users\welcome\Desktop\agenttest-working

# After creating the repo on github.com/MilanSharma/agenttest (public, no README/gitignore/license):
git remote add origin https://github.com/MilanSharma/agenttest.git
git push -u origin main
```

## After pushing — add topics

`ai`, `agents`, `testing`, `framework`, `python`, `machine-learning`, `llm`, `open-source`, `pytest`

## Publish to PyPI (for `pip install agenttest-framework`)

```bash
pip install build twine
python -m build            # creates dist/*.whl + *.tar.gz
# Test upload first:
twine upload --repository testpypi dist/*
# Real upload (needs PyPI account + API token):
twine upload dist/*
```

Package name on PyPI: `agenttest-framework` (`agenttest` is taken by another project).
Import name stays `import agenttest`.

## Release

```bash
git tag v1.0.0
git push origin v1.0.0
```
