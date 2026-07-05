"""Mock remediation actions. Each takes the incident and returns
{"status": "ok"|"error", "detail": str}. Real integrations replace the
bodies; the contract stays."""


def _ok(detail):
    return {"status": "ok", "detail": detail}


def scale_out(incident):
    return _ok("auto-scaled order service instances +2 (mock)")


def reset_cache_pool(incident):
    return _ok("flushed cache and recycled connection pool (mock)")


def divert_to_backup(incident):
    return _ok("diverted traffic to backup order servers (mock)")


def restart_matching_engine(incident):
    return _ok("restarted trade matching engine (mock)")


def order_circuit_breaker(incident):
    return _ok("engaged order circuit breaker (mock)")


def exclude_and_restart_instance(incident):
    return _ok("excluded unhealthy instance from LB and restarted it (mock)")


def flush_gateway_cache(incident):
    return _ok("flushed API gateway cache (mock)")


def rollback_deployment(incident):
    return _ok("rolled back to previous deployment (mock)")


def force_db_reconnect(incident):
    return _ok("forced DB connection re-establishment (mock)")


ACTIONS = {
    fn.__name__: fn
    for fn in (
        scale_out,
        reset_cache_pool,
        divert_to_backup,
        restart_matching_engine,
        order_circuit_breaker,
        exclude_and_restart_instance,
        flush_gateway_cache,
        rollback_deployment,
        force_db_reconnect,
    )
}
