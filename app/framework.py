"""App factory without automatic request instrumentation for private bill inputs."""
from fastapi import FastAPI


def create_app(*, title: str) -> FastAPI:
    return FastAPI(
        title=title,
        telemetry={"tracing": False, "metrics": False, "logs": False, "auto_configure": False},
    )
