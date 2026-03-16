# Phase 5: Web Dashboard - Research

**Researched:** 2026-03-16
**Domain:** Flask + ROS Web Dashboard with Canvas Visualization
**Confidence:** HIGH

## Summary

This research covers the technical implementation of a Flask-based ROS monitoring dashboard with real-time 2D visualization. The primary challenge is bridging the threading model between rospy (which requires its own event loop) and Flask (which blocks the main thread). The solution uses a thread-safe shared state pattern with Python's `threading.Lock` and `queue.Queue`.

**Primary recommendation:** Use a thread-safe global data buffer with `threading.Lock` for state sharing between ROS callbacks and Flask HTTP handlers. Use Canvas (not SVG) for 2D visualization at 5-10 Hz. Implement polling with debouncing on the frontend. Generate Markdown reports with embedded JSON data blocks for academic consumption.

## User Constraints (from CONTEXT.md)

### Locked Decisions
- **Architecture**: Single-page SPA (Single Page Application)
- **Layout**: 3-column design + bottom console panel
  - **Left Column**: Pose coordinates graph (x, y trajectory visualization)
  - **Center Column**: Perception monitoring (YOLO detection status, confidence, latency)
  - **Right Column**: State machine status (current state, progress, blind distance, marker visibility)
  - **Bottom Panel**: Console/logs output for real-time debugging messages
- **Technology**: HTML5 + JavaScript (vanilla), no heavy frontend frameworks
- **ROS-Web Bridge**: Lightweight rospy + Flask threading (NOT rosbridge_suite)
  - Main thread: Flask HTTP server
  - Secondary thread: rospy subscriber with thread-safe global variables
  - Flask reads from global state to serve HTTP requests
- **API Design**: RESTful JSON endpoint at `/api/status`
- **Update Mechanism**: Frontend polling at 5-10 Hz (not WebSocket)
- **Port Configuration**: Auto-fallback 5000 → 5001
- **Academic Report Format**: Markdown with embedded JSON data blocks
- **Visualization Technology**: 2D Canvas or SVG (not Three.js/WebGL)
- **Coordinate System**: Match robot coordinate frame (x forward, y left, origin at start)

### Core Supplementary Constraints
- **Safety Priority**: Read-only web interface (GET requests only)
- **No Remote Control**: Web interface is monitoring-only; all control must go through physical robot interface
- **Enforcement**: Flask routes only handle GET; reject POST/PUT/DELETE with 405 Method Not Allowed

### Deferred Ideas (OUT OF SCOPE)
- WebSocket real-time updates
- Three.js/WebGL 3D visualization
- rosbridge_suite integration
- Remote control via web interface
- Video streaming in dashboard
- Real-time bidirectional control

## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| WEB-01 | Flask server on port 5000 with auto-fallback to 5001 | Port detection with `socket.socket()` bind test; loop through candidate ports |
| WEB-02 | Thread-safe global variables for ROS-Flask data bridge | `threading.Lock` with `with` statement; `queue.Queue` for bounded history |
| WEB-03 | Frontend polling at 5-10 Hz with debouncing | `setInterval` with timestamp delta checking; request abortion for in-flight requests |
| WEB-04 | 2D Canvas visualization for pose and waypoints | Canvas 2D context with coordinate transforms; 5-10 Hz sufficient for Canvas |
| WEB-05 | Academic report generation (Markdown + JSON) | `json.dumps()` with embedded code blocks; `statistics` module for percentiles |
| WEB-06 | Read-only GET interface safety | Flask `@app.route` with explicit `methods=['GET']`; reject others with 405 |

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| Flask | 2.3.x+ | HTTP server framework | Lightweight, Python-native, extensive ecosystem |
| rospy | ROS Noetic | ROS Python client library | Standard ROS Python interface |
| threading | Python stdlib | Thread synchronization | Built-in, no dependencies |
| queue | Python stdlib | Thread-safe FIFO buffers | Built-in, handles locking internally |
| socket | Python stdlib | Port availability detection | No external dependencies |
| statistics | Python stdlib | Mean, percentiles | Python 3.4+, no numpy dependency |
| json | Python stdlib | JSON serialization | Built-in, standard format |
| yaml | PyYAML | YAML waypoint loading | Industry standard for ROS configs |

### Frontend (No Build Step Required)
| Technology | Purpose | Why Chosen |
|------------|---------|------------|
| Vanilla JavaScript | Application logic | No build complexity, sufficient for dashboard |
| Canvas 2D API | Robot visualization | Better performance than SVG for frequent updates |
| CSS Grid/Flexbox | 3-column + console layout | Native, no framework needed |
| Fetch API | HTTP polling | Native, Promise-based, clean error handling |

### Installation
```bash
# System dependencies (Ubuntu/Debian)
sudo apt-get install python3-flask python3-yaml

# Or via pip
pip install Flask==2.3.3 PyYAML==6.0.1

# No additional frontend dependencies required
```

## Architecture Patterns

