-- Additive guarded execution. Only the installation owner manages plan pins.
CREATE TABLE IF NOT EXISTS maple_v1.guard_plans (
    workspace text, cap text, fingerprint text NOT NULL CHECK(fingerprint ~ '^[a-f0-9]{64}$'),
    active boolean NOT NULL DEFAULT true, PRIMARY KEY(workspace,cap)
);
CREATE TABLE IF NOT EXISTS maple_v1.guard_runs (
    workspace text, rid text, cap text NOT NULL, submitter text NOT NULL,
    inputs jsonb NOT NULL, checkpoint jsonb, state text NOT NULL DEFAULT 'ready',
    generation bigint NOT NULL DEFAULT 0, holder text, incarnation text, expires timestamptz,
    request_id text, binding text, reviewer text, approved_until timestamptz,
    intent text, PRIMARY KEY(workspace,rid),
    FOREIGN KEY(workspace,cap) REFERENCES maple_v1.guard_plans,
    CHECK(state IN ('ready','leased','awaiting_approval','failed','completed','needs_reconciliation','resolved'))
);
CREATE TABLE IF NOT EXISTS maple_v1.guard_events (
    workspace text, rid text, seq bigint GENERATED ALWAYS AS IDENTITY,
    generation bigint NOT NULL, event text NOT NULL, actor text NOT NULL,
    recorded timestamptz NOT NULL DEFAULT clock_timestamp(), evidence text,
    PRIMARY KEY(workspace,rid,seq),
    FOREIGN KEY(workspace,rid) REFERENCES maple_v1.guard_runs
);

CREATE OR REPLACE FUNCTION maple_v1.guard_action(
    ws text, capability text, id text, op text, body text
) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,maple_v1,pg_temp AS $$
DECLARE p guard_plans; r guard_runs; b jsonb; cp jsonb; result jsonb;
    action text := op; ttl int; desired text; evidence_ref text; claim_time timestamptz;
