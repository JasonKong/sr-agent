-- The prompt each diagnosis used, as promptdeck records it: name, version and content hash
-- (ADR 0004, T8.2).
--
-- prompt_version keeps its `vN` form, N being the version of the prompt named here. Rows
-- written before this migration used the diagnosis prompt, as `v1` or `v2`, and have no hash.
ALTER TABLE audit.diagnosis
    ADD COLUMN prompt_name   text NOT NULL DEFAULT 'sr-agent/diagnosis',
    ADD COLUMN prompt_sha256 text CHECK (prompt_sha256 ~ '^[0-9a-f]{64}$');
ALTER TABLE audit.diagnosis ALTER COLUMN prompt_name DROP DEFAULT;