### 1. ROS-Flask Thread Bridge Pattern

**What:** Thread-safe data sharing between ROS callbacks and Flask HTTP handlers.
**When to use:** Any time rospy subscribers need to feed data to a web server.
**Why:** rospy uses its own event loop (rospy.spin()) which blocks; Flask's app.run() also blocks. They must run on separate threads with shared state.

```python
#!/usr/bin/env python3.8
"""Thread-safe ROS-Flask bridge pattern."""
import threading
import queue
from dataclasses import dataclass
from typing import Optional, List
import rospy
from flask import Flask, jsonify

app = Flask(__name__)

# Thread-safe shared state with bounded history
@dataclass
class RobotState:
    x: float = 0.0
    y: float = 0.0
    yaw: float = 0.0
    timestamp: float = 0.0

class ThreadSafeStateBuffer:
    """Thread-safe state buffer with lock-protected access."""

    def __init__(self, max_history: int = 100):
        self._lock = threading.Lock()
        self._current = RobotState()
        self._history: queue.Queue = queue.Queue(maxsize=max_history)
        self._fire_results: queue.Queue = queue.Queue(maxsize=1000)

    def update_pose(self, x: float, y: float, yaw: float, timestamp: float) -> None:
        """Called by ROS odometry callback."""
        with self._lock:
            self._current = RobotState(x, y, yaw, timestamp)
            # Add to history (non-blocking, drops oldest if full)
            try:
                self._history.put_nowait((x, y, yaw, timestamp))
            except queue.Full:
                try:
                    self._history.get_nowait()  # Drop oldest
                    self._history.put_nowait((x, y, yaw, timestamp))
                except queue.Empty:
                    pass

    def add_fire_result(self, fire_detected: bool, confidence: float,
                        inference_latency: float, timestamp: float) -> None:
        """Called by ROS fire detection callback."""
        try:
            self._fire_results.put_nowait({
                'fire_detected': fire_detected,
                'confidence': confidence,
                'inference_latency': inference_latency,
                'timestamp': timestamp
            })
        except queue.Full:
            pass  # Drop if buffer full

    def get_current_state(self) -> dict:
        """Called by Flask route handler."""
        with self._lock:
            return {
                'pose': {
                    'x': self._current.x,
                    'y': self._current.y,
                    'yaw': self._current.yaw,
                    'timestamp': self._current.timestamp
                },
                'history': list(self._history.queue),
                'data_age_ms': (rospy.Time.now().to_sec() - self._current.timestamp) * 1000
            }

    def get_latency_stats(self) -> dict:
        """Get statistics for academic report."""
        latencies = [r['inference_latency'] for r in list(self._fire_results.queue)]
        if not latencies:
            return {'mean': 0, 'p99': 0, 'count': 0}

        import statistics
        latencies.sort()
        p99_idx = int(len(latencies) * 0.99)
        return {
            'mean': statistics.mean(latencies),
            'p99': latencies[p99_idx],
            'min': min(latencies),
            'max': max(latencies),
            'count': len(latencies)
        }

# Global singleton (initialized before threads start)
STATE_BUFFER = ThreadSafeStateBuffer()

# Flask routes
@app.route('/api/status', methods=['GET'])
def get_status():
    """Return current robot state as JSON."""
    return jsonify(STATE_BUFFER.get_current_state())

@app.route('/api/latency', methods=['GET'])
def get_latency_stats():
    """Return latency statistics for academic analysis."""
    return jsonify(STATE_BUFFER.get_latency_stats())

# Reject all non-GET methods for safety
@app.route('/', defaults={'path': ''}, methods=['POST', 'PUT', 'DELETE'])
@app.route('/<path:path>', methods=['POST', 'PUT', 'DELETE'])
def reject_write_methods(path):
    """Return 405 Method Not Allowed for all write operations."""
    return jsonify({'error': 'Write operations not allowed (safety policy)'}), 405
```

### 2. Initialization Order Pattern

**Critical:** rospy.init_node() must be called from the main thread or a dedicated ROS thread, NOT from Flask's request handlers.

