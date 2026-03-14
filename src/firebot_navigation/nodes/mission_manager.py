#!/usr/bin/env python3.8
"""Mission manager node for FireBot navigation.

Central navigation intelligence coordinating waypoint tracking, blind navigation,
and marker recovery with state machine control.

NAV-07: Blind navigation (0.15 m/s speed limit, 1.0m fuse)
NAV-08: SEARCHING state recovery (360° rotation at 0.3 rad/s)
NAV-09: Pre-pointing with algebraic transforms
INF-08: Safe Mode watchdog (500ms timeout)
"""
import math
import threading
import time
from dataclasses import dataclass
from enum import Enum, auto
from pathlib import Path
from typing import Optional, Tuple, List

import rospy
from std_msgs.msg import Header

# Import ROS messages with fallbacks for testing
try:
    from geometry_msgs.msg import Twist
except ImportError:
    from dataclasses import dataclass
    from typing import List
    @dataclass
    class Vector3:
        x: float = 0.0
        y: float = 0.0
        z: float = 0.0
    @dataclass
    class Twist:
        linear: 'Vector3' = None
        angular: 'Vector3' = None
        def __post_init__(self):
            if self.linear is None:
                self.linear = Vector3()
            if self.angular is None:
                self.angular = Vector3()

try:
    from nav_msgs.msg import Odometry
except ImportError:
    from dataclasses import dataclass
    @dataclass
    class Pose:
        position: 'Point' = None
        orientation: 'Quaternion' = None
    @dataclass
    class Point:
        x: float = 0.0
        y: float = 0.0
        z: float = 0.0
    @dataclass
    class Quaternion:
        x: float = 0.0
        y: float = 0.0
        z: float = 0.0
        w: float = 1.0
    @dataclass
    class TwistWithCovariance:
        twist: Twist = None
    @dataclass
    class PoseWithCovariance:
        pose: Pose = None
    @dataclass
    class Odometry:
        header: Header = None
        pose: PoseWithCovariance = None
        twist: TwistWithCovariance = None

try:
    from sensor_msgs.msg import JointState
except ImportError:
    from dataclasses import dataclass
    from typing import List
    @dataclass
    class JointState:
        header: Header = None
        name: List[str] = None
        position: List[float] = None
        velocity: List[float] = None
        effort: List[float] = None

# Import MarkerDetection from sibling module
try:
    from firebot_navigation.msg import MarkerDetection
except ImportError:
    # Fallback for testing without ROS build
    from dataclasses import dataclass as _dataclass
    @_dataclass
    class MarkerDetection:
        header: Header = None
        marker_id: int = 0
        distance: float = 0.0
        center_x: float = 0.0


class NavigationState(Enum):
    """Navigation state machine states."""
    IDLE = auto()
    VISUAL_TRACKING = auto()  # Following marker visually
    BLIND_NAV = auto()        # Dead reckoning to waypoint
    SEARCHING = auto()        # 360° scan for marker recovery
    EMERGENCY_STOP = auto()   # Safe Mode triggered


@dataclass(frozen=True)
class StateTransition:
    """Immutable state transition record."""
    from_state: NavigationState
    to_state: NavigationState
    trigger: str
    timestamp: float


@dataclass(frozen=True)
class BlindNavState:
    """Immutable blind navigation state."""
    start_x: float
    start_y: float
    accumulated_distance: float
    start_time: float


