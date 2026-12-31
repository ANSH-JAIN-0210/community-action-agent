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