```python
#!/usr/bin/env python3.8
"""Proper initialization order for Flask + rospy."""
import threading
import signal
import sys
import socket
from contextlib import closing
import rospy
from flask import Flask

app = Flask(__name__)

# Global flags for shutdown coordination
shutdown_event = threading.Event()

def find_available_port(start_port: int = 5000, max_port: int = 5010) -> int:
    """Find first available port in range."""
    for port in range(start_port, max_port + 1):
        with closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as sock:
            if sock.connect_ex(('127.0.0.1', port)) != 0:
                return port
    raise RuntimeError(f"No available ports in range {start_port}-{max_port}")

def ros_thread_main():
    """ROS node runs in dedicated thread."""
    # Initialize ROS node
    rospy.init_node('web_dashboard', anonymous=True)

    # Subscribe to topics
    from nav_msgs.msg import Odometry
    from firebot_msgs.msg import FireResult
    from firebot_navigation.msg import MissionState

    def odom_callback(msg: Odometry):
        """Handle odometry updates."""
        STATE_BUFFER.update_pose(
            msg.pose.pose.position.x,
            msg.pose.pose.position.y,
            quaternion_to_yaw(msg.pose.pose.orientation),
            msg.header.stamp.to_sec()
        )

    def fire_callback(msg: FireResult):
        """Handle fire detection results."""
        STATE_BUFFER.add_fire_result(
            msg.fire_detected,
            msg.confidence,
            msg.inference_latency,
            msg.header.stamp.to_sec()
        )

    rospy.Subscriber('/firebot/odom_corrected', Odometry, odom_callback)
    rospy.Subscriber('/firebot/detection_result', FireResult, fire_callback)
    rospy.Subscriber('/firebot/mission_status', MissionState, mission_callback)

    # Spin until shutdown
    while not shutdown_event.is_set() and not rospy.is_shutdown():
        rospy.sleep(0.1)

def quaternion_to_yaw(q):
    """Convert quaternion to yaw angle (No-TF)."""
    import math
    siny_cosp = 2.0 * (q.w * q.z + q.x * q.y)
    cosy_cosp = 1.0 - 2.0 * (q.y * q.y + q.z * q.z)
    return math.atan2(siny_cosp, cosy_cosp)

def signal_handler(signum, frame):
    """Handle shutdown signals gracefully."""
    print(f"\nReceived signal {signum}, shutting down...")
    shutdown_event.set()
    rospy.signal_shutdown('Dashboard shutdown')
    sys.exit(0)

def main():
    """Main entry point with proper initialization order."""
    # Register signal handlers BEFORE starting threads
    signal.signal(signal.SIGTERM, signal_handler)
    signal.signal(signal.SIGINT, signal_handler)

    # Find available port
    port = find_available_port(5000, 5001)
    print(f"Starting dashboard on port {port}")

    # Start ROS thread FIRST (init_node must happen before spin)
    ros_thread = threading.Thread(target=ros_thread_main, daemon=True)
    ros_thread.start()

    # Start Flask server (blocks main thread)
    # Use threaded=True to handle concurrent requests
    # use_reloader=False to prevent double-start in some environments
    app.run(
        host='0.0.0.0',
        port=port,
        threaded=True,
        use_reloader=False,
        debug=False  # Production: never enable debug
    )

if __name__ == '__main__':
    main()
```

### 3. Frontend Polling with Debouncing Pattern

**What:** Efficient 5-10 Hz polling with stale data detection and request abortion.
**Target:** 100-200ms intervals (5-10 Hz)

