# Examples

## Extract a single chapter (dry run)

```bash
python -m scripts.03_extract_principles --book cialdini --dry-run --max-chapters 1
```

## Full extraction for one book

```bash
python -m scripts.01_extract_text --book cialdini
python -m scripts.02_map_structure --book cialdini
python -m scripts.03_extract_principles --book cialdini
python -m scripts.04_validate --book cialdini
python -m scripts.05_merge_catalog
```
