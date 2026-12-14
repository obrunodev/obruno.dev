import json
import logging
import sys
from datetime import UTC, datetime

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

from app.config import Settings


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(UTC).isoformat(),
            "severity": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(getattr(logging, level.upper(), logging.INFO))


_TRACING_CONFIGURED = False


def configure_tracing(settings: Settings) -> trace.Tracer:
    global _TRACING_CONFIGURED
    if not _TRACING_CONFIGURED:
        resource = Resource.create({"service.name": settings.otel_service_name})
        provider = TracerProvider(resource=resource)
        if settings.enable_cloud_trace:
            try:
                from opentelemetry.exporter.cloud_trace import CloudTraceSpanExporter

                exporter = CloudTraceSpanExporter(project_id=settings.google_cloud_project)
                provider.add_span_processor(BatchSpanProcessor(exporter))
            except Exception:
                logging.getLogger(__name__).warning(
                    "Cloud Trace exporter unavailable; falling back to local TracerProvider."
                )
        trace.set_tracer_provider(provider)
        _TRACING_CONFIGURED = True
    return trace.get_tracer(settings.otel_service_name)
