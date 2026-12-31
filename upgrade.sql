ALTER TABLE model ADD COLUMN IF NOT EXISTS evaluated bigint DEFAULT 0,
    ADD COLUMN IF NOT EXISTS squared_error float8 DEFAULT 0;
ALTER TABLE cases ADD COLUMN IF NOT EXISTS prediction float8,
    ADD COLUMN IF NOT EXISTS propensity float8,
    ADD COLUMN IF NOT EXISTS policy text,
    ADD COLUMN IF NOT EXISTS learned_at timestamptz,
    ADD COLUMN IF NOT EXISTS request_key text,
    ADD COLUMN IF NOT EXISTS failures integer DEFAULT 0;
CREATE UNIQUE INDEX IF NOT EXISTS submission ON cases(owner,request_key);
CREATE INDEX IF NOT EXISTS timeline ON cases(owner,id DESC);
CREATE INDEX IF NOT EXISTS pending ON cases(due,id) WHERE success IS NULL AND stage<4 AND failures<5;
CREATE INDEX IF NOT EXISTS delivery ON cases(recipient,created) WHERE recipient IS NOT NULL;
CREATE TABLE IF NOT EXISTS accounts (
    username text PRIMARY KEY, identity text UNIQUE NOT NULL, password_hash text NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    digest text PRIMARY KEY, identity text REFERENCES accounts(identity), expires timestamptz NOT NULL
);
CREATE TABLE IF NOT EXISTS quotas (
    bucket text PRIMARY KEY, expires timestamptz NOT NULL, used integer NOT NULL
);
CREATE INDEX IF NOT EXISTS quota_expiry ON quotas(expires);
CREATE INDEX IF NOT EXISTS memory_lookup ON cases(owner,area,id DESC) WHERE success IS TRUE;
ALTER TABLE cases ADD COLUMN IF NOT EXISTS use_ai boolean DEFAULT false;
CREATE TABLE IF NOT EXISTS activity (
  event_id bigint generated always as identity primary key,
  recorded timestamptz default now(), case_id bigint, event text, stage integer
);
CREATE INDEX IF NOT EXISTS activity_case ON activity(case_id,event_id);
CREATE OR REPLACE FUNCTION record_case_event() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 INSERT INTO activity(case_id,event,stage) VALUES (NEW.id,
 CASE WHEN TG_OP='INSERT' THEN 'created'
      WHEN NEW.success IS DISTINCT FROM OLD.success THEN 'outcome'
      WHEN NEW.failures IS DISTINCT FROM OLD.failures THEN 'failed'
      WHEN NEW.stage IS DISTINCT FROM OLD.stage THEN 'processed'
      ELSE 'delivery' END,NEW.stage);
 RETURN NEW;
END $$;
DROP TRIGGER IF EXISTS case_events ON cases;
CREATE TRIGGER case_events AFTER INSERT OR UPDATE ON cases FOR EACH ROW EXECUTE FUNCTION record_case_event();
