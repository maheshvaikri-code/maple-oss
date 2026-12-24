-- v1. Only entry points use SECURITY DEFINER. Internal helpers are invoker-only.
CREATE TABLE IF NOT EXISTS maple_v1.definitions (
    workspace text, workflow text, version text, plan jsonb NOT NULL,
    PRIMARY KEY(workspace,workflow,version)
);
-- Workers can verify their exact pinned topology without direct table access.
CREATE OR REPLACE FUNCTION maple_v1.matches_definition(
    ws text, wf text, ver text, spec text
) RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
SET search_path=pg_catalog,maple_v1,pg_temp AS $$
    SELECT CASE WHEN octet_length(spec) BETWEEN 1 AND 65536
        AND maple_v1.allowed(ws,'worker',wf||'@'||ver)
    THEN EXISTS (SELECT FROM maple_v1.definitions d
        WHERE d.workspace=ws AND d.workflow=wf AND d.version=ver
        AND d.plan=spec::jsonb)
    ELSE false END
$$;

CREATE TABLE IF NOT EXISTS maple_v1.runs (
    run_id text PRIMARY KEY DEFAULT gen_random_uuid()::text,
    workspace text NOT NULL, principal text NOT NULL, submission_key text NOT NULL,
    workflow text NOT NULL, version text NOT NULL, payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    state text NOT NULL DEFAULT 'queued' CHECK (state IN
      ('queued','running','awaiting_approval','needs_reconciliation','succeeded','cancelled','failed')),
    revision bigint NOT NULL DEFAULT 0, stage int NOT NULL DEFAULT -1,
    approved_until timestamptz, cancellation boolean NOT NULL DEFAULT false,
    UNIQUE(workspace,principal,submission_key),
    FOREIGN KEY(workspace,workflow,version) REFERENCES maple_v1.definitions
);
CREATE INDEX IF NOT EXISTS ready_runs ON maple_v1.runs
    (workspace,workflow,version,created_at) WHERE state IN ('queued','running');
CREATE INDEX IF NOT EXISTS active_runs ON maple_v1.runs(workspace)
    WHERE state NOT IN ('succeeded','failed','cancelled');
CREATE TABLE IF NOT EXISTS maple_v1.capacity (
    workspace text PRIMARY KEY, max_active int NOT NULL DEFAULT 10000 CHECK(max_active>0)
);
CREATE TABLE IF NOT EXISTS maple_v1.tasks (
    task_id text PRIMARY KEY DEFAULT gen_random_uuid()::text,
    run_id text NOT NULL REFERENCES maple_v1.runs,
    stage int NOT NULL, name text NOT NULL, policy text NOT NULL
        CHECK(policy IN ('pure','keyed','opaque')),
    state text NOT NULL DEFAULT 'ready'
        CHECK(state IN ('ready','leased','completed','uncertain','failed','cancelled')),
    available_at timestamptz NOT NULL, started_at timestamptz,
    generation int NOT NULL DEFAULT 0, agent_id text, incarnation text,
    lease_until timestamptz, output jsonb,
    UNIQUE(run_id,stage,name)
);
CREATE TABLE IF NOT EXISTS maple_v1.events (
    run_id text REFERENCES maple_v1.runs, revision bigint, kind text NOT NULL,
    principal text NOT NULL, occurred_at timestamptz DEFAULT clock_timestamp(),
    task_id text, reason text, PRIMARY KEY(run_id,revision)
);

ALTER TABLE maple_v1.events ADD COLUMN IF NOT EXISTS stage int,
    ADD COLUMN IF NOT EXISTS action text, ADD COLUMN IF NOT EXISTS generation int,
    ADD COLUMN IF NOT EXISTS agent_id text;

CREATE OR REPLACE FUNCTION maple_v1.record_event(rid text, kind text,
    tid text DEFAULT NULL, reason text DEFAULT NULL) RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog,maple_v1,pg_temp AS $$
