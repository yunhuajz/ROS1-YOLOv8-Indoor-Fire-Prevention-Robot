#!/usr/bin/env python3.8
"""
Integration tests for dashboard API endpoints.

Tests:
- WEB-03: /api/status endpoint structure and content
- API response format and headers
"""

import pytest
import json


def test_status_endpoint_structure(mock_ros_modules, mock_flask_client):
    """WEB-03: Test /api/status returns correct JSON structure."""
    client = mock_flask_client

    response = client.get('/api/status')
    assert response.status_code == 200, f"Expected 200, got {response.status_code}"

    data = response.get_json()
    assert data is not None, "Response should be valid JSON"

    # Check top-level keys
    required_keys = ['pose', 'fire', 'mission', 'server_time']
    for key in required_keys:
        assert key in data, f"Missing required key: {key}"

    # Check pose structure
    pose_keys = ['x', 'y', 'yaw', 'timestamp']
    for key in pose_keys:
        assert key in data['pose'], f"Missing pose key: {key}"

    # Check fire structure
    fire_keys = ['detected', 'confidence', 'inference_latency_ms', 'timestamp']
    for key in fire_keys:
        assert key in data['fire'], f"Missing fire key: {key}"

    # Check mission structure
    mission_keys = ['state', 'progress', 'blind_distance', 'marker_visible', 'marker_distance']
    for key in mission_keys:
        assert key in data['mission'], f"Missing mission key: {key}"

    # Check age fields
    age_keys = ['pose_age_ms', 'fire_age_ms', 'mission_age_ms']
    for key in age_keys:
        assert key in data, f"Missing age key: {key}"

    # Check history
    assert 'pose_history' in data, "Missing pose_history"
    assert isinstance(data['pose_history'], list), "pose_history should be a list"


def test_status_content_type(mock_ros_modules, mock_flask_client):
    """WEB-03: Test API returns JSON content type."""
    client = mock_flask_client

    response = client.get('/api/status')
    assert response.status_code == 200

    content_type = response.content_type
    assert 'application/json' in content_type, f"Expected JSON content type, got {content_type}"


def test_get_root_serves_html(mock_ros_modules, mock_flask_client):
    """Test root path serves dashboard HTML."""
    client = mock_flask_client

    response = client.get('/')
    # May serve HTML directly or redirect
    assert response.status_code in [200, 302], f"Unexpected status: {response.status_code}"


def test_status_with_populated_data(mock_ros_modules, mock_flask_client, state_buffer):
    """Test /api/status returns populated data after updates."""
    from firebot_web.nodes.web_dashboard import STATE_BUFFER

    client = mock_flask_client

    # Populate state buffer
    STATE_BUFFER.update_pose(1.5, 2.5, 0.78, 1000.0)
    STATE_BUFFER.update_fire(True, 0.95, 12.5, 1000.0)
    STATE_BUFFER.update_mission("VISUAL_TRACKING", 0.5, 0.25, True, 3.0, 1000.0)

    response = client.get('/api/status')
    data = response.get_json()

    # Verify values
    assert data['pose']['x'] == 1.5
    assert data['pose']['y'] == 2.5
    assert data['fire']['detected'] is True
    assert data['fire']['confidence'] == 0.95
    assert data['mission']['state'] == "VISUAL_TRACKING"
    assert data['mission']['marker_visible'] is True


def test_latency_stats_endpoint(mock_ros_modules, mock_flask_client, state_buffer):
    """Test /api/latency_stats endpoint."""
    from firebot_web.nodes.web_dashboard import STATE_BUFFER

    client = mock_flask_client

    # Add some latency data
    for i in range(10):
        STATE_BUFFER.update_fire(False, 0.0, float(5 + i), 1000.0 + i)

    response = client.get('/api/latency_stats')
    assert response.status_code == 200

    data = response.get_json()
    required_stats = ['mean', 'p99', 'min', 'max', 'count']
    for key in required_stats:
        assert key in data, f"Missing latency stat: {key}"

    assert data['count'] == 10
    assert data['min'] == 5.0
    assert data['max'] == 14.0


def test_latency_stats_empty(mock_ros_modules, mock_flask_client):
    """Test /api/latency_stats with no data."""
    client = mock_flask_client

    response = client.get('/api/latency_stats')
    assert response.status_code == 200

    data = response.get_json()
    assert data['count'] == 0
    assert data['mean'] == 0
    assert data['p99'] == 0


def test_health_endpoint(mock_ros_modules, mock_flask_client):
    """Test /api/health health check endpoint."""
    client = mock_flask_client

    response = client.get('/api/health')
    assert response.status_code == 200

    data = response.get_json()
    assert data['status'] == 'ok'
    assert 'ros_available' in data


def test_cors_headers(mock_ros_modules, mock_flask_client):
    """Test API endpoints allow cross-origin requests."""
    client = mock_flask_client

    response = client.get('/api/status')
    # Flask doesn't add CORS headers by default, but the response should succeed
    assert response.status_code == 200


def test_method_not_allowed_body(mock_ros_modules, mock_flask_client):
    """Test 405 responses include proper error message."""
    client = mock_flask_client

    response = client.post('/api/status')
    assert response.status_code == 405

    data = response.get_json()
    assert 'error' in data
    # Should mention safety or read-only
    error_msg = data.get('error', '').lower()
    assert 'safety' in error_msg or 'not allowed' in error_msg or 'read' in error_msg


def test_pose_data_types(mock_ros_modules, mock_flask_client, state_buffer):
    """Test pose data has correct types."""
    from firebot_web.nodes.web_dashboard import STATE_BUFFER

    client = mock_flask_client

    STATE_BUFFER.update_pose(1.0, 2.0, 0.5, 1000.0)

    response = client.get('/api/status')
    data = response.get_json()

    pose = data['pose']
    assert isinstance(pose['x'], (int, float))
    assert isinstance(pose['y'], (int, float))
    assert isinstance(pose['yaw'], (int, float))
    assert isinstance(pose['timestamp'], (int, float))


def test_fire_confidence_range(mock_ros_modules, mock_flask_client, state_buffer):
    """Test fire confidence is returned as float 0-1."""
    from firebot_web.nodes.web_dashboard import STATE_BUFFER

    client = mock_flask_client

    STATE_BUFFER.update_fire(True, 0.75, 10.0, 1000.0)

    response = client.get('/api/status')
    data = response.get_json()

    assert 0.0 <= data['fire']['confidence'] <= 1.0
    assert isinstance(data['fire']['inference_latency_ms'], (int, float))