class NavigationStateMachine:
    """Thread-safe state machine with transition guards."""

    # Valid transitions: (from_state, to_state)
    VALID_TRANSITIONS = {
        (NavigationState.IDLE, NavigationState.VISUAL_TRACKING),
        (NavigationState.IDLE, NavigationState.SEARCHING),
        (NavigationState.IDLE, NavigationState.EMERGENCY_STOP),
        (NavigationState.VISUAL_TRACKING, NavigationState.BLIND_NAV),
        (NavigationState.VISUAL_TRACKING, NavigationState.SEARCHING),
        (NavigationState.VISUAL_TRACKING, NavigationState.EMERGENCY_STOP),
        (NavigationState.BLIND_NAV, NavigationState.VISUAL_TRACKING),
        (NavigationState.BLIND_NAV, NavigationState.SEARCHING),
        (NavigationState.BLIND_NAV, NavigationState.EMERGENCY_STOP),
        (NavigationState.SEARCHING, NavigationState.VISUAL_TRACKING),
        (NavigationState.SEARCHING, NavigationState.IDLE),
        (NavigationState.SEARCHING, NavigationState.EMERGENCY_STOP),
    }

    def __init__(self):
        self._state = NavigationState.IDLE
        self._history: List[StateTransition] = []
        self._lock = threading.Lock()

    @property
    def state(self) -> NavigationState:
        """Get current state."""
        with self._lock:
            return self._state

    @property
    def history(self) -> List[StateTransition]:
        """Get transition history (copy)."""
        with self._lock:
            return self._history.copy()

    def transition_to(self, new_state: NavigationState,
                      trigger: str, timestamp: float) -> bool:
        """Attempt state transition. Returns True if successful.

        Args:
            new_state: Target state to transition to.
            trigger: Reason for transition.
            timestamp: Unix timestamp of transition.

        Returns:
            True if transition was valid and executed.
        """
        with self._lock:
            transition = (self._state, new_state)

            if transition not in self.VALID_TRANSITIONS:
                return False

            self._history.append(
                StateTransition(self._state, new_state, trigger, timestamp)
            )
            self._state = new_state
            return True


class SafeModeWatchdog:
    """500ms watchdog for /firebot/odom_corrected topic silence.

    Triggers emergency callback if no odom messages received for 500ms.
    """

    TIMEOUT_SECONDS = 0.5  # 500ms per specification

    def __init__(self, emergency_callback):
        """Initialize watchdog.

        Args:
            emergency_callback: Function to call on timeout.
        """
        self._emergency_callback = emergency_callback
        self._timer: Optional[threading.Timer] = None
        self._lock = threading.Lock()
        self._is_triggered = False
        self._running = False

    def start(self):
        """Start the watchdog timer."""
        with self._lock:
            self._running = True
            self._is_triggered = False
            self._schedule_timer()

    def stop(self):
        """Stop the watchdog timer."""
        with self._lock:
            self._running = False
            if self._timer:
                self._timer.cancel()
                self._timer = None

    def _schedule_timer(self):
        """Schedule the next timer."""
        if self._timer:
            self._timer.cancel()
        self._timer = threading.Timer(
            self.TIMEOUT_SECONDS,
            self._trigger_emergency
        )
        self._timer.start()

    def feed(self):
        """Reset the watchdog timer (call on each odom message)."""
        with self._lock:
            if not self._running:
                return
            self._is_triggered = False
            self._schedule_timer()

    def _trigger_emergency(self):
        """Called when timeout expires."""
        with self._lock:
            if not self._running:
                return
            self._is_triggered = True
        self._emergency_callback()

    @property
    def is_safe(self) -> bool:
        """Returns True if watchdog has not triggered."""
        with self._lock:
            return not self._is_triggered and self._running