DECLARE rev bigint;
BEGIN
    UPDATE runs SET revision=revision+1 WHERE run_id=rid RETURNING revision INTO rev;
    INSERT INTO events(run_id,revision,kind,principal,task_id,reason,
                       stage,action,generation,agent_id)
      SELECT rid,rev,$2,session_user,tid,$4,r.stage,t.name,t.generation,t.agent_id
        FROM runs r LEFT JOIN tasks t ON t.task_id=tid WHERE r.run_id=rid;
END $$;

CREATE OR REPLACE FUNCTION maple_v1.advance_stage(rid text) RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog,maple_v1,pg_temp AS $$
DECLARE next_stage int; actions jsonb; next_state text;
BEGIN
    SELECT r.stage+1, d.plan->(r.stage+1) INTO next_stage,actions
      FROM runs r JOIN definitions d USING(workspace,workflow,version)
      WHERE run_id=rid;
    IF actions IS NULL THEN
        UPDATE runs SET state='succeeded',approved_until=NULL WHERE run_id=rid;
        PERFORM record_event(rid,'succeeded');
        RETURN;
    END IF;
    next_state := CASE WHEN (actions->0->>'approval')::boolean
                      THEN 'awaiting_approval' ELSE 'queued' END;
    UPDATE runs SET stage=next_stage,state=next_state,approved_until=NULL WHERE run_id=rid;
    INSERT INTO tasks(run_id,stage,name,policy,available_at)
        SELECT rid,next_stage,a->>'name',a->>'policy',
               clock_timestamp()+make_interval(secs=>coalesce((a->>'delay_seconds')::int,0))
        FROM jsonb_array_elements(actions) AS a;
    PERFORM record_event(rid,next_state);
END $$;

-- Apply the same limits to direct SQL clients. PostgreSQL expands exponent
-- notation, so raw wire length alone is not an adequate memory bound.
CREATE OR REPLACE FUNCTION maple_v1.checked_json(body text) RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog,maple_v1,pg_temp AS $$
DECLARE parsed jsonb;
BEGIN
    IF body IS NULL OR octet_length(body)>65536 THEN RAISE EXCEPTION 'INVALID_JSON'; END IF;
    parsed := body::jsonb;
    IF pg_column_size(parsed)>131072 OR octet_length(parsed::text)>65536 THEN
        RAISE EXCEPTION 'INVALID_JSON';
    END IF;
    IF EXISTS (
        WITH RECURSIVE tree(v, depth) AS (
          SELECT parsed,0
          UNION ALL
          SELECT child.value, tree.depth+1 FROM tree
          CROSS JOIN LATERAL (
            SELECT value FROM jsonb_each(CASE WHEN jsonb_typeof(v)='object' THEN v ELSE '{}' END)
            UNION ALL
            SELECT value FROM jsonb_array_elements(CASE WHEN jsonb_typeof(v)='array' THEN v ELSE '[]' END)
          ) child WHERE tree.depth<=32
        )
        SELECT FROM tree WHERE depth>32 OR CASE WHEN jsonb_typeof(v)='number'
            THEN abs(v::text::numeric)>1e308::numeric OR length(v::text)>400 ELSE false END
    ) THEN RAISE EXCEPTION 'INVALID_JSON'; END IF;
    RETURN parsed;
EXCEPTION WHEN data_exception OR program_limit_exceeded THEN
    RAISE EXCEPTION 'INVALID_JSON';
END $$;

CREATE OR REPLACE FUNCTION maple_v1.submit_run(ws text, skey text, wf text,
    ver text, body text, spec text) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER
