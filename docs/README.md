# Documentation

## Pipeline overview

1. `scripts/01_extract_text.py` extracts raw text from PDFs into `data/extracted_text/`.
2. `scripts/02_map_structure.py` identifies chapters/sections.
3. `scripts/03_extract_principles.py` runs LLM extraction to produce YAML output.
4. `scripts/04_validate.py` optionally validates principles with a second model.
5. `scripts/05_merge_catalog.py` merges per-book outputs into a catalog.

## Configuration

All configuration is via environment variables (see `.env.example`) and `src/config.py` for per-book settings.

## Troubleshooting

### Chapter Detection Issues
- If chapter detection is off, adjust `BookProcessingConfig` in `src/config.py`.
- Add custom chapter patterns using `custom_chapter_patterns` in book configuration.
- Use `chapter_detection_strict: true` for more aggressive chapter boundary detection.

### Rate Limiting
- If you hit rate limits, increase `GEMINI_RATE_LIMIT_DELAY` in `.env` (try 6.0 or 8.0 seconds).
- Process books incrementally using `--max-chapters` flag.
- Use dry-run mode for testing: `--dry-run`.

### Empty Output
- Confirm PDFs and book IDs match `src/config.py` exactly.
- Verify PDFs contain extractable text (not just scanned images).
- Check `data/extracted_text/` to ensure text extraction succeeded.
- Review `min_chapter_length` setting - chapters below threshold are skipped.

### Quality Issues
- If principles seem generic, adjust prompts in `prompts/extraction_system.txt`.
- Increase `MAX_PRINCIPLES_PER_CHAPTER` if too few principles are extracted.
- Use validation step (`scripts/04_validate.py`) to filter low-quality extractions.

### Configuration Tips
- Use `exclude_pages` to skip front/back matter and indexes.
- Set `front_matter_end_page` and `back_matter_start_page` for better chapter detection.
- Enable `dehyphenate: true` for better text quality from PDFs.
