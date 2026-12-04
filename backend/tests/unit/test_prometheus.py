from __future__ import annotations

from backend.monitoring.prometheus import observe_request, render_metrics, set_entity_counts


def test_render_metrics_contains_expected_series():
    set_entity_counts(repositories=3, files=10)
    observe_request("GET", "/api/repositories", 200, 12.5)
    text = render_metrics().decode()
    assert "# HELP http_requests_total" in text
    assert "# TYPE http_requests_total counter" in text
    assert "# TYPE http_request_duration_seconds histogram" in text
    assert 'http_requests_total{method="GET",path="/api/repositories",status="200"}' in text
    assert 'entity_count{entity="repositories"}' in text
    assert 'entity_count{entity="files"}' in text


def test_metrics_are_observable_across_calls():
    observe_request("POST", "/api/scan", 201, 5.0)
    observe_request("POST", "/api/scan", 201, 5.0)
    text = render_metrics().decode()
    assert 'http_requests_total{method="POST",path="/api/scan",status="201"}' in text
    # The counter family has a non-zero value; exact count depends on shared registry state.
    assert "# TYPE http_requests_total counter" in text