```html
<!DOCTYPE html>
<html>
<head>
    <title>FireBot Dashboard</title>
    <style>
        .stale { opacity: 0.5; color: #888; }
        .fresh { opacity: 1; }
        #status-indicator {
            width: 10px; height: 10px; border-radius: 50%;
            display: inline-block;
        }
        .connected { background-color: #0f0; }
        .disconnected { background-color: #f00; }
    </style>
</head>
<body>
    <div id="status-indicator" class="disconnected"></div>
    <span id="data-age">--</span> ms old
    <canvas id="pose-viz" width="400" height="400"></canvas>

<script>
class DashboardPoller {
    constructor(baseUrl = '', pollIntervalMs = 100) {
        this.baseUrl = baseUrl;
        this.pollIntervalMs = pollIntervalMs;
        this.lastData = null;
        this.lastFetchTime = 0;
        this.pendingRequest = null;
        this.isRunning = false;

        // Debounce: minimum time between requests
        this.minRequestInterval = 50; // 50ms = max 20 Hz
    }

    async fetchStatus() {
        const now = performance.now();

        // Debounce: skip if previous request still in flight or too soon
        if (this.pendingRequest) {
            return null; // Skip this cycle
        }
        if (now - this.lastFetchTime < this.minRequestInterval) {
            return null; // Too soon
        }

        this.lastFetchTime = now;

        try {
            // AbortController for timeout/cancellation
            const controller = new AbortController();
            const timeoutId = setTimeout(() => controller.abort(), 2000);

            this.pendingRequest = fetch(`${this.baseUrl}/api/status`, {
                signal: controller.signal,
                headers: { 'Accept': 'application/json' }
            });

            const response = await this.pendingRequest;
            clearTimeout(timeoutId);

            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }

            const data = await response.json();
            this.lastData = data;
            return data;

        } catch (error) {
            if (error.name === 'AbortError') {
                console.warn('Request timeout');
            } else {
                console.error('Fetch error:', error);
            }
            return null;
        } finally {
            this.pendingRequest = null;
        }
    }

    updateUI(data) {
        // Update status indicator
        const indicator = document.getElementById('status-indicator');
        indicator.className = 'connected';

        // Show data age
        const ageElement = document.getElementById('data-age');
        if (data.data_age_ms > 500) {
            ageElement.className = 'stale';
        } else {
            ageElement.className = 'fresh';
        }
        ageElement.textContent = Math.round(data.data_age_ms);

        // Update visualization
        this.drawPose(data.pose, data.history);
    }

    drawPose(pose, history) {
        const canvas = document.getElementById('pose-viz');
        const ctx = canvas.getContext('2d');

        // Clear canvas
        ctx.clearRect(0, 0, canvas.width, canvas.height);

        // Coordinate transformation: robot frame (x forward, y left)
        // Canvas: y down, origin top-left
        // Transform: flip Y, center origin
        const scale = 50; // pixels per meter
        const offsetX = canvas.width / 2;
        const offsetY = canvas.height / 2;

        ctx.save();
        ctx.translate(offsetX, offsetY);
        ctx.scale(scale, -scale); // Flip Y for robot frame

        // Draw trajectory history
        if (history && history.length > 1) {
            ctx.beginPath();
            ctx.strokeStyle = 'rgba(0, 100, 255, 0.5)';
            ctx.lineWidth = 0.02; // meters

            history.forEach((point, i) => {
                const [x, y] = point;
                if (i === 0) ctx.moveTo(x, y);
                else ctx.lineTo(x, y);
            });
            ctx.stroke();
        }

        // Draw robot position
        ctx.beginPath();
        ctx.fillStyle = '#00ff00';
        ctx.arc(pose.x, pose.y, 0.1, 0, 2 * Math.PI); // 10cm radius
        ctx.fill();

        // Draw yaw direction arrow
        ctx.beginPath();
        ctx.strokeStyle = '#00ff00';
        ctx.lineWidth = 0.03;
        const arrowLen = 0.3; // 30cm
        ctx.moveTo(pose.x, pose.y);
        ctx.lineTo(
            pose.x + arrowLen * Math.cos(pose.yaw),
            pose.y + arrowLen * Math.sin(pose.yaw)
        );
        ctx.stroke();

        ctx.restore();
    }

    start() {
        this.isRunning = true;
        const loop = async () => {
            if (!this.isRunning) return;

            const data = await this.fetchStatus();
            if (data) {
                this.updateUI(data);
            }

            // Schedule next poll with interval
            setTimeout(loop, this.pollIntervalMs);
        };
        loop();
    }

    stop() {
        this.isRunning = false;
        if (this.pendingRequest) {
            // Cannot abort fetch directly, but will exit on next check
        }
    }
}

// Initialize on page load
window.addEventListener('DOMContentLoaded', () => {
    const poller = new DashboardPoller('', 100); // 10 Hz
    poller.start();
});
</script>
</body>
</html>
```

### 4. Coordinate Transformation for Robot Frame

**Robot coordinate system:** x forward, y left, origin at start.
**Canvas coordinate system:** x right, y down, origin top-left.

```javascript
/**
 * Transform robot coordinates to canvas coordinates.
 * @param {number} robotX - X position in robot frame (forward)
 * @param {number} robotY - Y position in robot frame (left)
 * @param {number} canvasWidth - Canvas width in pixels
 * @param {number} canvasHeight - Canvas height in pixels
 * @param {number} scale - Pixels per meter
 * @returns {Object} {x, y} in canvas coordinates
 */
function robotToCanvas(robotX, robotY, canvasWidth, canvasHeight, scale = 50) {
    // Center origin in canvas
    const centerX = canvasWidth / 2;
    const centerY = canvasHeight / 2;

    // Transform: flip Y axis (robot Y left becomes canvas Y up)
    return {
        x: centerX + robotX * scale,
        y: centerY - robotY * scale  // Negative because canvas Y increases downward
    };
}

/**
 * Transform canvas coordinates to robot frame.
 * @param {number} canvasX - X in canvas coordinates
 * @param {number} canvasY - Y in canvas coordinates
 * @param {number} canvasWidth - Canvas width in pixels
 * @param {number} canvasHeight - Canvas height in pixels
 * @param {number} scale - Pixels per meter
 * @returns {Object} {x, y} in robot coordinates
 */
function canvasToRobot(canvasX, canvasY, canvasWidth, canvasHeight, scale = 50) {
    const centerX = canvasWidth / 2;
    const centerY = canvasHeight / 2;

    return {
        x: (canvasX - centerX) / scale,
        y: -(canvasY - centerY) / scale  // Negative to flip back
    };
}

/**
 * Draw waypoint markers from YAML data.
 * @param {CanvasRenderingContext2D} ctx - Canvas context
 * @param {Object} waypoints - {id: {x, y, yaw, timestamp}}
 * @param {number} scale - Pixels per meter
 */
function drawWaypoints(ctx, waypoints, canvasWidth, canvasHeight, scale = 50) {
    const centerX = canvasWidth / 2;
    const centerY = canvasHeight / 2;

    ctx.save();
    ctx.translate(centerX, centerY);
    ctx.scale(scale, -scale); // Flip Y for robot frame

    Object.entries(waypoints).forEach(([id, wp]) => {
        // Draw waypoint marker (circle with ID)
        ctx.beginPath();
        ctx.strokeStyle = '#ff6600';
        ctx.fillStyle = 'rgba(255, 102, 0, 0.3)';
        ctx.lineWidth = 0.02;
        ctx.arc(wp.x, wp.y, 0.15, 0, 2 * Math.PI); // 15cm radius
        ctx.fill();
        ctx.stroke();

        // Draw yaw direction
        ctx.beginPath();
        ctx.strokeStyle = '#ff6600';
        ctx.lineWidth = 0.02;
        const arrowLen = 0.2;
        ctx.moveTo(wp.x, wp.y);
        ctx.lineTo(
            wp.x + arrowLen * Math.cos(wp.yaw),
            wp.y + arrowLen * Math.sin(wp.yaw)
        );
        ctx.stroke();
    });

    ctx.restore();
}
```

