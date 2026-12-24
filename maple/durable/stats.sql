-- Restrict scans of completed history to failed runs.
CREATE INDEX IF NOT EXISTS failed_runs ON maple_v1.runs(workspace)
    WHERE state='failed';

CREATE OR REPLACE FUNCTION maple_v1.runtime_stats(ws text)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER
SET search_path=pg_catalog,maple_v1,pg_temp AS $$
DECLARE observed timestamptz := statement_timestamp();
BEGIN
    IF NOT allowed(ws,'operator') THEN RAISE EXCEPTION 'FORBIDDEN'; END IF;
    RETURN (
        WITH active AS (
            SELECT r.run_id,r.stage,r.revision,r.state,r.approved_until
            FROM runs r WHERE workspace=ws AND state NOT IN ('succeeded','failed','cancelled')
        ), pending AS (
            SELECT t.state,t.lease_until,t.generation,t.policy,
                CASE WHEN a.state IN ('queued','running') AND t.state='ready'
                     AND t.available_at<=observed
                     AND (a.approved_until IS NULL OR a.approved_until>observed)
                THEN greatest(t.available_at,e.occurred_at)
                END AS eligible_since
            FROM active a JOIN tasks t USING(run_id,stage)
            LEFT JOIN events e ON e.run_id=a.run_id AND e.revision=a.revision
                AND a.approved_until IS NOT NULL AND e.kind='approve'
        )
        SELECT jsonb_build_object(
            'active_runs', (SELECT count(*) FROM active),
            'ready_depth', count(eligible_since),
            'oldest_eligible_seconds', greatest(0,extract(epoch FROM observed-min(eligible_since))),
            'expired_leases', count(*) FILTER(WHERE state='leased' AND lease_until<=observed),
            'awaiting_approval', (SELECT count(*) FROM active WHERE state='awaiting_approval'),
            'oldest_approval_seconds', (
                SELECT greatest(0,extract(epoch FROM observed-min(e.occurred_at)))
                FROM active a JOIN events e USING(run_id,revision)
                WHERE a.state='awaiting_approval'
            ),
            'unresolved_effects', count(*) FILTER(WHERE state='uncertain'),
            'retry_exhausted', (SELECT count(*) FROM runs WHERE workspace=ws AND state='failed')
                + count(*) FILTER(WHERE state='uncertain' AND policy='keyed' AND generation>=3),
            'live_agents', (SELECT count(*) FROM agents WHERE workspace=ws AND expires_at>observed)
        ) FROM pending
    );
END $$;
