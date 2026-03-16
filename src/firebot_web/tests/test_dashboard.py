#!/usr/bin/env python3.8
"""
Unit tests for dashboard core functionality.

Tests:
- WEB-01: Port auto-fallback
- WEB-02: Thread-safe state buffer
- WEB-06: GET-only safety (POST/PUT/DELETE rejected)
"""

import pytest
import threading
import time
import socket
import math
from contextlib import closing
from unittest.mock import MagicMock


def test_port_available(mock_ros_modules):
    """WEB-01: Test port availability detection finds an available port."""
    from firebot_web.nodes.web_dashboard import find_available_port

    # Should find first available port in range
    port = find_available_port(15000, 15010)
    assert 15000 <= port <= 15010, f"Port {port} out of expected range"

    # Verify port is actually available
    with closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as s:
        result = s.connect_ex(('127.0.0.1', port))
        assert result != 0, f"Port {port} should be available but is in use"


def test_port_fallback(mock_ros_modules):
    """WEB-01: Test auto-fallback when port 5000 is occupied."""
    from firebot_web.nodes.web_dashboard import find_available_port

    # Bind to a specific port to simulate occupancy
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    test_port = 15200
    try:
        sock.bind(('127.0.0.1', test_port))
        sock.listen(1)

        # Should return next available port
        port = find_available_port(test_port, test_port + 5)
        assert port > test_port, f"Expected port > {test_port}, got {port}"
        assert port <= test_port + 5, f"Expected port <= {test_port + 5}, got {port}"
    finally:
        sock.close()


def test_port_range_exhausted(mock_ros_modules):
    """WEB-01: Test error when no ports available."""
    from firebot_web.nodes.web_dashboard import find_available_port

    # Bind multiple ports
    sockets = []
    base_port = 15300
    try:
        for i in range(3):
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(('127.0.0.1', base_port + i))
            sock.listen(1)
            sockets.append(sock)

        # Should raise RuntimeError when all ports occupied
        with pytest.raises(RuntimeError) as exc_info:
            find_available_port(base_port, base_port + 2)

        assert "No available ports" in str(exc_info.value)
    finally:
        for sock in sockets:
            sock.close()


def test_thread_safe_buffer_basic(mock_ros_modules, state_buffer):
    """WEB-02: Test basic state buffer operations."""
    # Update pose
    state_buffer.update_pose(1.0, 2.0, 0.5, 1000.0)

    # Get state
    state = state_buffer.get_current_state()

    assert state['pose']['x'] == 1.0
    assert state['pose']['y'] == 2.0
    assert state['pose']['yaw'] == 0.5
    assert state['pose']['timestamp'] == 1000.0


def test_thread_safe_buffer_concurrent_access(mock_ros_modules, state_buffer):
    """WEB-02: Test thread-safe state updates with concurrent reads/writes."""
    errors = []
    num_iterations = 50

    def writer(thread_id):
        """Write pose updates."""
        try:
            for i in range(num_iterations):
                state_buffer.update_pose(
                    float(thread_id * 100 + i),
                    float(i),
                    float(i) * 0.1,
                    time.time()
                )
                time.sleep(0.001)  # Small delay to allow interleaving
        except Exception as e:
            errors.append(f"Writer {thread_id} error: {e}")

    def reader(thread_id):
        """Read state repeatedly."""
        try:
            for _ in range(num_iterations):
                state = state_buffer.get_current_state()
                assert 'pose' in state, f"Reader {thread_id}: Missing pose in state"
                assert 'fire' in state, f"Reader {thread_id}: Missing fire in state"
                assert 'mission' in state, f"Reader {thread_id}: Missing mission in state"
                time.sleep(0.001)
        except Exception as e:
            errors.append(f"Reader {thread_id} error: {e}")

    # Create multiple writer and reader threads
    threads = []
    for i in range(2):
        threads.append(threading.Thread(target=writer, args=(i,)))
        threads.append(threading.Thread(target=reader, args=(i,)))

    # Start all threads
    for t in threads:
        t.start()

    # Wait for completion
    for t in threads:
        t.join(timeout=10.0)

    assert len(errors) == 0, f"Thread errors occurred: {errors}"


