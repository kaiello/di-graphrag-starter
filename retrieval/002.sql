-- Row triggers cannot see TRUNCATE. The non-INSERT branch of immutable()
-- raises before it accesses NEW. These guard accidental owner operations.
CREATE TRIGGER prevent_truncate BEFORE TRUNCATE ON manifest
    FOR EACH STATEMENT EXECUTE FUNCTION immutable();
CREATE TRIGGER prevent_truncate BEFORE TRUNCATE ON candidate
    FOR EACH STATEMENT EXECUTE FUNCTION immutable();
CREATE TRIGGER prevent_truncate BEFORE TRUNCATE ON item
    FOR EACH STATEMENT EXECUTE FUNCTION immutable();
CREATE TRIGGER prevent_truncate BEFORE TRUNCATE ON edge
    FOR EACH STATEMENT EXECUTE FUNCTION immutable();
CREATE TRIGGER prevent_truncate BEFORE TRUNCATE ON embedding
    FOR EACH STATEMENT EXECUTE FUNCTION immutable();
CREATE TRIGGER prevent_truncate BEFORE TRUNCATE ON seal
    FOR EACH STATEMENT EXECUTE FUNCTION immutable();

-- Keep security_invoker off. The owner checks underlying table permissions
-- while current_user in eligible still identifies the requesting login.
-- Invoker rights would require granting direct access to unfiltered tables.
ALTER VIEW eligible SET (security_invoker = false);
ALTER VIEW claim SET (security_invoker = false);

-- claim looks up SUPPORTED_BY by evidence ID, before knowing its source.
-- permit already has a key matching (principal, rel, eid).
CREATE INDEX edge_by_destination ON edge (rel, kind, dst);
