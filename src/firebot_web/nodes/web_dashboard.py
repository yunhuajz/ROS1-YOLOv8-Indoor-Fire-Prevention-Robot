#!/usr/bin/env python3.8
"""
FireBot Web Dashboard - Flask-based ROS monitoring interface.

Provides read-only GET interface for robot telemetry at http://localhost:5000/5001.
Uses thread-safe bridge between ROS callbacks and Flask request handlers.

Safety: POST/PUT/DELETE return 405 Method Not Allowed (WEB-06)
"""

import os
import sys
import math
import signal
import socket
import threading
import queue
from contextlib import closing
from dataclasses import dataclass
from typing import Dict, Any, List, Tuple

import rospy
from nav_msgs.msg import Odometry
from flask import Flask, jsonify, send_from_directory

# Import firebot message types
try:
    from firebot_msgs.msg import FireResult
except ImportError:
    rospy.logwarn("FireResult message not available, using mock")
    FireResult = None

try:
    from firebot_navigation.msg import MissionState
except ImportError:
    rospy.logwarn("MissionState message not available, using mock")
    MissionState = None


# =============================================================================
# Data Classes
# =============================================================================

@dataclass
class RobotPose:
    """Robot pose state."""
    x: float = 0.0
    y: float = 0.0
    yaw: float = 0.0
    timestamp: float = 0.0


@dataclass
class FireDetectionState:
    """Fire detection state."""
    fire_detected: bool = False
    confidence: float = 0.0
    inference_latency: float = 0.0
    timestamp: float = 0.0


@dataclass
class MissionStateData:
    """Mission state data."""
    state: str = "IDLE"
    progress: float = 0.0
    blind_distance: float = 0.0
    marker_visible: bool = False
    marker_distance: float = -1.0
    timestamp: float = 0.0


# =============================================================================
# Thread-Safe State Buffer
# =============================================================================

class ThreadSafeStateBuffer:
    """
    Thread-safe bridge between ROS callbacks and Flask request handlers.

    Uses threading.Lock() for synchronized access to shared state.
    Maintains bounded history queues for trajectory visualization.

    WEB-02: Thread-safe state access with locks
    """

    def __init__(self, max_history: int = 100):
        self._lock = threading.Lock()
        self._pose = RobotPose()
        self._fire = FireDetectionState()
        self._mission = MissionStateData()
        self._pose_history: queue.Queue = queue.Queue(maxsize=max_history)
        self._latency_history: queue.Queue = queue.Queue(maxsize=1000)
        self._start_time = rospy.Time.now().to_sec() if hasattr(rospy, 'Time') else 0.0

    def update_pose(self, x: float, y: float, yaw: float, timestamp: float):
        """Update robot pose with thread-safe write."""
        with self._lock:
            self._pose = RobotPose(x, y, yaw, timestamp)
            try:
                self._pose_history.put_nowait((x, y, yaw, timestamp))
            except queue.Full:
                # Drop oldest and add new
                try:
                    self._pose_history.get_nowait()
                    self._pose_history.put_nowait((x, y, yaw, timestamp))
                except queue.Empty:
                    pass

    def update_fire(self, fire_detected: bool, confidence: float,
                    inference_latency: float, timestamp: float):
        """Update fire detection state with thread-safe write."""
        with self._lock:
            self._fire = FireDetectionState(
                fire_detected, confidence, inference_latency, timestamp
            )
        # Latency history outside lock to minimize lock time
        try:
            self._latency_history.put_nowait(inference_latency)
        except queue.Full:
            pass

    def update_mission(self, state: str, progress: float, blind_distance: float,
                       marker_visible: bool, marker_distance: float, timestamp: float):
        """Update mission state with thread-safe write."""
        with self._lock:
            self._mission = MissionStateData(
                state, progress, blind_distance, marker_visible, marker_distance, timestamp
            )

    def get_current_state(self) -> Dict[str, Any]:
        """Get complete state snapshot with thread-safe read."""
        with self._lock:
            now = rospy.Time.now().to_sec()

            # Calculate data age in milliseconds
            pose_age_ms = (now - self._pose.timestamp) * 1000 if self._pose.timestamp > 0 else -1
            fire_age_ms = (now - self._fire.timestamp) * 1000 if self._fire.timestamp > 0 else -1
            mission_age_ms = (now - self._mission.timestamp) * 1000 if self._mission.timestamp > 0 else -1

            return {
                'pose': {
                    'x': self._pose.x,
                    'y': self._pose.y,
                    'yaw': self._pose.yaw,
                    'timestamp': self._pose.timestamp
                },
                'pose_history': list(self._pose_history.queue),
                'pose_age_ms': pose_age_ms,
                'fire': {
                    'detected': self._fire.fire_detected,
                    'confidence': self._fire.confidence,
                    'inference_latency_ms': self._fire.inference_latency,
                    'timestamp': self._fire.timestamp
                },
                'fire_age_ms': fire_age_ms,
                'mission': {
                    'state': self._mission.state,
                    'progress': self._mission.progress,
                    'blind_distance': self._mission.blind_distance,
                    'marker_visible': self._mission.marker_visible,
                    'marker_distance': self._mission.marker_distance
                },
                'mission_age_ms': mission_age_ms,
                'server_time': now,
                'uptime_seconds': now - self._start_time if self._start_time > 0 else 0
            }

    def get_latency_stats(self) -> Dict[str, Any]:
        """Get inference latency statistics."""
        latencies = list(self._latency_history.queue)
        if not latencies:
            return {'mean': 0, 'p99': 0, 'min': 0, 'max': 0, 'count': 0}

        import statistics
        latencies_sorted = sorted(latencies)
        p99_idx = int(len(latencies_sorted) * 0.99)
        p99_idx = min(p99_idx, len(latencies_sorted) - 1)

        return {
            'mean': statistics.mean(latencies),
            'p99': latencies_sorted[p99_idx],
            'min': min(latencies),
            'max': max(latencies),
            'count': len(latencies)
        }