-- Replacing this routine with pre-barrier SQL must remove its capability.
SET maple.replay_barrier='1'
SET search_path=pg_catalog,maple_v1,pg_temp AS $$
DECLARE r runs; rid text; ceiling int;
BEGIN
    IF NOT allowed(ws,'submitter') THEN RAISE EXCEPTION 'FORBIDDEN'; END IF;
    IF coalesce(length(trim(skey)),0)=0 OR length(skey)>200 OR octet_length(body)>65536
        OR octet_length(spec)>65536 THEN RAISE EXCEPTION 'INVALID_SUBMISSION'; END IF;
    IF NOT EXISTS(SELECT FROM definitions WHERE workspace=ws AND workflow=wf
        AND version=ver AND plan=spec::jsonb) THEN RAISE EXCEPTION 'PLAN_MISMATCH'; END IF;
    INSERT INTO runs(workspace,principal,submission_key,workflow,version,payload)
        VALUES(ws,session_user,skey,wf,ver,checked_json(body))
        ON CONFLICT(workspace,principal,submission_key) DO NOTHING RETURNING run_id INTO rid;
    IF rid IS NOT NULL THEN
        -- Serialize new admissions only. The insert rolls back on overload.
        -- Updating the row also detects obsolete repeatable-read snapshots.
        INSERT INTO capacity AS c(workspace) VALUES(ws)
            ON CONFLICT(workspace) DO UPDATE SET max_active=c.max_active
            RETURNING max_active INTO ceiling;
        IF (SELECT count(*) FROM runs WHERE workspace=ws AND
            state NOT IN ('succeeded','failed','cancelled'))>ceiling THEN
            RAISE EXCEPTION 'OVERLOADED';
        END IF;
        PERFORM record_event(rid,'accepted');
        PERFORM advance_stage(rid);
    END IF;
    SELECT * INTO STRICT r FROM runs WHERE workspace=ws AND principal=session_user
        AND submission_key=skey;
    IF (r.workflow,r.version,r.payload) IS DISTINCT FROM (wf,ver,body::jsonb) THEN
        RAISE EXCEPTION 'IDEMPOTENCY_CONFLICT';
    END IF;
    IF rid IS NULL THEN
        -- A previous waiter may have lost replication confirmation after
        -- local commit. Generate WAL so replay also waits for a fresh flush
        -- without changing the receipt, revision or action history.
        UPDATE runs SET revision=revision WHERE run_id=r.run_id;
    END IF;
    RETURN jsonb_build_object('run_id',r.run_id,'version',r.version,'accepted_at',r.created_at);
END $$;

CREATE OR REPLACE FUNCTION maple_v1.read_run(ws text,rid text,view_name text)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER
SET search_path=pg_catalog,maple_v1,pg_temp AS $$
DECLARE r runs;
BEGIN
    SELECT * INTO r FROM runs WHERE run_id=rid AND workspace=ws;
    IF NOT FOUND OR NOT (allowed(ws,'operator') OR allowed(ws,'approver') OR
        (allowed(ws,'submitter') AND r.principal=session_user)) THEN
        RAISE EXCEPTION 'FORBIDDEN';
    END IF;
    IF view_name='result' THEN
        IF r.state<>'succeeded' THEN RAISE EXCEPTION 'RESULT_NOT_READY'; END IF;
        RETURN (SELECT jsonb_object_agg(name,output) FROM tasks
                WHERE run_id=rid AND stage=r.stage);
    ELSIF view_name='history' THEN
        RETURN (SELECT jsonb_agg(to_jsonb(e)-'reason' ORDER BY e.revision)
                FROM events e WHERE run_id=rid);
    ELSIF view_name<>'status' THEN RAISE EXCEPTION 'INVALID_OPERATION'; END IF;
    RETURN (to_jsonb(r)-'payload'-'submission_key') || jsonb_build_object(
      'next_action', CASE r.state
          WHEN 'needs_reconciliation' THEN
              'Check provider records against task_id. Resolve only verified success. Do not retry.'
          WHEN 'awaiting_approval' THEN 'Request independent review of this revision.'
          WHEN 'queued' THEN 'Check for a compatible worker and the scheduled start time.'
          WHEN 'running' THEN 'Monitor the lease and wait for completion or recovery.'
          WHEN 'succeeded' THEN 'Read the recorded result.'
          WHEN 'failed' THEN 'Inspect exhausted attempts before submitting new work.'
          WHEN 'cancelled' THEN 'No further dispatch. Inspect history for prior effects.'
      END, 'tasks',
      (SELECT jsonb_agg(to_jsonb(t)-'incarnation'-'output' ORDER BY name)
       FROM tasks t WHERE t.run_id=rid AND t.stage=r.stage));
