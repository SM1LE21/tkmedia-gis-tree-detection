# AGENTS.md

Instructions for AI agents working in this repository.

## What this is

A single-file CLI that detects tree crowns on a georeferenced aerial GeoTIFF
with a pretrained DeepForest model and exports GIS-ready outputs (GeoJSON,
GeoPackage, annotated preview, summary).

## How to run it

```
./run.sh
```

or manually:

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python detect_trees.py
```

Outputs land in `results/`. See `--help` on `detect_trees.py` for options
(`--input`, `--outdir`, `--score-threshold`, `--patch-size`, `--patch-overlap`).

## Code conventions

- Single-file CLI (`detect_trees.py`). Keep it that way unless there is a
  concrete reason to split it.
- Type hints on function signatures.
- No narrating comments (no `# now we loop over boxes`). Comments explain
  *why*, not *what*; the coordinate-method docstring at the top of the file
  is the model for how much explanation is warranted.
- Keep the CPU-only, single-tile assumptions explicit rather than hidden.

## Commit convention

Micro-commits: one logical change per commit.

Format: `<type>(<scope>): <summary>`

| Type | When to use |
|---|---|
| `feat` | New file or new capability |
| `docs` | Documentation update |
| `fix` | Correcting incorrect behavior or claims |
| `chore` | Structural changes (rename, move, delete, config) |
| `refactor` | Reorganizing code without changing behavior |

## Honesty rule

Every number that appears in the README (tree count, zone counts, timing,
coordinates) must come from an actual run of `detect_trees.py`. Never
hand-write or estimate a number for documentation purposes.

`results/summary.json` is the source of truth for detection counts and
run parameters. `results/VERIFICATION.md` is the source of truth for the
hand-checked coordinate math. If either file changes, update the README to
match before committing.
