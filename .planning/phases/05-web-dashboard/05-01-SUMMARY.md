---
phase: 05-web-dashboard
plan: 01
subsystem: web
tags: [flask, ros, dashboard, javascript, threading]
requires: []
provides: [web-dashboard, ros-bridge, monitoring]
affects: [firebot_web, mission_manager, fire_detector]
tech-stack:
  added: [Flask, JavaScript Canvas API, threading.Lock, queue.Queue]
  patterns: [Thread-safe bridge, Bounded queues, No-TF transforms]
key-files:
  created:
    - src/firebot_web/nodes/web_dashboard.py
    - src/firebot_web/static/index.html
    - src/firebot_web/static/dashboard.js
    - src/firebot_web/tests/conftest.py
    - src/firebot_web/tests/test_dashboard.py
    - src/firebot_web/tests/test_api.py
  modified:
    - src/firebot_web/CMakeLists.txt
    - src/firebot_web/package.xml
decisions:
  - "Thread-safe ROS-Flask bridge using threading.Lock() for concurrent access"
  - "Port auto-fallback 5000->5001 using socket.connect_ex() test"
  - "GET-only API safety - reject POST/PUT/DELETE with 405"
  - "AbortController for fetch cancellation on frontend"
  - "Bounded queue.Queue(maxsize=100) for pose trajectory history"
  - "Y-flip canvas transform to map robot frame to canvas frame"
metrics:
  duration: "45 minutes"
  completed_at: "2026-03-16T10:55:00Z"
  tests: 26
  tests_passed: 26
  files_created: 6
  lines_added: ~1800
---

# Phase 5 Plan 1: Flask Dashboard Server Summary

**Thread-safe ROS monitoring dashboard with read-only GET interface.**

## Overview

Implemented a Flask-based web dashboard for real-time FireBot monitoring. The system uses a thread-safe bridge pattern to share data between ROS subscriber callbacks (running in a separate thread) and Flask request handlers. All write operations are rejected for safety (WEB-06).

## Key Features

### WEB-01: Port Auto-Fallback
- Uses `socket.connect_ex()` to test port availability
- Falls back from 5000 to 5001 if primary port occupied
- Configurable port range (default: 5000-5010)

### WEB-02: Thread-Safe State Buffer
- `ThreadSafeStateBuffer` class with `threading.Lock()`
- Separate ROS thread runs independently from Flask
- Bounded `queue.Queue(maxsize=100)` for pose history
- Bounded `queue.Queue(maxsize=1000)` for latency statistics

### WEB-03: GET /api/status Endpoint
Returns JSON telemetry:
```json
{
  "pose": {"x": 1.5, "y": 2.5, "yaw": 0.78, "timestamp": 1000.0},
  "pose_history": [[x, y, yaw, timestamp], ...],
  "pose_age_ms": 45,
  "fire": {"detected": true, "confidence": 0.95, "inference_latency_ms": 12.5},
  "fire_age_ms": 32,
  "mission": {"state": "VISUAL_TRACKING", "progress": 0.5, "blind_distance": 0.25, "marker_visible": true},
  "mission_age_ms": 28,
  "server_time": 1000.5,
  "uptime_seconds": 500
}
```

### WEB-06: GET-Only Safety
All POST/PUT/DELETE requests return 405 Method Not Allowed:
```python
@app.route('/', defaults={'path': ''}, methods=['POST', 'PUT', 'DELETE'])
@app.route('/<path:path>', methods=['POST', 'PUT', 'DELETE'])
def reject_write_methods(path):
    return jsonify({'error': 'Write operations not allowed (safety policy)'}), 405
```

## Files Created

| File | Purpose | Lines |
|------|---------|-------|
| `src/firebot_web/nodes/web_dashboard.py` | Flask server with ROS bridge | 437 |
| `src/firebot_web/static/index.html` | 3-column SPA layout | 321 |
| `src/firebot_web/static/dashboard.js` | Polling and Canvas rendering | 448 |
| `src/firebot_web/tests/conftest.py` | Test fixtures and ROS mocks | 86 |
| `src/firebot_web/tests/test_dashboard.py` | Unit tests for core functionality | 268 |
| `src/firebot_web/tests/test_api.py` | API endpoint integration tests | 198 |