END $$;

-- Only a live registration with a current grant can take or finish work.
CREATE OR REPLACE FUNCTION maple_v1.require_worker(ws text, aid text, token text, cap text)
RETURNS void LANGUAGE plpgsql SET search_path=pg_catalog,maple_v1,pg_temp AS $$
BEGIN
    IF NOT allowed(ws,'worker',cap) THEN RAISE EXCEPTION 'FORBIDDEN'; END IF;
    PERFORM 1 FROM agents WHERE workspace=ws AND agent_id=aid
        AND incarnation=token AND principal=session_user FOR SHARE;
    PERFORM 1 FROM agents WHERE workspace=ws AND agent_id=aid AND incarnation=token
        AND principal=session_user AND cap=ANY(capabilities)
        AND expires_at>clock_timestamp();
    IF NOT FOUND THEN RAISE EXCEPTION 'STALE_AGENT'; END IF;
END $$;

CREATE OR REPLACE FUNCTION maple_v1.claim_task(ws text,aid text,token text,
    cap text,ttl text,handlers text) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,maple_v1,pg_temp AS $$
DECLARE r runs; t tasks; tid text; prior jsonb; recovery_seconds numeric;
BEGIN
    IF coalesce(ttl,'') !~ '^[1-9][0-9]{0,2}$' OR ttl::int>300
        OR octet_length(handlers)>65536 THEN RAISE EXCEPTION 'INVALID_LEASE'; END IF;
    PERFORM require_worker(ws,aid,token,cap);
    -- Serialize transitions per run, releasing the lock before executing code.
    SELECT a.task_id INTO tid FROM runs x JOIN tasks a USING(run_id)
        WHERE x.workspace=ws AND x.workflow=split_part(cap,'@',1)
        AND x.version=split_part(cap,'@',2) AND x.workflow||'@'||x.version=cap
        AND x.state IN ('queued','running') AND x.stage=a.stage
        AND handlers::jsonb ? a.name
        AND ((a.state='ready' AND a.available_at<=clock_timestamp())
          OR (a.state='leased' AND a.lease_until<=clock_timestamp()))
        ORDER BY x.created_at,x.run_id,a.name LIMIT 1 FOR UPDATE OF x SKIP LOCKED;
    IF tid IS NULL THEN RETURN NULL; END IF;
    SELECT * INTO STRICT t FROM tasks WHERE task_id=tid FOR UPDATE;
    SELECT * INTO STRICT r FROM runs WHERE run_id=t.run_id;
    -- A concurrent completion may have changed the candidate before the lock.
    IF r.stage<>t.stage OR r.state NOT IN ('queued','running') OR
       NOT ((t.state='ready' AND t.available_at<=clock_timestamp()) OR
            (t.state='leased' AND t.lease_until<=clock_timestamp())) THEN RETURN NULL; END IF;
    IF (t.policy='opaque' AND t.generation>0) OR
       (t.policy='keyed' AND t.started_at<=clock_timestamp()-interval '5 minutes')
       OR t.generation>=3 THEN
        UPDATE tasks SET state=CASE WHEN t.policy='pure' THEN 'failed' ELSE 'uncertain' END
            WHERE task_id=tid;
        UPDATE runs SET state=CASE WHEN t.policy='pure' THEN 'failed'
            ELSE 'needs_reconciliation' END WHERE run_id=r.run_id;
        IF t.policy='pure' THEN
            UPDATE tasks SET state='cancelled' WHERE run_id=t.run_id
                AND stage=t.stage AND state IN ('ready','leased');
        END IF;
        PERFORM record_event(r.run_id,'recovery_stopped',tid);
        RETURN NULL;
    END IF;
    IF r.approved_until IS NOT NULL AND r.approved_until<=clock_timestamp() THEN
        UPDATE runs SET state='awaiting_approval',approved_until=NULL WHERE run_id=r.run_id;
        PERFORM record_event(r.run_id,'approval_expired',tid);
        RETURN NULL;
    END IF;
    PERFORM require_worker(ws,aid,token,cap);
    IF t.state='leased' THEN
        recovery_seconds := greatest(0,extract(epoch FROM clock_timestamp()-t.lease_until));
    END IF;
    UPDATE tasks SET state='leased', agent_id=aid, incarnation=token,
        generation=generation+1, started_at=coalesce(started_at,clock_timestamp()),
        lease_until=clock_timestamp()+make_interval(secs=>ttl::int)
        WHERE task_id=tid RETURNING * INTO t;
    UPDATE runs SET state='running' WHERE run_id=r.run_id;
    PERFORM record_event(r.run_id,'claimed',tid);
    SELECT jsonb_object_agg(name,output) INTO prior FROM tasks
        WHERE run_id=r.run_id AND stage=t.stage-1;
    RETURN jsonb_build_object('task_id',tid,'generation',t.generation,'name',t.name,
        'policy',t.policy,'effect_key',tid,'recovery_seconds',recovery_seconds,
        'payload',r.payload,'prior',coalesce(prior,'{}'::jsonb));
