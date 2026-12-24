CREATE TABLE notice_templates(
 notice_type text NOT NULL,version text NOT NULL,definition jsonb NOT NULL,
 PRIMARY KEY(notice_type,version),
 CHECK(definition->>'version'=version AND definition->>'notice_type'=notice_type));
CREATE TABLE holiday_calendar_versions(version text PRIMARY KEY,first_year int,last_year int,notes text);
CREATE TABLE holidays(version text REFERENCES holiday_calendar_versions,actual date, observed date NOT NULL,name text NOT NULL,PRIMARY KEY(version,actual,name));
CREATE TABLE notices(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 fictional_label text NOT NULL CHECK(fictional_label ~ '^Fictional (Birch|Cedar|Elm|Fern|Maple|Pine|Oak|Willow) [0-9]{3}$'),
 notice_type text NOT NULL,notice_date date NOT NULL,received_date date CHECK(received_date>=notice_date),
 status text NOT NULL DEFAULT 'open' CHECK(status IN ('open','extended','responded','closed','superseded')),
 supersedes_notice_id bigint UNIQUE REFERENCES notices,created_at timestamptz DEFAULT now(),
 idempotency_key text UNIQUE NOT NULL,request_hash text NOT NULL);
CREATE TABLE deadline_computations(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,notice_id bigint NOT NULL REFERENCES notices,
 template_id text NOT NULL,template_version text NOT NULL,calendar_version text NOT NULL REFERENCES holiday_calendar_versions,
 engine_version text NOT NULL, input_snapshot jsonb NOT NULL,deadline_date date NOT NULL,trace jsonb NOT NULL,
 details jsonb NOT NULL,reason text NOT NULL CHECK(reason IN ('initial','extension','correction','reissue')),
 supersedes_computation_id bigint UNIQUE REFERENCES deadline_computations,
 created_at timestamptz DEFAULT now(),
 FOREIGN KEY(template_id,template_version) REFERENCES notice_templates,
 CHECK(jsonb_array_length(trace)>=2),CHECK(reason='initial' OR supersedes_computation_id IS NOT NULL));
CREATE INDEX computations_by_notice ON deadline_computations(notice_id);
CREATE TABLE reminders(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,computation_id bigint NOT NULL REFERENCES deadline_computations,
 offset_days int NOT NULL,remind_on date NOT NULL,status text NOT NULL DEFAULT 'scheduled'
 CHECK(status IN ('scheduled','due','acknowledged','cancelled')),created_at timestamptz DEFAULT now(),
 UNIQUE(computation_id,offset_days));
CREATE INDEX reminders_by_day ON reminders(remind_on) WHERE status='scheduled';
CREATE TABLE audit_log(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,notice_id bigint NOT NULL REFERENCES notices,
 event_type text NOT NULL,actor text NOT NULL,payload jsonb NOT NULL,previous_hash text NOT NULL,
 entry_hash text UNIQUE NOT NULL,created_at timestamptz NOT NULL,UNIQUE(notice_id,previous_hash));
CREATE FUNCTION reject_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'Immutable record in %', TG_TABLE_NAME; END $$;
DO $$ DECLARE t text;
BEGIN
FOREACH t IN ARRAY ARRAY['audit_log','deadline_computations','notice_templates','holiday_calendar_versions','holidays']
LOOP EXECUTE format('CREATE TRIGGER immutable BEFORE UPDATE OR DELETE ON %I FOR EACH ROW EXECUTE FUNCTION reject_mutation()',t);
END LOOP; END $$;