# =============================================================================
# Port Auto-Fallback
# =============================================================================

def find_available_port(start: int = 5000, end: int = 5010) -> int:
    """
    Find first available port in range using socket.connect_ex() test.

    WEB-01: Port auto-fallback 5000->5001 using socket.connect_ex()

    Args:
        start: Starting port number (default: 5000)
        end: Ending port number (default: 5010)

    Returns:
        First available port number

    Raises:
        RuntimeError: If no ports available in range
    """
    for port in range(start, end + 1):
        with closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as s:
            # connect_ex returns 0 if connection succeeds (port in use)
            # returns non-zero if connection fails (port available)
            if s.connect_ex(('127.0.0.1', port)) != 0:
                return port
    raise RuntimeError(f"No available ports in range {start}-{end}")


# =============================================================================
# Utility Functions
# =============================================================================

def quaternion_to_yaw(q) -> float:
    """
    Convert quaternion to yaw angle (No-TF architecture).

    Uses algebraic transform without tf2_ros.

    Args:
        q: Quaternion with x, y, z, w attributes

    Returns:
        Yaw angle in radians
    """
    siny_cosp = 2.0 * (q.w * q.z + q.x * q.y)
    cosy_cosp = 1.0 - 2.0 * (q.y * q.y + q.z * q.z)
    return math.atan2(siny_cosp, cosy_cosp)


# =============================================================================
# Flask Application
# =============================================================================

# Get static folder path relative to this file
static_folder = os.path.join(os.path.dirname(__file__), '..', 'static')
app = Flask(__name__, static_folder=static_folder)

# Global state buffer (initialized in main)
STATE_BUFFER: ThreadSafeStateBuffer = None
shutdown_event = threading.Event()


@app.route('/')
def index():
    """Serve the dashboard HTML."""
    return send_from_directory(app.static_folder, 'index.html')


@app.route('/api/status', methods=['GET'])
def get_status():
    """
    Get current robot status.

    WEB-03: GET /api/status endpoint returning JSON telemetry
    """
    if STATE_BUFFER is None:
        return jsonify({'error': 'State buffer not initialized'}), 503
    return jsonify(STATE_BUFFER.get_current_state())


@app.route('/api/latency_stats', methods=['GET'])
def get_latency_stats():
    """Get inference latency statistics."""
    if STATE_BUFFER is None:
        return jsonify({'error': 'State buffer not initialized'}), 503
    return jsonify(STATE_BUFFER.get_latency_stats())