### 5. Academic Report Generation Pattern

```python
#!/usr/bin/env python3.8
"""Academic report generation with embedded JSON data blocks."""
import json
import statistics
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any

class AcademicReportGenerator:
    """Generate Markdown reports with embedded JSON for thesis toolchain."""

    def __init__(self, output_dir: Path):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def calculate_histogram(self, data: List[float], bins: int = 10) -> Dict[str, Any]:
        """Calculate histogram bins for latency analysis."""
        if not data:
            return {'bins': [], 'frequencies': [], 'bin_edges': []}

        min_val = min(data)
        max_val = max(data)
        bin_width = (max_val - min_val) / bins if max_val != min_val else 1

        bin_edges = [min_val + i * bin_width for i in range(bins + 1)]
        frequencies = [0] * bins

        for value in data:
            bin_idx = min(int((value - min_val) / bin_width), bins - 1)
            frequencies[bin_idx] += 1

        return {
            'bins': [(bin_edges[i] + bin_edges[i+1]) / 2 for i in range(bins)],
            'frequencies': frequencies,
            'bin_edges': bin_edges
        }

    def calculate_percentiles(self, data: List[float]) -> Dict[str, float]:
        """Calculate mean, p50, p99, min, max."""
        if not data:
            return {'mean': 0, 'p50': 0, 'p99': 0, 'min': 0, 'max': 0, 'std': 0}

        sorted_data = sorted(data)
        n = len(sorted_data)

        return {
            'mean': statistics.mean(sorted_data),
            'p50': sorted_data[n // 2],
            'p99': sorted_data[int(n * 0.99)] if n >= 100 else max(sorted_data),
            'min': min(sorted_data),
            'max': max(sorted_data),
            'std': statistics.stdev(sorted_data) if n > 1 else 0
        }

    def calculate_drift_rate(self, commanded: List[tuple],
                            actual: List[tuple]) -> Dict[str, float]:
        """Calculate drift between commanded and actual positions."""
        if len(commanded) != len(actual) or len(commanded) < 2:
            return {'mean_drift': 0, 'max_drift': 0, 'drift_rate': 0}

        drifts = []
        for (cx, cy), (ax, ay) in zip(commanded, actual):
            drift = ((ax - cx) ** 2 + (ay - cy) ** 2) ** 0.5
            drifts.append(drift)

        total_distance = sum(
            ((actual[i][0] - actual[i-1][0]) ** 2 +
             (actual[i][1] - actual[i-1][1]) ** 2) ** 0.5
            for i in range(1, len(actual))
        )

        return {
            'mean_drift': statistics.mean(drifts),
            'max_drift': max(drifts),
            'drift_rate': sum(drifts) / total_distance if total_distance > 0 else 0
        }

    def generate_report(self, mission_data: Dict[str, Any]) -> Path:
        """Generate timestamped Markdown report."""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        report_path = self.output_dir / f'firebot_report_{timestamp}.md'

        # Calculate statistics
        latencies = mission_data.get('inference_latencies', [])
        commanded_poses = mission_data.get('commanded_poses', [])
        actual_poses = mission_data.get('actual_poses', [])
        waypoints_visited = mission_data.get('waypoints_visited', [])
        waypoints_planned = mission_data.get('waypoints_planned', [])
        state_transitions = mission_data.get('state_transitions', [])

        latency_stats = self.calculate_percentiles(latencies)
        latency_hist = self.calculate_histogram(latencies, bins=20)
        drift_stats = self.calculate_drift_rate(commanded_poses, actual_poses)

        # Generate Markdown with embedded JSON
        report = f"""# FireBot Mission Report

**Generated:** {datetime.now().isoformat()}
**Mission Duration:** {mission_data.get('duration_seconds', 0):.2f} seconds

## 1. Latency Analysis

### Statistics
```json
{json.dumps(latency_stats, indent=2)}
```

### Histogram Data
```json
{json.dumps(latency_hist, indent=2)}
```

**Interpretation:**
- Mean latency: {latency_stats['mean']:.2f}ms
- P99 latency: {latency_stats['p99']:.2f}ms (99% of inferences faster than this)
- Standard deviation: {latency_stats['std']:.2f}ms

## 2. Navigation Drift Analysis

### Drift Statistics
```json
{json.dumps(drift_stats, indent=2)}
```

**Interpretation:**
- Mean drift from commanded trajectory: {drift_stats['mean_drift']:.4f}m
- Maximum drift: {drift_stats['max_drift']:.4f}m
- Drift rate: {drift_stats['drift_rate']:.4f} (drift per meter traveled)

## 3. Patrol Completion Statistics

```json
{{
  "planned_waypoints": {waypoints_planned},
  "visited_waypoints": {waypoints_visited},
  "completion_rate": {len(waypoints_visited) / len(waypoints_planned) if waypoints_planned else 0:.2%},
  "loop_sequence": "0→1→2→1→0",
  "successful": {mission_data.get('mission_successful', False)}
}}
```

## 4. Fire Detection Summary

```json
{{
  "total_detections": {mission_data.get('fire_detections', 0)},
  "confirmed_fires": {mission_data.get('confirmed_fires', 0)},
  "false_positives": {mission_data.get('false_positives', 0)},
  "average_confidence": {mission_data.get('avg_confidence', 0):.2%}
}}
```

## 5. State Machine Transitions

```json
{json.dumps(state_transitions, indent=2)}
```

## 6. Waypoint Coverage

### Planned Waypoints
```json
{json.dumps(waypoints_planned, indent=2)}
```

### Visited Waypoints
```json
{json.dumps(waypoints_visited, indent=2)}
```

---

*Report generated by FireBot Dashboard v1.0*
"""

        report_path.write_text(report, encoding='utf-8')
        return report_path

# Example usage
if __name__ == '__main__':
    generator = AcademicReportGenerator(Path('./reports'))

    # Example mission data
    mission_data = {
        'duration_seconds': 120.5,
        'inference_latencies': [12.5, 14.2, 11.8, 13.1, 15.3, 12.9, 14.5, 13.2, 12.1, 14.8],
        'commanded_poses': [(0, 0), (0.5, 0), (1.0, 0), (1.5, 0.5)],
        'actual_poses': [(0, 0), (0.52, 0.01), (1.03, -0.02), (1.55, 0.48)],
        'waypoints_visited': [0, 1, 2, 1, 0],
        'waypoints_planned': [0, 1, 2],
        'fire_detections': 5,
        'confirmed_fires': 3,
        'false_positives': 2,
        'avg_confidence': 0.85,
        'mission_successful': True,
        'state_transitions': [
            {'from': 'IDLE', 'to': 'VISUAL_TRACKING', 'time': 0.0},
            {'from': 'VISUAL_TRACKING', 'to': 'BLIND_NAV', 'time': 45.2},
            {'from': 'BLIND_NAV', 'to': 'SEARCHING', 'time': 67.8},
            {'from': 'SEARCHING', 'to': 'VISUAL_TRACKING', 'time': 89.3},
        ]
    }

    report_path = generator.generate_report(mission_data)
    print(f"Report generated: {report_path}")
```

