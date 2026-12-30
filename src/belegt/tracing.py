"""OpenTelemetry spans using the GenAI semantic conventions.

Without the SDK the API is a no-op, so tracing costs nothing unless it is switched on by
installing the "otel" extra and setting OTEL_EXPORTER_OTLP_ENDPOINT.
"""

import os

from opentelemetry import trace

tracer = trace.get_tracer("belegt")


def configure_from_env() -> bool:
    if not os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT"):
        return False
    try:
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
    except ImportError:
        return False
    provider = TracerProvider(resource=Resource.create({"service.name": "belegt"}))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(provider)
    return True
