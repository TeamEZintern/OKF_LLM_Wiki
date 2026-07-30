# OKF LLM Wiki Contract

This repository is a Git-tracked harness for local Open Knowledge Format
(OKF) bundles. The harness is versioned; raw sources and generated concepts
are deliberately ignored by Git.

## Layout

```
bundles/
  research/                  # Concepts synthesized from raw research.
  applications/<app-name>/   # Concepts derived from a software project.
raw/
  unprocessed/               # Immutable source inbox.
  processed/                 # Immutable source archive after ingestion.
  assets/                    # Immutable local attachments.
```

An OKF bundle is any directory under `bundles/`. Use `research/` for
general knowledge and one application bundle per software project. The
application code itself belongs in its own normal Git repository.

## Concept Rules

- Every non-reserved Markdown file in a bundle is an OKF concept and MUST
  begin with parseable YAML frontmatter containing a non-empty `type`.
- `index.md` and `log.md` are reserved operational files, never concepts.
- Use `Topic`, `Entity`, `Decision`, `Synthesis`, `Reference`, and `Query`
  unless a more precise, self-explanatory type is useful.
- Include `title`, one-sentence `description`, and `tags` whenever possible.
- Record provenance in `sources`, not a `# Citations` section. Every source
  entry requires a stable `id` and a `resource` path or URL.
- Attribute source-dependent claims with Markdown footnotes keyed to the
  matching `sources[].id` value, such as `[^attention-paper]`.
- Use file-relative Markdown links between concepts. They work in both
  GitHub-rendered Markdown and Obsidian.
- Treat every `index.md` as generated output. Rebuild it rather than making
  manual edits; the maintenance tool refuses to overwrite unmarked indexes.
- Use `generated: { by, at }` for the last meaningful write, optional
  `verified` events for review, `status` for lifecycle, and `stale_after`
  for an absolute review date.
- Treat unknown frontmatter keys and concept types as valid OKF extensions.

## Ingest Workflow

1. Delete Windows Zone Identifier sidecar files (files named `*:Zone.Identifier`)
   from `raw/unprocessed/` before processing sources.
2. Put a new source in `raw/unprocessed/`; never edit it in place.
3. Bootstrap the destination bundle if it does not yet exist.
4. Read the bundle `index.md` before reading individual concepts.
5. Create or update only the concepts needed to integrate the source.
6. Preserve existing source records and top-level body sections when updating
   a concept. Mark superseded knowledge `deprecated`; do not silently erase it.
7. Move the source to `raw/processed/` after successful integration.
8. Rebuild indexes, run the linter, and add a dated entry to the bundle's
   ignored `log.md`.

## Application Workflow

1. Read the relevant research bundle index and concepts before implementation.
2. Build the application in its own repository, not inside this wiki harness.
3. Record durable outcomes in `bundles/applications/<app-name>/`: architecture,
   decisions, components, experiments, and source references.
4. Link application concepts to the research concepts that informed them.

## Maintenance Workflow

Run `uv run python -m scripts.rebuild_indexes <bundle>` after mutations and
`uv run python -m scripts.lint_wiki <bundle>` before considering the update
complete. Lint errors block ingestion; stale concepts, broken links, and
orphans are review warnings.

`stale_after` follows OKF v0.2 exactly: a concept is stale when the current
date is equal to or later than the recorded date.

The ignored corpus has no Git history or rollback. Back up `bundles/` and
`raw/` outside this repository.