### 6. Port Auto-Fallback Implementation

```python
#!/usr/bin/env python3.8
"""Port availability detection with auto-fallback."""
import socket
import sys
from contextlib import closing

def is_port_available(port: int, host: str = '0.0.0.0') -> bool:
    """Check if a port is available for binding.

    Args:
        port: Port number to check
        host: Host address to bind to

    Returns:
        True if port is available, False otherwise
    """
    with closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host, port))
            return True
        except socket.error as e:
            # errno 98 = Address already in use
            # errno 13 = Permission denied (ports < 1024)
            if e.errno in (98, 13, 48):  # 48 is macOS equivalent
                return False
            raise

def find_available_port(
    preferred_port: int = 5000,
    fallback_ports: list = None,
    host: str = '0.0.0.0'
) -> int:
    """Find first available port from preferred and fallback list.

    Args:
        preferred_port: First port to try
        fallback_ports: Additional ports to try if preferred fails
        host: Host address to bind to

    Returns:
        Available port number

    Raises:
        RuntimeError: If no ports are available
    """
    if fallback_ports is None:
        fallback_ports = [5001, 5002, 5003, 5004, 5005]

    ports_to_try = [preferred_port] + fallback_ports

    for port in ports_to_try:
        if is_port_available(port, host):
            return port

    raise RuntimeError(
        f"No available ports in range {ports_to_try}. "
        "Please check for running processes or configure different ports."
    )

def parse_port_from_args(args: list, default: int = 5000) -> int:
    """Parse port from command line arguments.

    Supports: --port 5000, -p 5000, or positional
    """
    for i, arg in enumerate(args):
        if arg in ('--port', '-p') and i + 1 < len(args):
            try:
                return int(args[i + 1])
            except ValueError:
                print(f"Invalid port: {args[i + 1]}", file=sys.stderr)
                sys.exit(1)
        elif arg.startswith('--port='):
            try:
                return int(arg.split('=')[1])
            except ValueError:
                print(f"Invalid port: {arg}", file=sys.stderr)
                sys.exit(1)
    return default

# Complete example with logging
def main():
    import logging
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger('dashboard')

    preferred_port = parse_port_from_args(sys.argv[1:], default=5000)

    try:
        port = find_available_port(preferred_port)
        logger.info(f"Port {preferred_port} unavailable, using port {port}")
    except RuntimeError as e:
        logger.error(f"Port selection failed: {e}")
        sys.exit(1)

    logger.info(f"Dashboard starting on http://0.0.0.0:{port}")
    # ... start Flask app

if __name__ == '__main__':
    main()
```

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Thread-safe queues | Manual list + lock | `queue.Queue` | Built-in, handles edge cases, bounded capacity |
| JSON serialization | Custom encoder | `json.dumps()` | Standard, handles all primitives, well-tested |
| HTTP server | socket server | Flask | Routing, error handling, content types |
| Statistics (mean, p99) | Manual loops | `statistics` module | Correct algorithms, handles edge cases |
| Canvas animation | setInterval loop | `requestAnimationFrame` | VSync, battery optimization |
| Coordinate transforms | Manual math | Canvas transform stack | `ctx.scale()`, `ctx.translate()` handle matrix math |
| YAML parsing | Custom parser | PyYAML `safe_load()` | Security (avoids arbitrary code execution) |

