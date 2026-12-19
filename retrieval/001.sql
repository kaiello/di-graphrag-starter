CREATE EXTENSION IF NOT EXISTS vector;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
DO $$
DECLARE r text;
BEGIN
    FOREACH r IN ARRAY ARRAY['reader','limited','outsider'] LOOP
        IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname=r) THEN
            EXECUTE format('CREATE ROLE %I LOGIN',r);
        END IF;
    END LOOP;
END $$;

CREATE TABLE manifest (
    digest text PRIMARY KEY,
    body jsonb NOT NULL
);
CREATE TABLE candidate (
    rel text PRIMARY KEY CHECK (rel IN ('r1','r2')),
    scope text NOT NULL,
    revision text NOT NULL UNIQUE,
    digest text NOT NULL REFERENCES manifest
);
CREATE TABLE item (
    rel text REFERENCES candidate,
    eid text NOT NULL,
    data jsonb NOT NULL,
    words tsvector GENERATED ALWAYS AS (to_tsvector('simple',data->>'quote')) STORED,
    PRIMARY KEY(rel,eid),
    CHECK (eid=data->>'evidence_id' AND rel=data->>'release')
);
CREATE TABLE edge (
    rel text REFERENCES candidate,
    id text NOT NULL,
    kind text NOT NULL CHECK (kind IN ('HAS_PASSAGE','DEFINES','SEE_ALSO','SUPPORTED_BY')),
    src text NOT NULL,
    dst text NOT NULL,
    PRIMARY KEY(rel,id),
    UNIQUE(rel,kind,src,dst)
);
CREATE TABLE embedding (
    rel text,
    eid text,
    vec vector(384) NOT NULL,
    PRIMARY KEY(rel,eid),
    FOREIGN KEY(rel,eid) REFERENCES item
);
CREATE TABLE seal (
    rel text PRIMARY KEY REFERENCES candidate,
    model text NOT NULL
);
CREATE TABLE active (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    rel text REFERENCES seal,
    generation bigint NOT NULL
);
INSERT INTO active (generation) VALUES (0);
CREATE TABLE permit (
    principal name,
    rel text,
    eid text,
    PRIMARY KEY(principal,rel,eid),
    FOREIGN KEY(rel,eid) REFERENCES item
);

-- The loader serializes under this same transaction lock before populating or sealing.
CREATE FUNCTION immutable() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP <> 'INSERT' THEN RAISE EXCEPTION 'append only'; END IF;
    PERFORM pg_advisory_xact_lock(10001);
    IF EXISTS (SELECT FROM seal WHERE rel=NEW.rel) THEN
        RAISE EXCEPTION 'release already sealed';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER frozen BEFORE UPDATE OR DELETE ON manifest FOR EACH ROW EXECUTE FUNCTION immutable();
CREATE TRIGGER frozen BEFORE UPDATE OR DELETE ON candidate FOR EACH ROW EXECUTE FUNCTION immutable();
CREATE TRIGGER frozen BEFORE UPDATE OR DELETE ON seal FOR EACH ROW EXECUTE FUNCTION immutable();
CREATE TRIGGER frozen BEFORE INSERT OR UPDATE OR DELETE ON item FOR EACH ROW EXECUTE FUNCTION immutable();
CREATE TRIGGER frozen BEFORE INSERT OR UPDATE OR DELETE ON edge FOR EACH ROW EXECUTE FUNCTION immutable();
CREATE TRIGGER frozen BEFORE INSERT OR UPDATE OR DELETE ON embedding FOR EACH ROW EXECUTE FUNCTION immutable();

CREATE VIEW eligible WITH (security_barrier=true) AS
    SELECT c.scope, a.rel, a.generation, i.eid, i.data, i.words, v.vec
    FROM active a
    JOIN candidate c USING (rel)
    JOIN permit p USING (rel)
    JOIN item i USING (rel,eid)
    JOIN embedding v USING (rel,eid)
    WHERE p.principal=current_user;

-- Expose only claims whose exact supporting evidence is itself visible.
CREATE VIEW claim WITH (security_barrier=true) AS
    SELECT e.scope, e.rel, e.generation, a.kind, a.src, a.dst, e.data
    FROM eligible e
    JOIN edge s ON s.rel=e.rel AND s.kind='SUPPORTED_BY' AND s.dst=e.eid
    JOIN edge a ON a.rel=e.rel AND a.id=s.src AND a.kind IN ('SEE_ALSO','DEFINES')
    JOIN edge h ON h.rel=e.rel AND h.kind='HAS_PASSAGE'
               AND h.src=e.data->>'revision_id' AND h.dst=e.data->>'passage_id'
    WHERE a.kind='SEE_ALSO' OR a.src=h.dst;
GRANT SELECT ON eligible, claim TO reader, limited, outsider;