def test_buffer_history_bounded(mock_ros_modules, state_buffer):
    """WEB-02: Test history queue doesn't grow beyond max_history."""
    # Add more items than capacity (max_history=10 in fixture)
    for i in range(20):
        state_buffer.update_pose(float(i), 0.0, 0.0, float(i))

    state = state_buffer.get_current_state()
    history = state['pose_history']

    assert len(history) <= 10, f"History exceeded max capacity: {len(history)}"


def test_buffer_fire_update(mock_ros_modules, state_buffer):
    """WEB-02: Test fire detection state updates."""
    state_buffer.update_fire(True, 0.85, 15.5, 1000.0)

    state = state_buffer.get_current_state()

    assert state['fire']['detected'] is True
    assert state['fire']['confidence'] == 0.85
    assert state['fire']['inference_latency_ms'] == 15.5


def test_buffer_mission_update(mock_ros_modules, state_buffer):
    """WEB-02: Test mission state updates."""
    state_buffer.update_mission(
        state="VISUAL_TRACKING",
        progress=0.75,
        blind_distance=0.5,
        marker_visible=True,
        marker_distance=2.5,
        timestamp=1000.0
    )

    state = state_buffer.get_current_state()

    assert state['mission']['state'] == "VISUAL_TRACKING"
    assert state['mission']['progress'] == 0.75
    assert state['mission']['blind_distance'] == 0.5
    assert state['mission']['marker_visible'] is True
    assert state['mission']['marker_distance'] == 2.5


def test_buffer_latency_history(mock_ros_modules, state_buffer):
    """WEB-02: Test inference latency history tracking."""
    # Add latencies
    for i in range(5):
        state_buffer.update_fire(False, 0.0, float(10 + i), 1000.0 + i)

    stats = state_buffer.get_latency_stats()

    assert stats['count'] == 5
    assert stats['min'] == 10.0
    assert stats['max'] == 14.0


def test_reject_post(mock_ros_modules, mock_flask_client):
    """WEB-06: Test POST requests are rejected with 405."""
    client = mock_flask_client

    response = client.post('/api/status')
    assert response.status_code == 405, f"Expected 405, got {response.status_code}"

    data = response.get_json()
    assert 'error' in data
    assert 'safety' in data.get('error', '').lower() or 'not allowed' in data.get('error', '').lower()


def test_reject_put(mock_ros_modules, mock_flask_client):
    """WEB-06: Test PUT requests are rejected with 405."""
    client = mock_flask_client

    response = client.put('/api/status')
    assert response.status_code == 405, f"Expected 405, got {response.status_code}"


def test_reject_delete(mock_ros_modules, mock_flask_client):
    """WEB-06: Test DELETE requests are rejected with 405."""
    client = mock_flask_client

    response = client.delete('/api/status')
    assert response.status_code == 405, f"Expected 405, got {response.status_code}"


def test_reject_write_on_root(mock_ros_modules, mock_flask_client):
    """WEB-06: Test write methods rejected on root path."""
    client = mock_flask_client

    for method in ['post', 'put', 'delete']:
        response = getattr(client, method)('/')
        assert response.status_code == 405, f"{method.upper()} should return 405, got {response.status_code}"


def test_quaternion_to_yaw(mock_ros_modules):
    """Test quaternion to yaw conversion (No-TF)."""
    from firebot_web.nodes.web_dashboard import quaternion_to_yaw

    # Create mock quaternion (45 degrees rotation around Z)
    import math
    angle = math.pi / 4  # 45 degrees
    mock_q = MagicMock()
    mock_q.x = 0.0
    mock_q.y = 0.0
    mock_q.z = math.sin(angle / 2)
    mock_q.w = math.cos(angle / 2)

    yaw = quaternion_to_yaw(mock_q)
    assert abs(yaw - angle) < 0.001, f"Expected {angle}, got {yaw}"


# Need MagicMock import at module level for test
def test_data_age_calculation(mock_ros_modules, state_buffer):
    """Test data age is calculated correctly in milliseconds."""
    import time

    # Set up mock time
    current_time = 1000.0
    mock_ros_modules.Time.now.return_value.to_sec.return_value = current_time

    # Update with old timestamp
    old_timestamp = current_time - 0.5  # 500ms ago
    state_buffer.update_pose(1.0, 2.0, 0.0, old_timestamp)

    state = state_buffer.get_current_state()

    # Age should be approximately 500ms
    assert abs(state['pose_age_ms'] - 500.0) < 1.0, f"Expected ~500ms, got {state['pose_age_ms']}"