END $$;

CREATE OR REPLACE FUNCTION maple_v1.lock_task(ws text, aid text, token text,tid text,gen text)
RETURNS maple_v1.tasks LANGUAGE plpgsql SET search_path=pg_catalog,maple_v1,pg_temp AS $$
DECLARE t tasks; r runs;
BEGIN
    SELECT x.* INTO r FROM runs x JOIN tasks a USING(run_id)
        WHERE x.workspace=ws AND a.task_id=tid AND x.state='running'
        AND x.stage=a.stage FOR UPDATE OF x;
    IF NOT FOUND THEN RAISE EXCEPTION 'STALE_LEASE'; END IF;
    PERFORM require_worker(ws,aid,token,r.workflow||'@'||r.version);
    SELECT * INTO t FROM tasks WHERE task_id=tid AND agent_id=aid
        AND incarnation=token AND state='leased' AND generation::text=gen FOR UPDATE;
    IF NOT FOUND OR t.lease_until<=clock_timestamp() THEN RAISE EXCEPTION 'STALE_LEASE'; END IF;
    PERFORM require_worker(ws,aid,token,r.workflow||'@'||r.version);
    RETURN t;
END $$;

CREATE OR REPLACE FUNCTION maple_v1.renew_task(ws text, aid text, token text,
   tid text, gen text, ttl text) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,maple_v1,pg_temp AS $$
BEGIN
    IF coalesce(ttl,'') !~ '^[1-9][0-9]{0,2}$' OR ttl::int>300 THEN
        RAISE EXCEPTION 'INVALID_LEASE';
    END IF;
    PERFORM lock_task(ws,aid,token,tid,gen);
    UPDATE tasks SET lease_until=clock_timestamp()+make_interval(secs=>ttl::int)
        WHERE task_id=tid;
    RETURN 'true'::jsonb;
END $$;

CREATE OR REPLACE FUNCTION maple_v1.finish_task(ws text, aid text, token text,
    tid text, gen text, outcome text, body text) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,maple_v1,pg_temp AS $$
DECLARE t tasks;
BEGIN
    IF octet_length(body)>65536 OR body IS NULL THEN RAISE EXCEPTION 'INVALID_JSON'; END IF;
    t := lock_task(ws,aid,token,tid,gen);
    IF outcome='success' THEN
        UPDATE tasks SET state='completed',output=checked_json(body) WHERE task_id=tid;
        PERFORM record_event(t.run_id,'completed',tid);
        IF NOT EXISTS (SELECT FROM tasks a WHERE a.run_id=t.run_id
            AND a.stage=t.stage AND a.state<>'completed') THEN
            PERFORM advance_stage(t.run_id);
        END IF;
    ELSIF outcome='error' THEN
        IF t.policy='opaque' OR (t.policy='keyed' AND t.generation>=3) THEN
            UPDATE tasks SET state='uncertain' WHERE task_id=tid;
            UPDATE runs SET state='needs_reconciliation' WHERE run_id=t.run_id;
            PERFORM record_event(t.run_id,'uncertain',tid);
        ELSIF t.generation>=3 THEN
            UPDATE tasks SET state='failed' WHERE task_id=tid;
            UPDATE runs SET state='failed' WHERE run_id=t.run_id;
            UPDATE tasks SET state='cancelled' WHERE run_id=t.run_id
                AND stage=t.stage AND state IN ('ready','leased');
            PERFORM record_event(t.run_id,'failed',tid);
        ELSE
            UPDATE tasks SET state='ready',
                available_at=clock_timestamp()+make_interval(secs=>power(2,t.generation-1)+random())
                WHERE task_id=tid;
            PERFORM record_event(t.run_id,'retry_scheduled',tid);
        END IF;
    ELSE RAISE EXCEPTION 'INVALID_OUTCOME';
    END IF;
    RETURN 'true'::jsonb;