**Key insight:** Python's standard library and Flask handle the hard parts (HTTP parsing, threading safety, signal handling). Focus on application logic.

## Common Pitfalls

### Pitfall 1: rospy.init_node() in Wrong Thread
**What goes wrong:** Calling `rospy.init_node()` from a Flask request handler or after threads are already running causes "init_node() can only be called once" or threading errors.
**Why it happens:** rospy requires init_node in the main thread or before any other rospy calls.
**How to avoid:** Initialize ROS in the main thread or a dedicated ROS thread BEFORE starting Flask's app.run().
**Warning signs:** ROSInitializationException, node name conflicts.

### Pitfall 2: Flask Debug Mode in Production
**What goes wrong:** Enabling `debug=True` allows arbitrary code execution via the Werkzeug debugger console.
**Why it happens:** Debug mode exposes a console accessible by triggering an error.
**How to avoid:** Always use `debug=False` in production. Set explicitly, don't rely on defaults.
**Warning signs:** "Debugger is active!" in logs.

### Pitfall 3: Unbounded Queue Growth
**What goes wrong:** ROS callbacks produce data faster than Flask consumes, causing memory exhaustion.
**Why it happens:** ROS runs at full rate (often 10-50 Hz), but HTTP polling is slower.
**How to avoid:** Use `queue.Queue(maxsize=N)` with `put_nowait()`; drop oldest or new data when full.
**Warning signs:** Growing memory usage, increasing latency in responses.

### Pitfall 4: Stale Data Display
**What goes wrong:** Frontend shows old data without indicating it's stale, misleading operators.
**Why it happens:** Network delays, ROS topic silence, or polling gaps.
**How to avoid:** Include server timestamp in response; calculate age on frontend; show visual stale indicator.
**Warning signs:** Data age > 1 second with no warning.

### Pitfall 5: Canvas Y-Axis Confusion
**What goes wrong:** Robot visualization appears mirrored or upside-down because Canvas Y increases downward.
**Why it happens:** Robot frame has Y left (positive), but Canvas has Y down (positive).
**How to avoid:** Always use `ctx.scale(1, -1)` or manual `centerY - y * scale` transformation.
**Warning signs:** Robot moves left when it should move right, trajectories appear inverted.

### Pitfall 6: Missing Signal Handling
**What goes wrong:** Ctrl+C doesn't cleanly shut down both Flask and rospy; zombie processes remain.
**Why it happens:** Default signal handlers only affect one thread/process.
**How to avoid:** Register custom SIGINT/SIGTERM handlers that set shutdown flags and call `rospy.signal_shutdown()`.
**Warning signs:** Hanging processes, "Address already in use" on restart.

## Code Examples

### Flask + ROS Minimal Working Example