class BlindNavigator:
    """Dead reckoning with distance fuse (NAV-07).

    Tracks accumulated distance during blind navigation and enforces
    1.0m fuse limit before forcing SEARCHING state.
    """

    MAX_BLIND_DISTANCE = 1.0  # meters before SEARCHING
    BLIND_SPEED_LIMIT = 0.15  # m/s speed cap

    def __init__(self):
        self._state: Optional[BlindNavState] = None
        self._lock = threading.Lock()

    def start(self, current_x: float, current_y: float,
              timestamp: float) -> BlindNavState:
        """Begin blind navigation.

        Args:
            current_x: Current X position.
            current_y: Current Y position.
            timestamp: Start timestamp.

        Returns:
            Initial blind navigation state.
        """
        with self._lock:
            self._state = BlindNavState(current_x, current_y, 0.0, timestamp)
            return self._state

    def update(self, current_x: float, current_y: float) -> BlindNavState:
        """Update accumulated distance.

        Args:
            current_x: Current X position.
            current_y: Current Y position.

        Returns:
            Updated blind navigation state.
        """
        with self._lock:
            if self._state is None:
                raise RuntimeError("Blind navigation not started")

            dx = current_x - self._state.start_x
            dy = current_y - self._state.start_y
            distance = math.sqrt(dx * dx + dy * dy)

            # Create new immutable state
            self._state = BlindNavState(
                self._state.start_x,
                self._state.start_y,
                distance,
                self._state.start_time
            )
            return self._state

    def get_velocity_toward(self, current_x: float, current_y: float,
                            target_x: float, target_y: float) -> Tuple[float, float]:
        """Calculate capped velocity toward target.

        Args:
            current_x: Current X position.
            current_y: Current Y position.
            target_x: Target X position.
            target_y: Target Y position.

        Returns:
            Tuple of (vx, vy) capped at BLIND_SPEED_LIMIT.
        """
        dx = target_x - current_x
        dy = target_y - current_y
        distance = math.sqrt(dx * dx + dy * dy)

        if distance < 0.001:  # Already at target
            return (0.0, 0.0)

        # Calculate direction and scale to speed limit
        speed = min(self.BLIND_SPEED_LIMIT, distance)  # Don't overshoot
        vx = (dx / distance) * speed
        vy = (dy / distance) * speed

        return (vx, vy)

    def should_trigger_searching(self) -> bool:
        """Check if blind distance exceeds fuse limit.

        Returns:
            True if accumulated distance >= 1.0m.
        """
        with self._lock:
            if self._state is None:
                return False
            return self._state.accumulated_distance >= self.MAX_BLIND_DISTANCE


class SearchingController:
    """360° Stop-Scan pattern for marker reacquisition (NAV-08).

    Rotates chassis at 0.3 rad/s for full 360° scan.
    """

    SCAN_ANGULAR_VELOCITY = 0.3  # rad/s (~17°/s)
    SCAN_TIMEOUT_SECONDS = 60.0   # Max time in SEARCHING

    def __init__(self):
        self._start_time: Optional[float] = None
        self._start_yaw: Optional[float] = None
        self._accumulated_rotation: float = 0.0
        self._last_yaw: Optional[float] = None
        self._lock = threading.Lock()

    def start(self, current_yaw: float, timestamp: float) -> None:
        """Begin SEARCHING state.

        Args:
            current_yaw: Current yaw angle in radians.
            timestamp: Start timestamp.
        """
        with self._lock:
            self._start_time = timestamp
            self._start_yaw = current_yaw
            self._accumulated_rotation = 0.0
            self._last_yaw = current_yaw

    def get_command(self, current_yaw: float,
                    timestamp: float) -> Tuple[Twist, bool]:
        """Get velocity command and completion status.

        Args:
            current_yaw: Current yaw angle in radians.
            timestamp: Current timestamp.

        Returns:
            Tuple of (Twist message, is_complete).
        """
        with self._lock:
            cmd = Twist()
            cmd.angular.z = self.SCAN_ANGULAR_VELOCITY

            if self._start_yaw is None or self._start_time is None:
                return cmd, False

            # Accumulate rotation (handle wrap-around)
            if self._last_yaw is not None:
                delta = normalize_angle(current_yaw - self._last_yaw)
                self._accumulated_rotation += abs(delta)
            self._last_yaw = current_yaw

            # Check if completed 360°
            is_complete = self._accumulated_rotation >= 2 * math.pi - 0.1  # Allow tolerance

            # Check timeout
            elapsed = timestamp - self._start_time
            if elapsed > self.SCAN_TIMEOUT_SECONDS:
                is_complete = True

            return cmd, is_complete


class GimbalController:
    """Gimbal control via JointState messages (NAV-09).

    Controls gimbal yaw for pre-pointing and tracking.
    """

    YAW_JOINT_NAME = "gimbal_yaw"
    ON_TARGET_THRESHOLD = 0.087  # 5 degrees in radians

    def __init__(self):
        self._pub = rospy.Publisher(
            '/firebot/gimbal_cmd',
            JointState,
            queue_size=10
        )
        self._current_yaw = 0.0

    def set_yaw(self, target_yaw: float) -> None:
        """Command gimbal to target yaw angle.

        Args:
            target_yaw: Target yaw angle in radians.
        """
        msg = JointState()
        msg.header = Header()
        try:
            msg.header.stamp = rospy.Time.now()
        except (AttributeError, TypeError, AssertionError):
            # Fallback for testing without full ROS environment
            pass
        msg.name = [self.YAW_JOINT_NAME]
        msg.position = [target_yaw]
        msg.velocity = []  # Position control mode
        msg.effort = []
        self._pub.publish(msg)

    def is_on_target(self, current_yaw: float, target_yaw: float) -> bool:
        """Check if gimbal is aligned with target.

        Args:
            current_yaw: Current yaw angle in radians.
            target_yaw: Target yaw angle in radians.

        Returns:
            True if within ON_TARGET_THRESHOLD.
        """
        diff = abs(normalize_angle(current_yaw - target_yaw))
        return diff < self.ON_TARGET_THRESHOLD


