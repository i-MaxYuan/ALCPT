"""Report error locations only. Never forward raw requests or local variables."""


def location_only(event, hint):
    errors = []
    for error in event.get("exception", {}).get("values", []):
        frames = error.get("stacktrace", {}).get("frames", [])
        errors.append(
            {
                "type": error.get("type"),
                "stacktrace": {
                    "frames": [
                        {
                            k: f[k]
                            for k in ("module", "function", "lineno", "in_app")
                            if k in f
                        }
                        for f in frames
                    ]
                },
            }
        )
    if not errors:
        return None
    clean = {
        k: event[k]
        for k in (
            "event_id",
            "timestamp",
            "platform",
            "level",
            "release",
            "environment",
        )
        if k in event
    }
    clean["exception"] = {"values": errors}
    return clean


def start_monitoring(dsn):
    import sentry_sdk
    from sentry_sdk.integrations.django import DjangoIntegration

    sentry_sdk.init(
        dsn=dsn,
        max_request_body_size="never",
        integrations=[DjangoIntegration()],
        before_send=location_only,
        traces_sample_rate=None,
    )