## Architecture

```
┌─────────────────┐     ┌─────────────────────┐     ┌─────────────────┐
│   ROS Thread    │     │  ThreadSafeState    │     │  Flask Server   │
│                 │     │      Buffer         │     │                 │
│  odom_callback  │────▶│  (threading.Lock)   │◀────│  /api/status    │
│  fire_callback  │────▶│                     │     │  /api/health    │
│  mission_callback│────▶│  Bounded Queues:    │     │  GET-only       │
└─────────────────┘     │  - pose_history     │     └─────────────────┘
                        │  - latency_history  │              │
                        └─────────────────────┘              │
                                       │                     │
                                       ▼                     ▼
                        ┌─────────────────────┐     ┌─────────────────┐
                        │  Browser Dashboard  │◀────│  5-10 Hz Poll   │
                        │  (Canvas + HTML)    │     │  AbortController│
                        └─────────────────────┘     └─────────────────┘
```

## Canvas Coordinate Transform

Robot frame (x forward, y left) to Canvas frame (x right, y down):
```javascript
ctx.translate(centerX, centerY);
ctx.scale(scale, -scale);  // Flip Y for robot frame
```

## Test Results

**26 tests passing (100%)**

| Test File | Tests | Coverage |
|-----------|-------|----------|
| test_dashboard.py | 15 | Port fallback, thread safety, GET-only safety |
| test_api.py | 11 | Endpoint structure, data types, error handling |

### Key Tests
- `test_port_fallback`: Verifies 5000->5001 fallback when port occupied
- `test_thread_safe_buffer_concurrent_access`: 4 threads (2 readers, 2 writers) with no errors
- `test_reject_post/put/delete`: All write methods return 405
- `test_status_endpoint_structure`: Correct JSON schema

## Requirements Compliance

| Requirement | Status | Evidence |
|-------------|--------|----------|
| WEB-01 | PASSED | `find_available_port()` with socket.connect_ex() |
| WEB-02 | PASSED | `ThreadSafeStateBuffer` with threading.Lock() |
| WEB-03 | PASSED | `/api/status` endpoint with JSON telemetry |
| WEB-04 | PASSED | Canvas pose visualization with trajectory |
| WEB-06 | PASSED | POST/PUT/DELETE return 405 |

## Integration Notes

### Startup
```bash
rosrun firebot_web web_dashboard.py
# Dashboard available at http://localhost:5000 or http://localhost:5001
```

### Subscribed Topics
- `/firebot/odom_corrected` (nav_msgs/Odometry)
- `/firebot/detection_result` (firebot_msgs/FireResult)
- `/firebot/mission_status` (firebot_navigation/MissionState)

### API Endpoints
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Dashboard HTML |
| `/api/status` | GET | Full telemetry JSON |
| `/api/latency_stats` | GET | Inference latency statistics |
| `/api/health` | GET | Health check |
| `/*` | POST/PUT/DELETE | 405 Method Not Allowed |

## Design Decisions

1. **Thread-safe bridge over rosbridge_suite**: Direct ROS integration in Python thread avoids WebSocket complexity and maintains No-TF architecture compliance.

2. **Polling over WebSocket**: Simpler implementation, easier debugging, natural rate limiting via debouncing (50ms minimum interval).

3. **Bounded queues prevent memory leaks**: Fixed-size queues drop oldest data automatically - critical for long-running missions.

4. **GET-only for safety**: Read-only dashboard eliminates risk of remote control accidents. All control remains in mission_manager.

## Self-Check

- [x] All files created and committed
- [x] 26 tests passing
- [x] Python 3.8 shebang in web_dashboard.py
- [x] No tf2_ros imports (verified via grep)
- [x] Port auto-fallback implemented
- [x] Thread-safe state access verified
- [x] GET-only safety enforced (405 on write methods)

## Deviations from Plan

None - plan executed exactly as written.