BEGIN
    IF ws IS NULL OR capability IS NULL OR op IS NULL OR body IS NULL
       OR coalesce(id,'') !~ '^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$'
       OR octet_length(body)>2097152 THEN RAISE EXCEPTION 'INVALID_REQUEST'; END IF;
    b := body::jsonb;
    IF jsonb_typeof(b)<>'object' THEN RAISE EXCEPTION 'INVALID_REQUEST'; END IF;
    IF op='revoke' THEN
        IF NOT allowed(ws,'operator') THEN RAISE EXCEPTION 'FORBIDDEN'; END IF;
        UPDATE guard_plans SET active=false WHERE workspace=ws AND cap=capability
            AND fingerprint=b->>'pin';
        IF NOT FOUND THEN RAISE EXCEPTION 'PLAN_MISMATCH'; END IF;
        RETURN 'true'::jsonb;
    END IF;
    SELECT * INTO p FROM guard_plans WHERE workspace=ws AND cap=capability FOR SHARE;
    IF NOT FOUND OR p.fingerprint IS DISTINCT FROM b->>'pin' THEN
        RAISE EXCEPTION 'PLAN_MISMATCH';
    END IF;
    IF NOT p.active AND op NOT IN ('status','resolve','sweep') THEN
        RAISE EXCEPTION 'POLICY_REVOKED';
    END IF;
    IF op='submit' THEN
        IF NOT allowed(ws,'submitter') THEN RAISE EXCEPTION 'FORBIDDEN'; END IF;
        IF jsonb_typeof(b->'inputs') IS DISTINCT FROM 'object'
           OR octet_length((b->'inputs')::text)>1048576 THEN RAISE EXCEPTION 'INVALID_INPUT'; END IF;
        INSERT INTO guard_runs(workspace,rid,cap,submitter,inputs)
            VALUES(ws,id,capability,session_user,b->'inputs') ON CONFLICT DO NOTHING;
        IF NOT FOUND THEN
            PERFORM 1 FROM guard_runs WHERE workspace=ws AND rid=id AND cap=capability
                AND submitter=session_user AND inputs::text=(b->'inputs')::text;
            IF NOT FOUND THEN RAISE EXCEPTION 'RUN_CONFLICT'; END IF;
            RETURN 'true'::jsonb;
        END IF;
    END IF;
    SELECT * INTO r FROM guard_runs WHERE workspace=ws AND rid=id AND cap=capability FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'RUN_NOT_FOUND'; END IF;
    IF op='status' THEN
        IF NOT (allowed(ws,'operator') OR allowed(ws,'approver')
            OR (allowed(ws,'submitter') AND r.submitter=session_user)) THEN
            RAISE EXCEPTION 'FORBIDDEN'; END IF;
        RETURN jsonb_build_object('state',r.state,'checkpoint',r.checkpoint,
            'generation',r.generation,'request_id',r.request_id,'active',p.active,
            'intent',r.intent,'events',coalesce((SELECT jsonb_agg(to_jsonb(e) ORDER BY seq)
            FROM (SELECT seq,generation,event,actor,recorded,evidence FROM guard_events
                  WHERE workspace=ws AND rid=id ORDER BY seq DESC LIMIT 256) e),'[]'::jsonb));
    ELSIF op='submit' THEN
        result := 'true'::jsonb;
    ELSIF op='approve' THEN
        IF NOT allowed(ws,'approver') OR session_user=r.submitter THEN
            RAISE EXCEPTION 'FORBIDDEN'; END IF;
        ttl := (b->>'ttl')::int;
        IF ttl IS NULL OR ttl NOT BETWEEN 1 AND 3600 OR r.state<>'awaiting_approval'
            OR r.request_id IS NULL OR r.request_id IS DISTINCT FROM b->>'request_id' THEN
            RAISE EXCEPTION 'INVALID_APPROVAL'; END IF;
        UPDATE guard_runs SET state='ready',reviewer=session_user,
            approved_until=clock_timestamp()+make_interval(secs=>ttl) WHERE workspace=ws AND rid=id;
    ELSIF op IN ('sweep','resolve') THEN
        IF NOT allowed(ws,'operator') THEN RAISE EXCEPTION 'FORBIDDEN'; END IF;
        IF op='sweep' THEN
            IF r.state<>'leased' OR r.intent IS NULL OR r.expires>clock_timestamp() THEN
                RAISE EXCEPTION 'INVALID_RECOVERY'; END IF;
            UPDATE guard_runs SET state='needs_reconciliation' WHERE workspace=ws AND rid=id;
        ELSE
            evidence_ref:=b->>'evidence';
            IF r.state<>'needs_reconciliation' OR coalesce(evidence_ref,'') !~ '^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$'
                THEN RAISE EXCEPTION 'INVALID_RESOLUTION'; END IF;
            UPDATE guard_runs SET state='resolved' WHERE workspace=ws AND rid=id;
        END IF;
    ELSE
        PERFORM require_worker(ws,b->>'agent',b->>'token',capability);
        IF op='claim' THEN
            ttl := (b->>'ttl')::int;
            IF ttl IS NULL OR ttl NOT BETWEEN 1 AND 300 THEN RAISE EXCEPTION 'INVALID_LEASE'; END IF;
            -- One expiry decision for the locked row, including the intent barrier.
            claim_time := clock_timestamp();
            IF r.state='leased' AND r.expires<=claim_time AND r.intent IS NOT NULL THEN
                UPDATE guard_runs SET state='needs_reconciliation' WHERE workspace=ws AND rid=id;
                action := 'uncertain';
                result := '{"state":"needs_reconciliation"}'::jsonb;
            ELSIF r.intent IS NULL AND (r.state='ready' OR (r.state='leased' AND r.expires<=claim_time)) THEN
                UPDATE guard_runs SET generation=generation+1,holder=b->>'agent',incarnation=b->>'token',
                    state='leased',expires=clock_timestamp()+make_interval(secs=>ttl)
                    WHERE workspace=ws AND rid=id RETURNING generation INTO r.generation;
                result := jsonb_build_object('state','leased','generation',r.generation,
                    'inputs',r.inputs,'checkpoint',r.checkpoint);
            ELSE RAISE EXCEPTION 'NOT_READY'; END IF;
        ELSE
            IF r.state<>'leased' OR r.expires<=clock_timestamp() OR r.holder IS DISTINCT FROM b->>'agent'
              OR r.incarnation IS DISTINCT FROM b->>'token' OR r.generation::text IS DISTINCT FROM b->>'generation'
              THEN RAISE EXCEPTION 'STALE_LEASE'; END IF;
            IF op='check' THEN RETURN 'true'::jsonb;
            ELSIF op='dispatch' THEN
                IF r.intent IS NOT NULL THEN RAISE EXCEPTION 'EFFECT_PENDING'; END IF;
                IF b->>'binding' IS NOT NULL THEN
                    IF r.binding IS DISTINCT FROM b->>'binding' OR r.reviewer IS NULL
                        OR r.reviewer=session_user OR r.approved_until IS NULL
                        OR r.approved_until<=clock_timestamp() THEN
                        RETURN 'false'::jsonb;
                    END IF;
                    -- Loss of the issuing grant invalidates an unused approval.
                    PERFORM 1 FROM grants g WHERE g.principal=r.reviewer AND g.workspace=ws
                        AND g.role_name='approver' AND g.capability='' FOR SHARE SKIP LOCKED;
                    IF NOT FOUND THEN RETURN 'false'::jsonb; END IF;
                    PERFORM require_worker(ws,b->>'agent',b->>'token',capability);
                    IF r.approved_until<=clock_timestamp() THEN RETURN 'false'::jsonb; END IF;
                    IF r.expires<=clock_timestamp() THEN RAISE EXCEPTION 'STALE_LEASE'; END IF;
                    action := 'consume';
                ELSIF r.binding IS NOT NULL THEN RAISE EXCEPTION 'APPROVAL_MISMATCH';
                END IF;
                UPDATE guard_runs SET request_id=NULL,binding=NULL,approved_until=NULL,reviewer=NULL,
                    intent=b->>'intent' WHERE workspace=ws AND rid=id;
                result := 'true'::jsonb;
            ELSIF op='publish' THEN
                desired := b->>'state';
                cp := b->'checkpoint';
                IF desired IS NULL OR desired NOT IN ('ready','completed','awaiting_approval','failed')
                   OR jsonb_typeof(cp) IS DISTINCT FROM 'object' OR cp->>'run_id' IS DISTINCT FROM id
                   OR octet_length(cp::text)>1572864 THEN RAISE EXCEPTION 'INVALID_CHECKPOINT'; END IF;
                IF desired='awaiting_approval' AND coalesce(b->>'binding','') !~ '^[a-f0-9]{64}$' THEN
                    RAISE EXCEPTION 'INVALID_APPROVAL'; END IF;
                IF r.intent IS NOT NULL AND desired NOT IN ('completed','ready') THEN
                    desired:='needs_reconciliation'; END IF;
                UPDATE guard_runs SET state=desired,checkpoint=cp,
                    request_id=CASE WHEN desired='awaiting_approval' THEN gen_random_uuid()::text END,
                    binding=CASE WHEN desired='awaiting_approval' THEN b->>'binding' END,
                    intent=CASE WHEN desired='needs_reconciliation' THEN intent END,
                    reviewer=NULL,approved_until=NULL WHERE workspace=ws AND rid=id;
                action:=desired;
                result:=to_jsonb(desired);
            ELSE RAISE EXCEPTION 'INVALID_OPERATION'; END IF;
        END IF;
    END IF;
    INSERT INTO guard_events(workspace,rid,generation,event,actor,evidence)
        VALUES(ws,id,r.generation,action,session_user,evidence_ref);
    RETURN coalesce(result,'true'::jsonb);
END $$;