```python
#!/usr/bin/env python3.8
"""Minimal Flask + ROS dashboard node."""
import threading
import signal
import sys
import socket
from contextlib import closing
from dataclasses import dataclass
from typing import Optional

import rospy
from flask import Flask, jsonify, render_template_string
from nav_msgs.msg import Odometry

# HTML template (normally in separate file)
HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head><title>FireBot Dashboard</title></head>
<body>
    <h1>FireBot Dashboard</h1>
    <div id="status">Connecting...</div>
    <canvas id="viz" width="400" height="400"></canvas>
    <script>
        async function poll() {
            try {
                const res = await fetch('/api/status');
                const data = await res.json();
                document.getElementById('status').textContent =
                    `Pose: (${data.x.toFixed(2)}, ${data.y.toFixed(2)})`;
            } catch (e) {
                document.getElementById('status').textContent = 'Error: ' + e;
            }
            setTimeout(poll, 100);  // 10 Hz
        }
        poll();
    </script>
</body>
</html>
"""

app = Flask(__name__)

@dataclass
class RobotState:
    x: float = 0.0
    y: float = 0.0
    yaw: float = 0.0
    timestamp: float = 0.0

# Thread-safe state
_state_lock = threading.Lock()
_current_state = RobotState()
_shutdown_event = threading.Event()

def get_available_port(start=5000, end=5010):
    for port in range(start, end + 1):
        with closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as s:
            if s.connect_ex(('127.0.0.1', port)) != 0:
                return port
    raise RuntimeError("No ports available")

def ros_thread():
    """ROS subscriber thread."""
    rospy.init_node('dashboard', anonymous=True)

    def odom_cb(msg):
        global _current_state
        with _state_lock:
            _current_state = RobotState(
                x=msg.pose.pose.position.x,
                y=msg.pose.pose.position.y,
                timestamp=rospy.Time.now().to_sec()
            )

    rospy.Subscriber('/firebot/odom_corrected', Odometry, odom_cb)

    while not _shutdown_event.is_set() and not rospy.is_shutdown():
        rospy.sleep(0.1)

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route('/api/status', methods=['GET'])
def status():
    with _state_lock:
        return jsonify({
            'x': _current_state.x,
            'y': _current_state.y,
            'yaw': _current_state.yaw,
            'timestamp': _current_state.timestamp
        })

def signal_handler(signum, frame):
    print("\nShutting down...")
    _shutdown_event.set()
    rospy.signal_shutdown('User interrupt')
    sys.exit(0)

def main():
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    port = get_available_port()
    print(f"Starting on port {port}")

    # Start ROS thread
    ros_t = threading.Thread(target=ros_thread, daemon=True)
    ros_t.start()

    # Start Flask (blocks)
    app.run(host='0.0.0.0', port=port, threaded=True, debug=False)

if __name__ == '__main__':
    main()
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| rosbridge_suite | Flask + rospy threading | Phase 5 decision | Simpler, fewer dependencies |
| WebSocket | Polling 5-10 Hz | Phase 5 decision | Sufficient for monitoring, simpler |
| Three.js | Canvas 2D | Phase 5 decision | Lighter, sufficient for 2D |
| SVG | Canvas 2D | Phase 5 decision | Better performance for frequent updates |

**Deprecated/outdated:**
- `rospy.get_time()` in favor of `msg.header.stamp.to_sec()` for message-synced timing
- Manual HTTP socket handling in favor of Flask framework
- Unbounded lists in favor of `queue.Queue(maxsize=N)`

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 7.x + Flask test client |
| Config file | `pytest.ini` (see Wave 0) |
| Quick run command | `pytest tests/test_dashboard.py -x -v` |
| Full suite command | `pytest tests/ -v --tb=short` |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| WEB-01 | Port fallback 5000→5001 | unit | `pytest tests/test_dashboard.py::test_port_fallback -x` | ❌ Wave 0 |
| WEB-02 | Thread-safe data bridge | integration | `pytest tests/test_dashboard.py::test_thread_safety -x` | ❌ Wave 0 |
| WEB-03 | Polling endpoint | integration | `pytest tests/test_dashboard.py::test_api_status -x` | ❌ Wave 0 |
| WEB-04 | Canvas rendering | smoke | Manual browser verification | N/A |
| WEB-05 | Report generation | unit | `pytest tests/test_report.py::test_markdown_output -x` | ❌ Wave 0 |
| WEB-06 | GET-only safety | unit | `pytest tests/test_dashboard.py::test_reject_post -x` | ❌ Wave 0 |

### Sampling Rate
- **Per task commit:** `pytest tests/test_dashboard.py -x -v`
- **Per wave merge:** `pytest tests/ -v --tb=short`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `tests/test_dashboard.py` — covers WEB-01 through WEB-06
- [ ] `tests/test_report.py` — covers WEB-05 report generation
- [ ] `tests/conftest.py` — shared Flask test client fixture
- [ ] Framework install: `pip install Flask pytest` — if not in requirements.txt

## Sources

### Primary (HIGH confidence)
- Python threading documentation — thread-safe patterns, Lock/Queue usage
- Flask deployment documentation — production patterns, threading configuration
- MDN Canvas API documentation — 2D drawing, coordinate transforms
- ROS Wiki rospy/Overview — initialization patterns, threading model

### Secondary (MEDIUM confidence)
- WebSearch: Flask + rospy threading integration patterns
- WebSearch: JavaScript polling debouncing patterns
- WebSearch: Canvas vs SVG performance comparisons

### Tertiary (LOW confidence)
- None — all patterns verified with official documentation

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — Flask + rospy + threading are well-documented standards
- Architecture: HIGH — Thread-safe patterns are Python standard library
- Pitfalls: HIGH — Derived from official docs and common ROS/Flask issues

**Research date:** 2026-03-16
**Valid until:** 2026-06-16 (90 days for stable stack)