END $$;

CREATE OR REPLACE FUNCTION maple_v1.decide_run(ws text,rid text,rev text,
    command text,reason text,body text) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,maple_v1,pg_temp AS $$
DECLARE r runs; tid text;
BEGIN
    IF NOT (CASE WHEN command IN ('approve','revoke') THEN allowed(ws,'approver')
                ELSE allowed(ws,'operator') END) THEN RAISE EXCEPTION 'FORBIDDEN'; END IF;
    IF coalesce(length(trim(reason)),0)=0 OR length(reason)>512 THEN
        RAISE EXCEPTION 'INVALID_REASON';
    END IF;
    SELECT * INTO r FROM runs WHERE workspace=ws AND run_id=rid FOR UPDATE;
    IF NOT FOUND OR (command IN ('approve','revoke') AND r.principal=session_user)
        THEN RAISE EXCEPTION 'FORBIDDEN'; END IF;
    IF r.revision::text IS DISTINCT FROM rev THEN RAISE EXCEPTION 'STALE_REVISION'; END IF;
    IF command='approve' AND r.state='awaiting_approval' THEN
        UPDATE runs SET state='queued',approved_until=clock_timestamp()+interval '15 minutes'
            WHERE run_id=rid;
    ELSIF command='revoke' AND r.approved_until IS NOT NULL
       AND r.state IN ('queued','running') AND EXISTS (
         SELECT FROM tasks WHERE run_id=rid AND stage=r.stage AND state='ready'
       ) THEN
        UPDATE runs SET state='awaiting_approval',approved_until=NULL WHERE run_id=rid;
    ELSIF command='cancel' AND r.state IN ('queued','running','awaiting_approval') THEN
        UPDATE tasks SET state='uncertain' WHERE run_id=rid AND stage=r.stage
            AND state IN ('ready','leased') AND generation>0 AND policy<>'pure'
            RETURNING task_id INTO tid;
        UPDATE tasks SET state='cancelled' WHERE run_id=rid AND stage=r.stage
            AND state IN ('ready','leased');
        UPDATE runs SET cancellation=true,state=CASE WHEN tid IS NULL THEN 'cancelled'
            ELSE 'needs_reconciliation' END WHERE run_id=rid;
    ELSIF command='resolve' AND r.state='needs_reconciliation' THEN
        IF body IS NULL OR octet_length(body)>65536 THEN RAISE EXCEPTION 'INVALID_JSON'; END IF;
        UPDATE tasks SET state='completed',output=checked_json(body) WHERE run_id=rid
            AND stage=r.stage AND state='uncertain' RETURNING task_id INTO STRICT tid;
        PERFORM record_event(rid,command,tid,reason);
        IF r.cancellation THEN
            UPDATE runs SET state='cancelled' WHERE run_id=rid;
            PERFORM record_event(rid,'cancelled',tid);
        ELSE PERFORM advance_stage(rid); END IF;
        RETURN read_run(ws,rid,'status');
    ELSE RAISE EXCEPTION 'INVALID_TRANSITION';
    END IF;
    PERFORM record_event(rid,command,tid,reason);
    RETURN read_run(ws,rid,'status');
END $$;