class PrePointingController:
    """Pre-pointing: align gimbal before chassis movement (NAV-09).

    Decoupled gimbal control - chassis stationary during alignment.
    """

    ALIGNMENT_TIMEOUT = 5.0  # seconds to wait for alignment

    def __init__(self, gimbal_controller: GimbalController):
        self._gimbal = gimbal_controller
        self._target_yaw: Optional[float] = None
        self._start_time: Optional[float] = None

    def start(self, target_yaw: float, timestamp: float) -> None:
        """Start pre-pointing to target yaw.

        Args:
            target_yaw: Target yaw angle in radians.
            timestamp: Start timestamp.
        """
        self._target_yaw = target_yaw
        self._start_time = timestamp
        self._gimbal.set_yaw(target_yaw)

    def update(self, current_gimbal_yaw: float,
               timestamp: float) -> Tuple[bool, bool]:
        """Check pre-pointing status.

        Args:
            current_gimbal_yaw: Current gimbal yaw angle.
            timestamp: Current timestamp.

        Returns:
            Tuple of (is_aligned, is_timeout).
        """
        if self._target_yaw is None or self._start_time is None:
            return False, False

        elapsed = timestamp - self._start_time
        is_timeout = elapsed > self.ALIGNMENT_TIMEOUT

        is_aligned = self._gimbal.is_on_target(current_gimbal_yaw, self._target_yaw)

        return is_aligned, is_timeout


