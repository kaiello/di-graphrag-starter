CREATE EXTENSION vector;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
REVOKE TEMPORARY ON DATABASE postgres FROM PUBLIC;
CREATE ROLE reader LOGIN;
CREATE ROLE limited LOGIN;
CREATE ROLE outsider LOGIN;
CREATE TABLE migration (singleton boolean PRIMARY KEY CHECK(singleton), checksum text NOT NULL);
CREATE TABLE candidate (rel text PRIMARY KEY, scope text NOT NULL, provenance jsonb NOT NULL);
CREATE TABLE item (
    rel text REFERENCES candidate, eid text, data jsonb NOT NULL,
    words tsvector GENERATED ALWAYS AS (to_tsvector('simple', data->>'quote')) STORED,
    PRIMARY KEY(rel,eid), CHECK(eid=data->>'evidence_id' AND rel=data->>'release')
);
CREATE TABLE edge (
    rel text REFERENCES candidate, id text, kind text NOT NULL, src text NOT NULL, dst text NOT NULL,
    PRIMARY KEY(rel,id), CHECK(kind IN ('HAS_PASSAGE','SEE_ALSO','DEFINES','SUPPORTED_BY'))
);
CREATE INDEX support ON edge (rel,kind,dst);
CREATE INDEX forward_edge ON edge (rel,kind,src);
CREATE TABLE embedding (
    rel text, eid text, model text NOT NULL, vec vector(384) NOT NULL,
    PRIMARY KEY(rel,eid), FOREIGN KEY(rel,eid) REFERENCES item
);
CREATE TABLE permit (
    principal name CHECK(principal IN ('reader','limited','outsider')), rel text, eid text,
    PRIMARY KEY(principal,rel,eid), FOREIGN KEY(rel,eid) REFERENCES item
);
CREATE TABLE seal (rel text PRIMARY KEY REFERENCES candidate, checksum text NOT NULL);
CREATE TABLE active (
    singleton boolean PRIMARY KEY DEFAULT true CHECK(singleton),
    rel text REFERENCES seal, generation bigint NOT NULL CHECK(generation >= 0)
);
INSERT INTO active (generation) VALUES (0);

CREATE FUNCTION immutable() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP <> 'INSERT' THEN RAISE EXCEPTION 'append only'; END IF;
    PERFORM pg_advisory_xact_lock(14001);
    IF EXISTS (SELECT FROM seal WHERE rel=NEW.rel) THEN
        RAISE EXCEPTION 'already sealed';
    END IF;
    RETURN NEW;
END $$;
DO $$
DECLARE tab text;
BEGIN
    FOREACH tab IN ARRAY ARRAY['migration','candidate','item','edge','embedding','permit','seal']
    LOOP
        EXECUTE format('CREATE TRIGGER frozen BEFORE UPDATE OR DELETE ON %I
                        FOR EACH ROW EXECUTE FUNCTION immutable()', tab);
        EXECUTE format('CREATE TRIGGER keep BEFORE TRUNCATE ON %I
                        FOR EACH STATEMENT EXECUTE FUNCTION immutable()', tab);
        IF tab IN ('item','edge','embedding','permit') THEN
            EXECUTE format('CREATE TRIGGER locked BEFORE INSERT ON %I
                            FOR EACH ROW EXECUTE FUNCTION immutable()', tab);
        END IF;
    END LOOP;
END $$;

-- Keep owner rights on underlying tables and evaluate current_user as the
-- caller. An invoker view would need reader privileges on unfiltered tables.
CREATE VIEW eligible WITH (security_barrier=true,security_invoker=false) AS
    SELECT c.scope,a.rel,a.generation,i.eid,i.data,i.words,v.vec,v.model,c.provenance
    FROM active a JOIN seal USING(rel) JOIN candidate c USING(rel)
    JOIN permit p USING(rel) JOIN item i USING(rel,eid) JOIN embedding v USING(rel,eid)
    WHERE p.principal=current_user;
CREATE VIEW claim WITH (security_barrier=true,security_invoker=false) AS
    SELECT e.scope,e.rel,e.generation,a.kind,a.src,a.dst,e.data
    FROM eligible e
    JOIN edge s ON s.rel=e.rel AND s.kind='SUPPORTED_BY' AND s.dst=e.eid
    JOIN edge a ON a.rel=e.rel AND a.id=s.src AND a.kind IN ('SEE_ALSO','DEFINES')
    JOIN edge h ON h.rel=e.rel AND h.kind='HAS_PASSAGE'
               AND h.src=e.data->>'revision_id' AND h.dst=e.data->>'passage_id'
    WHERE a.kind='SEE_ALSO' OR a.src=h.dst;
GRANT SELECT ON eligible,claim TO reader,limited,outsider;