@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint."""
    return jsonify({
        'status': 'ok',
        'ros_available': not rospy.is_shutdown() if hasattr(rospy, 'is_shutdown') else False
    })


# =============================================================================
# Safety: Reject Write Methods (WEB-06)
# =============================================================================

@app.route('/', defaults={'path': ''}, methods=['POST', 'PUT', 'DELETE'])
@app.route('/<path:path>', methods=['POST', 'PUT', 'DELETE'])
def reject_write_methods(path):
    """
    Reject all write operations with 405 Method Not Allowed.

    WEB-06: GET-only API safety - no remote control capability
    """
    return jsonify({
        'error': 'Write operations not allowed (safety policy)',
        'method': 'GET-only',
        'reason': 'Dashboard is read-only for safety'
    }), 405


# =============================================================================
# ROS Thread
# =============================================================================

def ros_thread_main():
    """
    ROS subscriber thread - runs independently from Flask.

    Subscribes to:
    - /firebot/odom_corrected (Odometry) - robot pose
    - /firebot/detection_result (FireResult) - fire detection
    - /firebot/mission_status (MissionState) - mission state
    """
    rospy.init_node('web_dashboard', anonymous=True)

    def odom_callback(msg):
        """Handle odometry updates."""
        try:
            yaw = quaternion_to_yaw(msg.pose.pose.orientation)
            STATE_BUFFER.update_pose(
                msg.pose.pose.position.x,
                msg.pose.pose.position.y,
                yaw,
                msg.header.stamp.to_sec()
            )
        except Exception as e:
            rospy.logwarn_throttle(5.0, f"Odometry callback error: {e}")

    def fire_callback(msg):
        """Handle fire detection updates."""
        try:
            STATE_BUFFER.update_fire(
                msg.fire_detected,
                msg.confidence,
                msg.inference_latency,
                msg.header.stamp.to_sec()
            )
        except Exception as e:
            rospy.logwarn_throttle(5.0, f"Fire callback error: {e}")

    def mission_callback(msg):
        """Handle mission state updates."""
        try:
            STATE_BUFFER.update_mission(
                msg.state,
                msg.progress,
                msg.blind_distance,
                msg.marker_visible,
                msg.marker_distance,
                msg.header.stamp.to_sec()
            )
        except Exception as e:
            rospy.logwarn_throttle(5.0, f"Mission callback error: {e}")

    # Subscribe to topics
    rospy.Subscriber('/firebot/odom_corrected', Odometry, odom_callback)

    if FireResult is not None:
        rospy.Subscriber('/firebot/detection_result', FireResult, fire_callback)
    else:
        rospy.logwarn("FireResult message type not available, skipping subscriber")

    if MissionState is not None:
        rospy.Subscriber('/firebot/mission_status', MissionState, mission_callback)
    else:
        rospy.logwarn("MissionState message type not available, skipping subscriber")

    rospy.loginfo("Dashboard ROS subscribers initialized")

    # Keep thread alive until shutdown
    rate = rospy.Rate(10)  # 10 Hz
    while not shutdown_event.is_set() and not rospy.is_shutdown():
        rate.sleep()

    rospy.loginfo("ROS thread shutting down")


# =============================================================================
# Signal Handling
# =============================================================================

def signal_handler(signum, frame):
    """Handle shutdown signals gracefully."""
    sig_name = signal.Signals(signum).name
    rospy.loginfo(f"Received signal {sig_name}, shutting down...")
    shutdown_event.set()
    rospy.signal_shutdown('Dashboard shutdown')
    sys.exit(0)


# =============================================================================
# Main Entry Point
# =============================================================================

def main():
    """Main entry point - initializes ROS thread and Flask server."""
    global STATE_BUFFER

    # Set up signal handlers
    signal.signal(signal.SIGTERM, signal_handler)
    signal.signal(signal.SIGINT, signal_handler)

    # Initialize state buffer
    STATE_BUFFER = ThreadSafeStateBuffer(max_history=100)

    # Find available port
    try:
        port = find_available_port(5000, 5001)
        rospy.loginfo(f"Dashboard starting on http://0.0.0.0:{port}")
    except RuntimeError as e:
        rospy.logerr(f"Port error: {e}")
        sys.exit(1)

    # Start ROS thread first (daemon=True so it exits with main)
    ros_thread = threading.Thread(target=ros_thread_main, daemon=True)
    ros_thread.start()

    # Start Flask (blocks main thread)
    # threaded=True allows concurrent requests
    # use_reloader=False prevents double-start in debug mode
    # debug=False for production safety
    app.run(
        host='0.0.0.0',
        port=port,
        threaded=True,
        use_reloader=False,
        debug=False
    )


if __name__ == '__main__':
    main()