class MissionManagerNode:
    """Main navigation intelligence node.

    Coordinates waypoint tracking, blind navigation, SEARCHING recovery,
    pre-pointing, and Safe Mode integration.
    """

    MARKER_LOST_THRESHOLD = 2.0  # seconds before BLIND_NAV

    def __init__(self):
        """Initialize mission manager node."""
        rospy.init_node('mission_manager', anonymous=True)

        # Import WaypointDatabase from sibling module
        from nodes.waypoint_database import WaypointDatabase, Waypoint
        self.Waypoint = Waypoint

        # Get data directory
        self._data_dir = Path(rospy.get_param('~data_dir',
                                               '/home/yh/fire/src/firebot_navigation/data'))
        self._db = WaypointDatabase(self._data_dir / 'waypoint_database.yaml')

        # Initialize controllers
        self._state_machine = NavigationStateMachine()
        self._blind_nav = BlindNavigator()
        self._searching = SearchingController()
        self._gimbal = GimbalController()
        self._prepointing = PrePointingController(self._gimbal)

        # Safe Mode watchdog
        self._watchdog = SafeModeWatchdog(self._emergency_stop)

        # Current state
        self._current_x = 0.0
        self._current_y = 0.0
        self._current_yaw = 0.0
        self._target_waypoint: Optional[int] = None
        self._prepointing_active = False
        self._prepointing_yaw: Optional[float] = None

        # Marker state
        self._last_marker_time: Optional[float] = None
        self._marker_distance: float = -1.0
        self._marker_center_x: float = -1.0

        # Publishers
        self._cmd_vel_pub = rospy.Publisher(
            '/firebot/cmd_vel',
            Twist,
            queue_size=10
        )
        self._gimbal_pub = rospy.Publisher(
            '/firebot/gimbal_cmd',
            JointState,
            queue_size=10
        )
        self._status_pub = rospy.Publisher(
            '/firebot/mission_status',
            JointState,  # Will be replaced with MissionState.msg when created
            queue_size=10
        )

        # Subscribers
        self._odom_sub = rospy.Subscriber(
            '/firebot/odom_corrected',
            Odometry,
            self._odom_callback
        )
        self._marker_sub = rospy.Subscriber(
            '/firebot/marker_detection',
            MarkerDetection,
            self._marker_callback
        )

        # Load initial waypoint
        waypoints = self._db.get_all()
        if waypoints:
            self._target_waypoint = min(waypoints.keys())
            rospy.loginfo(f"Loaded waypoint {self._target_waypoint}")

        # Start watchdog
        self._watchdog.start()

        rospy.loginfo("Mission manager node initialized")

    def _odom_callback(self, msg: Odometry):
        """Process odometry updates.

        Args:
            msg: Odometry message from odom_correction.
        """
        # Feed watchdog (INF-08)
        self._watchdog.feed()

        # Update current pose
        self._current_x = msg.pose.pose.position.x
        self._current_y = msg.pose.pose.position.y

        # Extract yaw from quaternion
        q = msg.pose.pose.orientation
        self._current_yaw = self._quaternion_to_yaw(q.x, q.y, q.z, q.w)

        # Update state machine
        self._update_state_machine()

        # Publish commands
        self._publish_commands()

    def _marker_callback(self, msg):
        """Process marker detection updates.

        Args:
            msg: MarkerDetection message from aruco_locator.
        """
        self._last_marker_time = rospy.Time.now().to_sec()
        self._marker_distance = msg.distance
        self._marker_center_x = msg.center_x

        self._update_state_machine()

    def _update_state_machine(self):
        """Evaluate and execute state transitions."""
        timestamp = rospy.Time.now().to_sec()
        current_state = self._state_machine.state

        # Check Safe Mode first (highest priority)
        if not self._watchdog.is_safe and current_state != NavigationState.EMERGENCY_STOP:
            self._state_machine.transition_to(
                NavigationState.EMERGENCY_STOP,
                "safe_mode_timeout",
                timestamp
            )
            return

        # State transition logic
        if current_state == NavigationState.IDLE:
            # Transition to VISUAL_TRACKING on marker detect
            if self._last_marker_time is not None:
                self._state_machine.transition_to(
                    NavigationState.VISUAL_TRACKING,
                    "marker_detected",
                    timestamp
                )

        elif current_state == NavigationState.VISUAL_TRACKING:
            # Transition to BLIND_NAV on marker loss
            if self._last_marker_time is None or \
               (timestamp - self._last_marker_time) > self.MARKER_LOST_THRESHOLD:
                if self._target_waypoint is not None:
                    self._state_machine.transition_to(
                        NavigationState.BLIND_NAV,
                        "marker_lost",
                        timestamp
                    )
                    # Start blind navigation
                    waypoint = self._db.get(self._target_waypoint)
                    if waypoint:
                        self._blind_nav.start(self._current_x, self._current_y, timestamp)
                        # Start pre-pointing
                        target_yaw = calculate_bearing(
                            self._current_x, self._current_y,
                            waypoint.x, waypoint.y
                        )
                        self._prepointing.start(target_yaw, timestamp)
                        self._prepointing_active = True
                        self._prepointing_yaw = target_yaw

        elif current_state == NavigationState.BLIND_NAV:
            # Update blind navigation
            self._blind_nav.update(self._current_x, self._current_y)

            # Transition to VISUAL_TRACKING on marker reacquisition
            if self._last_marker_time is not None and \
               (timestamp - self._last_marker_time) < self.MARKER_LOST_THRESHOLD:
                self._state_machine.transition_to(
                    NavigationState.VISUAL_TRACKING,
                    "marker_reacquired",
                    timestamp
                )
                self._prepointing_active = False
                return

            # Transition to SEARCHING at 1.0m
            if self._blind_nav.should_trigger_searching():
                self._state_machine.transition_to(
                    NavigationState.SEARCHING,
                    "blind_distance_fuse",
                    timestamp
                )
                self._searching.start(self._current_yaw, timestamp)
                self._prepointing_active = False

        elif current_state == NavigationState.SEARCHING:
            # Transition to VISUAL_TRACKING on marker detection
            if self._last_marker_time is not None and \
               (timestamp - self._last_marker_time) < self.MARKER_LOST_THRESHOLD:
                self._state_machine.transition_to(
                    NavigationState.VISUAL_TRACKING,
                    "marker_detected",
                    timestamp
                )

    def _publish_commands(self):
        """Calculate and publish control commands based on current state."""
        timestamp = rospy.Time.now().to_sec()
        current_state = self._state_machine.state

        cmd = Twist()

        if current_state == NavigationState.EMERGENCY_STOP:
            # Emergency brake - zero velocity
            pass  # cmd already zero

        elif current_state == NavigationState.IDLE:
            # Stationary
            pass

        elif current_state == NavigationState.VISUAL_TRACKING:
            # Visual tracking (placeholder - to be implemented)
            pass

        elif current_state == NavigationState.BLIND_NAV:
            # Check pre-pointing
            if self._prepointing_active:
                aligned, timeout = self._prepointing.update(self._current_yaw, timestamp)
                if aligned or timeout:
                    self._prepointing_active = False
                # Chassis stationary during pre-pointing
            else:
                # Move toward waypoint
                waypoint = self._db.get(self._target_waypoint)
                if waypoint:
                    vx, vy = self._blind_nav.get_velocity_toward(
                        self._current_x, self._current_y,
                        waypoint.x, waypoint.y
                    )
                    cmd.linear.x = math.sqrt(vx*vx + vy*vy)
                    cmd.angular.z = calculate_bearing(
                        self._current_x, self._current_y,
                        waypoint.x, waypoint.y
                    ) - self._current_yaw

        elif current_state == NavigationState.SEARCHING:
            cmd, _ = self._searching.get_command(self._current_yaw, timestamp)

        # Publish commands
        self._cmd_vel_pub.publish(cmd)

    def _emergency_stop(self):
        """Emergency stop callback from Safe Mode watchdog."""
        timestamp = rospy.Time.now().to_sec()

        # Force transition to EMERGENCY_STOP
        self._state_machine.transition_to(
            NavigationState.EMERGENCY_STOP,
            "safe_mode_watchdog",
            timestamp
        )

        # Publish zero velocity immediately
        cmd = Twist()
        self._cmd_vel_pub.publish(cmd)

        rospy.logerr("EMERGENCY STOP: Safe Mode watchdog triggered")

    def _quaternion_to_yaw(self, x: float, y: float, z: float, w: float) -> float:
        """Convert quaternion to yaw angle (No-TF).

        Args:
            x, y, z, w: Quaternion components.

        Returns:
            Yaw angle in radians.
        """
        # Yaw = atan2(2.0 * (w*z + x*y), 1.0 - 2.0 * (y*y + z*z))
        siny_cosp = 2.0 * (w * z + x * y)
        cosy_cosp = 1.0 - 2.0 * (y * y + z * z)
        return math.atan2(siny_cosp, cosy_cosp)

    def run(self):
        """Run the node."""
        rospy.spin()


def normalize_angle(angle: float) -> float:
    """Normalize angle to [-pi, pi] range.

    Args:
        angle: Angle in radians.

    Returns:
        Normalized angle.
    """
    while angle > math.pi:
        angle -= 2 * math.pi
    while angle < -math.pi:
        angle += 2 * math.pi
    return angle


def angular_difference(angle1: float, angle2: float) -> float:
    """Calculate smallest signed difference between two angles.

    Args:
        angle1: First angle in radians.
        angle2: Second angle in radians.

    Returns:
        Signed angular difference.
    """
    return normalize_angle(angle1 - angle2)


def calculate_bearing(current_x: float, current_y: float,
                      target_x: float, target_y: float) -> float:
    """Calculate bearing from current position to target (No-TF).

    Args:
        current_x: Current X position.
        current_y: Current Y position.
        target_x: Target X position.
        target_y: Target Y position.

    Returns:
        Bearing angle in radians (-pi to pi).
    """
    dx = target_x - current_x
    dy = target_y - current_y
    return math.atan2(dy, dx)


def main():
    """Main entry point."""
    try:
        node = MissionManagerNode()
        node.run()
    except rospy.ROSInterruptException:
        pass


if __name__ == '__main__':
    main()
