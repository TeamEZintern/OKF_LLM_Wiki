# OpenCode Output Summary

Final answer to the prompt to create this repo.

## Implemented

- Initialized Git and built a framework-neutral OKF v0.2 wiki harness.
- Added ignored local bundle roots:
- bundles/research/
- bundles/applications/\<app-name>/
- raw/unprocessed/, raw/processed/, and raw/assets/
- .gitignore tracks only the directory skeleton via .gitkeep; generated concepts, PDFs, indexes, logs, raw sources, virtual environments, and caches remain local.


## Wiki Operations

- AGENTS.md defines the research ingestion and application-feedback workflow.
- templates/ contains canonical OKF concept, index, and log templates.
- scripts.bootstrap_local_wiki creates a bundle without overwriting existing content.
- scripts.rebuild_indexes creates progressive-disclosure indexes from frontmatter, fails on malformed concepts, and protects unmarked manual indexes.
- scripts.lint_wiki validates frontmatter, provenance IDs/resources, lifecycle fields, review events, links, stale concepts, and orphans.
- Initialized and validated the ignored bundles/research/ bundle.


## Use

uv sync
uv run python -m scripts.bootstrap_local_wiki bundles/research
uv run python -m scripts.rebuild_indexes bundles/research
uv run python -m scripts.lint_wiki bundles/research
Place a paper in raw/unprocessed/, then direct an AI agent to follow AGENTS.md. It will build research concepts in bundles/research/; application-derived decisions and experiments belong in bundles/applications/\<app-name>/.


## Verified

- uv run python -m unittest discover -s tests -v: 9 passing tests.
- uv run ruff check .
- uv run ruff format --check .
- uv run python -m compileall -q scripts tests
- Local research-bundle lint: 0 error(s), 0 warning(s).
- Ignore boundary confirmed: bundles/research/index.md is ignored, while .gitkeep markers remain trackable.
- UBS scan: no critical or warning findings.


Git is initialized but no commit was created, since you did not request one.