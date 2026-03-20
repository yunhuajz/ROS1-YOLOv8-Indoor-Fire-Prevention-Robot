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
import os
import sys
import threading
import time
from dataclasses import dataclass
from enum import Enum, auto
from pathlib import Path
from typing import Optional, Tuple, List

# Add current directory to path for sibling imports
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

import rospy
from std_msgs.msg import Header, Bool, String, Int16

# Import FireResult with fallback
try:
    from firebot_msgs.msg import FireResult
except ImportError:
    rospy.logwarn("FireResult not found, using fallback dataclass")
    from dataclasses import dataclass as _fire_dataclass
    from typing import Optional as _Optional
    @_fire_dataclass
    class FireResult:
        header: Header = None
        detected: bool = False
        confidence: float = 0.0
        x: float = 0.0
        y: float = 0.0
        z: float = 0.0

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

# Import MissionState from sibling module
try:
    from firebot_navigation.msg import MissionState
except ImportError:
    # Fallback for testing without ROS build
    from dataclasses import dataclass as _dataclass
    @_dataclass
    class MissionState:
        header: Header = None
        state: str = "IDLE"
        progress: float = 0.0
        current_waypoint: int = -1
        blind_distance: float = 0.0
        marker_visible: bool = False
        marker_distance: float = -1.0


class NavigationState(Enum):
    """Navigation state machine states."""
    IDLE = auto()          # 空闲等待指令
    SEARCHING = auto()     # 搜索旋转状态（0.3 rad/s）
    TRACKING = auto()      # 跟踪火源状态
    INSPECTING = auto()    # 近距离检测状态
    EMERGENCY = auto()     # 紧急情况（火源确认）
    PATROLLING = auto()    # 巡逻模式（路径点巡航）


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
        (NavigationState.IDLE, NavigationState.SEARCHING),
        (NavigationState.IDLE, NavigationState.TRACKING),
        (NavigationState.IDLE, NavigationState.EMERGENCY),
        (NavigationState.IDLE, NavigationState.PATROLLING),
        (NavigationState.SEARCHING, NavigationState.TRACKING),
        (NavigationState.SEARCHING, NavigationState.IDLE),
        (NavigationState.SEARCHING, NavigationState.EMERGENCY),
        (NavigationState.TRACKING, NavigationState.INSPECTING),
        (NavigationState.TRACKING, NavigationState.SEARCHING),
        (NavigationState.TRACKING, NavigationState.IDLE),
        (NavigationState.TRACKING, NavigationState.EMERGENCY),
        (NavigationState.INSPECTING, NavigationState.IDLE),
        (NavigationState.INSPECTING, NavigationState.EMERGENCY),
        (NavigationState.INSPECTING, NavigationState.SEARCHING),  # INSPECTING can return to SEARCHING
        (NavigationState.EMERGENCY, NavigationState.IDLE),
        (NavigationState.PATROLLING, NavigationState.IDLE),
        (NavigationState.PATROLLING, NavigationState.INSPECTING),  # ArUco trigger
        (NavigationState.PATROLLING, NavigationState.TRACKING),   # Fire detection during patrol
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
    PITCH_JOINT_NAME = "gimbal_pitch"
    DEFAULT_PITCH_DEG = 20.0  # 默认俯仰角20度
    ON_TARGET_THRESHOLD = 0.087  # 5 degrees in radians

    def __init__(self):
        self._pub = rospy.Publisher(
            '/firebot/gimbal_cmd',
            JointState,
            queue_size=10
        )
        self._current_yaw = 0.0
        self._current_pitch = math.radians(self.DEFAULT_PITCH_DEG)  # 俯仰角转弧度

    def set_gimbal(self, target_yaw: float, target_pitch: Optional[float] = None) -> None:
        """Command gimbal to target yaw and pitch angles.

        Args:
            target_yaw: Target yaw angle in radians.
            target_pitch: Target pitch angle in radians. If None, use default.
        """
        if target_pitch is None:
            target_pitch = self._current_pitch

        msg = JointState()
        msg.header = Header()
        try:
            msg.header.stamp = rospy.Time.now()
        except (AttributeError, TypeError, AssertionError):
            # Fallback for testing without full ROS environment
            pass
        # 同时发送yaw和pitch
        msg.name = [self.YAW_JOINT_NAME, self.PITCH_JOINT_NAME]
        msg.position = [target_yaw, target_pitch]
        msg.velocity = []  # Position control mode
        msg.effort = []
        self._pub.publish(msg)

    def set_yaw(self, target_yaw: float) -> None:
        """Command gimbal to target yaw angle (with default pitch).

        Args:
            target_yaw: Target yaw angle in radians.
        """
        self.set_gimbal(target_yaw, None)

    def set_pitch(self, target_pitch: float) -> None:
        """Set default pitch angle.

        Args:
            target_pitch: Target pitch angle in radians.
        """
        self._current_pitch = target_pitch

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


    def __init__(self):
        """Initialize mission manager node."""
        rospy.init_node('mission_manager', anonymous=True)

        # Import WaypointDatabase from sibling module
        from waypoint_database import WaypointDatabase, Waypoint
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
        # 设置初始俯仰角为20度（转为弧度）
        self._gimbal.set_pitch(math.radians(20.0))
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

        self._fire_detected = False
        self._fire_confidence = 0.0
        self._fire_position: Optional[Tuple[float, float, float]] = None
        self._fire_last_seen_time: Optional[float] = None  # 记录火焰最后检测到的时间
        self._BUZZER_AUTO_STOP_DELAY = 3.0  # 火焰消失后3秒自动停止蜂鸣器
        self._fire_center_x: float = -1.0  # Fire center X from FireResult (for P-control)
        self._fire_center_y: float = -1.0  # Fire center Y from FireResult (for P-control)

        # Odom received flag - prevents watchdog from triggering during startup
        self._odom_received = False

        # EMERGENCY state recovery - requires consecutive checks before auto-recovery
        self._emergency_recovery_count = 0
        self._EMERGENCY_RECOVERY_THRESHOLD = 5  # 需要连续 5 次检查通过

        # Thread safety lock for fire detection
        self._fire_lock = threading.Lock()

        # Patrol state
        self._current_waypoint_index = 0
        self._waypoint_list: List[int] = []
        self._patrol_start_time: Optional[float] = None
        self._WAYPOINT_TIMEOUT = 30.0
        self._patrol_target_waypoint: Optional[int] = None
        self._WAYPOINT_REACHED_THRESHOLD = 0.3
        self._patrol_direction = 1  # 1=正向, -1=反向 (bidirectional patrol)

        # Fire tracking state
        self._TRACKING_SPEED = 0.15  # m/s - slow approach speed
        self._TRACKING_ANGULAR_GAIN = 0.8  # Proportional gain for rotation
        self._INSPECT_DISTANCE_THRESHOLD = 0.45  # REQ-06-04: meters - switch to INSPECTING (LOCKED)
        self._TRACKING_CONFIDENCE_THRESHOLD = 0.6  # REQ-06-04: confidence threshold for TRACKING (LOCKED)
        self._FIRE_LOST_TIMEOUT = 2.0  # seconds - return to SEARCHING if fire lost
        self._last_fire_track_time: Optional[float] = None

        # INSPECTING state machine (A->B->C->D atomic sequence)
        self._inspect_phase = 0  # 0=A, 1=B, 2=C, 3=D
        self._inspect_start_time: Optional[float] = None
        self._INSPECT_GIMBAL_START = math.radians(45)   # A: 云台起始角度
        self._INSPECT_GIMBAL_END = math.radians(135)    # B: 云台结束角度
        self._INSPECT_CHASSIS_ROTATION = math.pi        # D: 底盘180°转向
        self._INSPECT_PHASE_A_DURATION = 1.0  # A phase duration (stabilize gimbal)
        self._INSPECT_PHASE_B_DURATION = 2.0  # B phase duration (scan)
        self._INSPECT_PHASE_C_DURATION = 1.0  # C phase duration (wait for result)
        self._inspect_initial_yaw: Optional[float] = None  # Store initial yaw for Phase D
        self._inspect_target_yaw: Optional[float] = None   # Target yaw for Phase D rotation

        # Publishers
        self._cmd_vel_pub = rospy.Publisher(
            '/cmd_vel',
            Twist,
            queue_size=10
        )
        self._buzzer_pub = rospy.Publisher(
            '/Buzzer',
            Bool,
            queue_size=10,
            latch=True  # 添加latch确保订阅者能收到最新消息
        )
        # 备用：某些驱动层可能期望Int类型
        self._buzzer_int_pub = rospy.Publisher(
            '/BuzzerInt',
            Int16,
            queue_size=10,
            latch=True
        )
        self._gimbal_pub = rospy.Publisher(
            '/firebot/gimbal_cmd',
            JointState,
            queue_size=10
        )
        self._status_pub = rospy.Publisher(
            '/firebot/mission_status',
            MissionState,
            queue_size=10
        )

        # Subscribers
        self._odom_sub = rospy.Subscriber(
            '/firebot/odom_corrected',
            Odometry,
            self._odom_callback
        )
        # 火源检测结果订阅
        self._fire_sub = rospy.Subscriber(
            '/firebot/detection_result',
            FireResult,
            self._fire_callback
        )
        # 模式指令订阅
        self._mode_sub = rospy.Subscriber(
            '/firebot/mode_cmd',
            String,
            self._mode_callback
        )

        # Load initial waypoint
        waypoints = self._db.get_all()
        if waypoints:
            self._target_waypoint = min(waypoints.keys())
            rospy.loginfo(f"Loaded waypoint {self._target_waypoint}")

        # Watchdog will start after first odom message (prevents startup trigger)
        # See: https://github.com/anthropics/claude-code/issues/xxx

        rospy.loginfo("Mission manager node initialized")

    def _odom_callback(self, msg: Odometry):
        """Process odometry updates.

        Args:
            msg: Odometry message from odom_correction.
        """
        # Start watchdog on first odom message (prevents startup trigger)
        if not self._odom_received:
            self._odom_received = True
            self._watchdog.start()
            rospy.loginfo("First odom received, watchdog started")
            # Initialize buzzer to OFF
            self._set_buzzer(False)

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

        """Process fire detection results - 安全闭环（关键）.

        Args:
            msg: FireResult message from fire detection node.
        """
        with self._fire_lock:
            self._fire_detected = msg.fire_detected
            self._fire_confidence = msg.confidence
            self._fire_position = (msg.position.x, msg.position.y, msg.position.z)
            self._fire_center_x = msg.center_x
            self._fire_center_y = msg.center_y

        if msg.fire_detected:
            rospy.logwarn(f"Fire detected! Confidence: {msg.confidence:.2f}")
            rospy.logwarn(f"Fire position: ({msg.position.x:.2f}, {msg.position.y:.2f}, {msg.position.z:.2f})")

            # 记录火焰最后检测到的时间
            self._fire_last_seen_time = rospy.Time.now().to_sec()

            timestamp = rospy.Time.now().to_sec()
            current_state = self._state_machine.state

            # State transition logic based on current state
            if current_state == NavigationState.EMERGENCY:
                # Already in EMERGENCY - keep alarming
                pass

            elif current_state == NavigationState.INSPECTING:
                # In INSPECTING - fire still visible, trigger EMERGENCY
                success = self._state_machine.transition_to(
                    NavigationState.EMERGENCY,
                    "fire_confirmed_inspecting",
                    timestamp
                )
                if success:
                    self._set_buzzer(True)
                    rospy.logerr("INSPECTING→EMERGENCY: fire confirmed at close range")

            elif current_state == NavigationState.TRACKING:
                # In TRACKING - keep tracking, don't change state here
                # State transition is handled in _publish_commands based on distance
                pass

            elif current_state == NavigationState.SEARCHING:
                # In SEARCHING - transition to TRACKING to approach fire
                success = self._state_machine.transition_to(
                    NavigationState.TRACKING,
                    "fire_detected_searching",
                    timestamp
                )
                if success:
                    rospy.logwarn("SEARCHING→TRACKING: fire detected, approaching for inspection")
                    self._last_fire_track_time = timestamp

            elif current_state == NavigationState.IDLE:
                # In IDLE - transition to TRACKING (fire found unexpectedly)
                success = self._state_machine.transition_to(
                    NavigationState.TRACKING,
                    "fire_detected_idle",
                    timestamp
                )
                if success:
                    rospy.logwarn("IDLE→TRACKING: fire detected unexpectedly")
                    self._last_fire_track_time = timestamp

            elif current_state == NavigationState.PATROLLING:
                # In PATROLLING - transition to TRACKING (fire found during patrol)
                success = self._state_machine.transition_to(
                    NavigationState.TRACKING,
                    "fire_detected_patrol",
                    timestamp
                )
                if success:
                    rospy.logwarn("PATROLLING→TRACKING: fire detected during patrol")
                    self._last_fire_track_time = timestamp

    def _mode_callback(self, msg: String):
        """Process mode command - 模式对齐.

        Args:
            msg: String message containing mode command.
        """
        cmd = msg.data.strip().lower()
        timestamp = rospy.Time.now().to_sec()
        current_state = self._state_machine.state

        rospy.loginfo(f"Received mode command: '{cmd}', current state: {current_state.name}")

        if cmd == "start":
            # 收到 "start" 指令后，如果当前是IDLE状态，切换到SEARCHING
            if current_state == NavigationState.IDLE:
                success = self._state_machine.transition_to(
                    NavigationState.SEARCHING,
                    "mode_start_cmd",
                    timestamp
                )
                if success:
                    self._searching.start(self._current_yaw, timestamp)
                    rospy.loginfo("State transitioned to SEARCHING - start command received")
                else:
                    rospy.logwarn("Failed to transition to SEARCHING")
            else:
                rospy.logwarn(f"Cannot start from state {current_state.name}, must be IDLE")

        elif cmd == "stop":
            # 收到 "stop" 指令后，切换到IDLE并停止所有运动
            if current_state != NavigationState.IDLE:
                success = self._state_machine.transition_to(
                    NavigationState.IDLE,
                    "mode_stop_cmd",
                    timestamp
                )
                if success:
                    rospy.loginfo("State transitioned to IDLE - stop command received")
                else:
                    rospy.logwarn(f"Failed to transition to IDLE from {current_state}")

            # 停止所有运动
            stop_cmd = Twist()
            self._cmd_vel_pub.publish(stop_cmd)
            rospy.loginfo("All motion stopped - stop command received")

            # 关闭蜂鸣器
            self._set_buzzer(False)
            rospy.loginfo("Buzzer deactivated - stop command received")

        elif cmd == "patrol":
            # 收到 "patrol" 指令后，启动路径点巡逻
            if current_state == NavigationState.IDLE:
                # Load all waypoints
                all_waypoints = self._db.get_all()
                if not all_waypoints:
                    rospy.logwarn("No waypoints available for patrol")
                    return

                # Sort waypoint IDs
                self._waypoint_list = sorted(all_waypoints.keys())
                self._current_waypoint_index = 0
                self._patrol_target_waypoint = self._waypoint_list[0]
                self._patrol_start_time = timestamp

                success = self._state_machine.transition_to(
                    NavigationState.PATROLLING,
                    "mode_patrol_cmd",
                    timestamp
                )
                if success:
                    rospy.loginfo(f"Started patrol through {len(self._waypoint_list)} waypoints")
                else:
                    rospy.logwarn("Failed to transition to PATROLLING")
            else:
                rospy.logwarn(f"Cannot patrol from state {current_state.name}, must be IDLE")

        else:
            rospy.logwarn(f"Unknown mode command: '{cmd}', expected 'start', 'stop', or 'patrol'")

    def _check_buzzer_timeout(self, current_time: float) -> None:
        """Check if buzzer should be turned off after fire timeout.

        Stops the buzzer 3 seconds after the last fire detection.

        Args:
            current_time: Current timestamp in seconds.
        """
        if (self._fire_detected is False and
                self._fire_last_seen_time is not None and
                current_time - self._fire_last_seen_time > self._BUZZER_AUTO_STOP_DELAY):

            # Turn off buzzer
            self._set_buzzer(False)
            rospy.loginfo("Buzzer auto-stopped after fire timeout")
            self._fire_last_seen_time = None  # Reset to prevent repeated calls

    def _move_to_next_waypoint(self, timestamp: float) -> None:
        """Move to next waypoint in bidirectional patrol sequence.

        Implements 0-1-2 closed loop patrol:
        - Forward: 0 -> 1 -> 2 -> ... -> last
        - Backward: last -> ... -> 2 -> 1 -> 0
        - Infinite loop

        Args:
            timestamp: Current timestamp.
        """
        next_index = self._current_waypoint_index + self._patrol_direction

        # Check boundaries and reverse direction
        if next_index >= len(self._waypoint_list):
            # Reached end - reverse direction
            next_index = len(self._waypoint_list) - 2  # Go to second-to-last
            self._patrol_direction = -1  # Switch to backward
            rospy.loginfo("Patrol: Reached end, reversing direction")
        elif next_index < 0:
            # Reached start - reverse direction
            next_index = 1  # Go to second waypoint
            self._patrol_direction = 1  # Switch to forward
            rospy.loginfo("Patrol: Reached start, reversing direction")

        # Ensure index is within bounds
        next_index = max(0, min(next_index, len(self._waypoint_list) - 1))

        self._current_waypoint_index = next_index
        self._patrol_target_waypoint = self._waypoint_list[self._current_waypoint_index]
        self._patrol_start_time = timestamp  # Reset timeout for new waypoint

        direction_str = "forward" if self._patrol_direction > 0 else "backward"
        rospy.loginfo(f"Patrol: Moving to waypoint {self._patrol_target_waypoint} (index {next_index}, {direction_str})")

    def _update_state_machine(self):
        """Evaluate and execute state transitions."""
        timestamp = rospy.Time.now().to_sec()
        current_state = self._state_machine.state

        # Check buzzer timeout (fire消失后3秒自动停止)
        self._check_buzzer_timeout(timestamp)

        # Check Safe Mode first (highest priority) - only if not in EMERGENCY
        if current_state != NavigationState.EMERGENCY:
            if not self._watchdog.is_safe and current_state != NavigationState.IDLE:
                self._state_machine.transition_to(
                    NavigationState.IDLE,
                    "safe_mode_timeout",
                    timestamp
                )
                rospy.logerr("Safe Mode timeout - transitioning to IDLE")
                return

        # State transition logic
        if current_state == NavigationState.IDLE:
            # IDLE状态等待指令，不自动转换
            pass

        elif current_state == NavigationState.SEARCHING:
            # SEARCHING状态下持续旋转搜索
            # 转换到TRACKING的逻辑在火源检测回调中处理
            # 检查是否完成360°搜索
            _, is_complete = self._searching.get_command(self._current_yaw, timestamp)
            if is_complete:
                rospy.loginfo("360° search completed, returning to IDLE")
                self._state_machine.transition_to(
                    NavigationState.IDLE,
                    "search_complete",
                    timestamp
                )

        elif current_state == NavigationState.TRACKING:
            # 跟踪火源状态
            # 转换到INSPECTING或EMERGENCY的逻辑在火源检测回调中处理
            pass

        elif current_state == NavigationState.INSPECTING:
            # 近距离检测状态
            # 转换到EMERGENCY的逻辑在火源检测回调中处理
            pass

        elif current_state == NavigationState.EMERGENCY:
            # 检查是否可以恢复（里程计正常 + 无火焰检测）
            if self._watchdog.is_safe and not self._fire_detected:
                self._emergency_recovery_count += 1
                if self._emergency_recovery_count >= self._EMERGENCY_RECOVERY_THRESHOLD:
                    # 连续 N 次检查通过，退出 EMERGENCY
                    success = self._state_machine.transition_to(
                        NavigationState.IDLE,
                        "emergency_recovered",
                        timestamp
                    )
                    if success:
                        rospy.loginfo("EMERGENCY: Recovered after %d checks, transitioning to IDLE",
                                      self._emergency_recovery_count)
                        self._set_buzzer(False)
                    self._emergency_recovery_count = 0
            else:
                # 条件不满足，重置计数
                if self._emergency_recovery_count > 0:
                    rospy.logdebug("EMERGENCY: Recovery count reset (was %d)",
                                   self._emergency_recovery_count)
                self._emergency_recovery_count = 0

        elif current_state == NavigationState.PATROLLING:
            # 巡逻状态处理
            if self._patrol_target_waypoint is None:
                # Patrol complete
                rospy.loginfo("Patrol complete - all waypoints visited")
                self._state_machine.transition_to(
                    NavigationState.IDLE,
                    "patrol_complete",
                    timestamp
                )
                return

            # Check waypoint timeout
            if self._patrol_start_time is not None:
                elapsed = timestamp - self._patrol_start_time
                if elapsed > self._WAYPOINT_TIMEOUT * len(self._waypoint_list):
                    rospy.logwarn("Patrol timeout - returning to IDLE")
                    self._state_machine.transition_to(
                        NavigationState.IDLE,
                        "patrol_timeout",
                        timestamp
                    )
                    return

            # Get current target waypoint
            waypoint = self._db.get(self._patrol_target_waypoint)
            if waypoint is None:
                rospy.logerr(f"Waypoint {self._patrol_target_waypoint} not found")
                self._move_to_next_waypoint(timestamp)
                return

            # Check if reached waypoint
            dx = waypoint.x - self._current_x
            dy = waypoint.y - self._current_y
            distance = math.sqrt(dx * dx + dy * dy)

            if distance < self._WAYPOINT_REACHED_THRESHOLD:
                # Waypoint reached - move to next
                rospy.loginfo(f"Waypoint {self._patrol_target_waypoint} reached")
                self._move_to_next_waypoint(timestamp)

    def _publish_commands(self):
        """Calculate and publish control commands based on current state."""
        timestamp = rospy.Time.now().to_sec()
        current_state = self._state_machine.state

        cmd = Twist()

        if current_state == NavigationState.IDLE:
            # 空闲等待指令 - 停止运动
            pass  # cmd already zero

        elif current_state == NavigationState.SEARCHING:
            # 搜索旋转状态 - 0.3 rad/s, No-TF计算
            cmd, _ = self._searching.get_command(self._current_yaw, timestamp)
            rospy.loginfo_throttle(1.0, f"SEARCHING: angular.z = {cmd.angular.z:.2f} rad/s")

        elif current_state == NavigationState.TRACKING:
            # 跟踪火源状态 - Image-based visual servo with P-control
            # REQ-06-04: Use marker_center_x for angular control
            IMAGE_CENTER_X = 320  # Assuming 640x480 resolution
            TRACKING_P_GAIN = 0.002  # P-control gain for angular velocity

            with self._fire_lock:
                fire_detected = self._fire_detected
                fire_pos = self._fire_position

            if fire_detected and fire_pos is not None:
                self._last_fire_track_time = timestamp
                fire_x, fire_y, _ = fire_pos

                # Calculate distance to fire for INSPECTING transition
                dx = fire_x - self._current_x
                dy = fire_y - self._current_y
                distance = math.sqrt(dx * dx + dy * dy)

                # REQ-06-04: Check both distance AND confidence thresholds (LOCKED)
                if distance < self._INSPECT_DISTANCE_THRESHOLD and self._fire_confidence >= self._TRACKING_CONFIDENCE_THRESHOLD:
                    # Transition to INSPECTING
                    success = self._state_machine.transition_to(
                        NavigationState.INSPECTING,
                        "fire_close_enough",
                        timestamp
                    )
                    if success:
                        rospy.loginfo(f"TRACKING→INSPECTING: distance={distance:.2f}m, confidence={self._fire_confidence:.2f}")
                        # Initialize INSPECTING state machine
                        self._inspect_phase = 0
                        self._inspect_start_time = timestamp
                        self._inspect_initial_yaw = self._current_yaw
                else:
                    # P-control: angular velocity based on fire center X deviation
                    # positive error = fire left of center = turn left (negative angular.z)
                    # negative error = fire right of center = turn right (positive angular.z)
                    center_error = IMAGE_CENTER_X - self._fire_center_x
                    cmd.angular.z = TRACKING_P_GAIN * center_error

                    # Approach fire with constant speed
                    cmd.linear.x = self._TRACKING_SPEED

                    rospy.loginfo_throttle(
                        0.5,
                        f"TRACKING: P-control, center_err={center_error:.0f}px, ang_vel={cmd.angular.z:.3f}rad/s, dist={distance:.2f}m"
                    )
            else:
                # Fire not detected - check timeout
                if self._last_fire_track_time is not None:
                    elapsed = timestamp - self._last_fire_track_time
                    if elapsed > self._FIRE_LOST_TIMEOUT:
                        rospy.logwarn(f"TRACKING: fire lost for {elapsed:.1f}s, returning to SEARCHING")
                        self._state_machine.transition_to(
                            NavigationState.SEARCHING,
                            "fire_lost_timeout",
                            timestamp
                        )
                        self._searching.start(self._current_yaw, timestamp)

        elif current_state == NavigationState.INSPECTING:
            # 近距离检测状态 - A->B->C->D->E->F->G atomic sequence (v6.1)
            # Phase A: Gimbal 45° (stabilize)
            # Phase B: Gimbal 135° (scan)
            # Phase C: Chassis 180° rotation
            # Phase D: Gimbal secondary scan 135°->45°
            # Phase E: Update target ID
            # Phase F: Kickstart - forward at 0.2 m/s for 0.8s
            # Phase G: State unlock (return to TRACKING or EMERGENCY)

            if self._inspect_start_time is None:
                self._inspect_start_time = timestamp
                self._inspect_phase = 0
                self._inspect_initial_yaw = self._current_yaw
                rospy.loginfo("INSPECTING: Starting A->B->C->D->E->F->G sequence v6.1")

            elapsed = timestamp - self._inspect_start_time

            if self._inspect_phase == 0:
                # Phase A: Set gimbal to 45° for 1.0s (stabilize)
                self._gimbal.set_yaw(self._INSPECT_GIMBAL_START)
                rospy.loginfo_throttle(0.5, f"INSPECTING Phase A: Gimbal to 45° (stabilize), elapsed={elapsed:.1f}s")

                if elapsed >= self._INSPECT_PHASE_A_DURATION:
                    self._inspect_phase = 1
                    self._inspect_start_time = timestamp  # Reset timer for Phase B
                    rospy.loginfo("INSPECTING: Phase A complete, moving to Phase B")

            elif self._inspect_phase == 1:
                # Phase B: Gimbal scan to 135° for 2.0s (primary scan)
                self._gimbal.set_yaw(self._INSPECT_GIMBAL_END)
                rospy.loginfo_throttle(0.5, f"INSPECTING Phase B: Gimbal scan 45°->135°, elapsed={elapsed:.1f}s")

                if elapsed >= self._INSPECT_PHASE_B_DURATION:
                    self._inspect_phase = 2
                    self._inspect_start_time = timestamp  # Reset timer for Phase C
                    rospy.loginfo("INSPECTING: Phase B complete, moving to Phase C")

            elif self._inspect_phase == 2:
                # Phase C: Chassis 180° rotation
                if not hasattr(self, '_inspect_target_yaw') or self._inspect_target_yaw is None:
                    self._inspect_target_yaw = normalize_angle(self._inspect_initial_yaw + self._INSPECT_CHASSIS_ROTATION)

                yaw_error = normalize_angle(self._inspect_target_yaw - self._current_yaw)

                if abs(yaw_error) > 0.1:  # More than ~5.7 degrees to go
                    cmd.angular.z = 0.5 * yaw_error  # Proportional rotation
                    rospy.loginfo_throttle(0.5,
                        f"INSPECTING Phase C: Rotating chassis 180°, yaw_err={math.degrees(yaw_error):.1f}°")
                else:
                    # Rotation complete - move to Phase D
                    self._inspect_phase = 3
                    self._inspect_start_time = timestamp  # Reset timer for Phase D
                    rospy.loginfo("INSPECTING: Phase C complete, moving to Phase D")

            elif self._inspect_phase == 3:
                # Phase D: Gimbal secondary scan 135°->45° for 2.0s
                self._gimbal.set_yaw(self._INSPECT_GIMBAL_START)
                rospy.loginfo_throttle(0.5, f"INSPECTING Phase D: Gimbal scan 135°->45° (secondary), elapsed={elapsed:.1f}s")

                if elapsed >= self._INSPECT_PHASE_D_DURATION:
                    self._inspect_phase = 4
                    self._inspect_start_time = timestamp  # Reset timer for Phase E
                    rospy.loginfo("INSPECTING: Phase D complete, moving to Phase E")

            elif self._inspect_phase == 4:
                # Phase E: Update target ID
                rospy.loginfo_throttle(0.5, f"INSPECTING Phase E: Update target ID, elapsed={elapsed:.1f}s")

                # Update the inspection target (increment counter for multi-target scenarios)
                self._inspect_target_id = getattr(self, '_inspect_target_id', 0) + 1
                rospy.loginfo(f"INSPECTING: Updated target ID to {self._inspect_target_id}")

                # Move to Phase F immediately
                self._inspect_phase = 5
                self._inspect_start_time = timestamp  # Reset timer for Phase F

            elif self._inspect_phase == 5:
                # Phase F: Kickstart - 0.8s forward at 0.2 m/s
                rospy.loginfo_throttle(0.5, f"INSPECTING Phase F: Kickstart forward, elapsed={elapsed:.1f}s")

                # Forward movement at 0.2 m/s
                cmd.linear.x = self._INSPECT_KICKSTART_SPEED

                if elapsed >= self._INSPECT_PHASE_F_DURATION:
                    self._inspect_phase = 6
                    self._inspect_start_time = timestamp  # Reset timer for Phase G
                    rospy.loginfo("INSPECTING: Phase F complete, moving to Phase G")

            elif self._inspect_phase == 6:
                # Phase G: State unlock - check fire status and return to TRACKING or EMERGENCY
                rospy.loginfo_throttle(0.5, f"INSPECTING Phase G: State unlock, elapsed={elapsed:.1f}s")

                with self._fire_lock:
                    fire_detected = self._fire_detected
                    fire_pos = self._fire_position

                if fire_detected and fire_pos is not None:
                    # Fire confirmed - transition to EMERGENCY
                    self._state_machine.transition_to(
                        NavigationState.EMERGENCY,
                        "fire_confirmed_phase_g",
                        timestamp
                    )
                    self._set_buzzer(True)
                    rospy.logerr("INSPECTING→EMERGENCY: Fire confirmed during Phase G")
                else:
                    # No fire - return to TRACKING to continue search
                    self._state_machine.transition_to(
                        NavigationState.TRACKING,
                        "inspection_complete_no_fire",
                        timestamp
                    )
                    rospy.loginfo("INSPECTING→TRACKING: Inspection complete, no fire confirmed")

        elif current_state == NavigationState.EMERGENCY:
            # 紧急情况 - 全零速度
            rospy.loginfo_throttle(1.0, "EMERGENCY: emergency stop active")
            pass  # cmd already zero

        elif current_state == NavigationState.PATROLLING:
            # 巡逻状态 - 导航到当前路径点
            if self._patrol_target_waypoint is not None:
                waypoint = self._db.get(self._patrol_target_waypoint)
                if waypoint:
                    # Calculate velocity toward waypoint
                    dx = waypoint.x - self._current_x
                    dy = waypoint.y - self._current_y
                    distance = math.sqrt(dx * dx + dy * dy)

                    if distance > 0.1:
                        # Calculate target angle
                        target_yaw = math.atan2(dy, dx)
                        yaw_error = normalize_angle(target_yaw - self._current_yaw)

                        # Simple control: forward velocity with rotation correction
                        cmd.linear.x = min(0.2, distance)  # max 0.2 m/s
                        cmd.angular.z = 0.5 * yaw_error  # proportional rotation control

                        rospy.loginfo_throttle(
                            1.0,
                            f"PATROLLING: waypoint {self._patrol_target_waypoint}, "
                            f"dist={distance:.2f}m, yaw_err={math.degrees(yaw_error):.1f}deg"
                        )

        # Publish commands
        self._cmd_vel_pub.publish(cmd)

        # Publish mission status for web dashboard
        self._publish_mission_status()

    def _set_buzzer(self, on: bool):
        """Set buzzer state.

        Args:
            on: True to activate buzzer, False to deactivate.
        """
        buzzer_msg = Bool()
        buzzer_msg.data = on
        self._buzzer_pub.publish(buzzer_msg)

        try:
            buzzer_int_msg = Int16()
            buzzer_int_msg.data = 1 if on else 0
            self._buzzer_int_pub.publish(buzzer_int_msg)
        except Exception:
            pass

    def _publish_mission_status(self):
        """Publish current mission state to /firebot/mission_status.

        Publishes MissionState message with:
        - state: Current navigation state name
        - progress: Task progress (0.0-1.0)
        - current_waypoint: Target waypoint ID (-1 if none)
        - blind_distance: Accumulated blind navigation distance
        - marker_visible: Whether marker is detected
        - marker_distance: Last known marker distance
        """
        msg = MissionState()
        msg.header = Header()
        try:
            msg.header.stamp = rospy.Time.now()
            msg.header.frame_id = "map"
        except (AttributeError, TypeError, AssertionError):
            pass

        current_state = self._state_machine.state

        # State name (map NavigationState enum to string)
        msg.state = current_state.name

        # Progress calculation based on current state
        if current_state == NavigationState.SEARCHING:
            # Progress based on accumulated rotation
            msg.progress = min(1.0, self._searching._accumulated_rotation / (2 * math.pi))
        elif current_state == NavigationState.PATROLLING and self._patrol_target_waypoint is not None:
            # Progress through waypoint list
            msg.progress = self._current_waypoint_index / max(1, len(self._waypoint_list))
        else:
            msg.progress = 0.0

        # Current waypoint
        if current_state == NavigationState.PATROLLING:
            msg.current_waypoint = self._patrol_target_waypoint if self._patrol_target_waypoint else -1
        else:
            msg.current_waypoint = self._target_waypoint if self._target_waypoint else -1

        # Blind navigation distance
        if self._blind_nav._state is not None:
            msg.blind_distance = self._blind_nav._state.accumulated_distance
        else:
            msg.blind_distance = 0.0

        # Marker visibility (ArUco removed - always false)
        msg.marker_visible = False

        # Marker distance (ArUco removed - always -1)
        msg.marker_distance = -1.0

        self._status_pub.publish(msg)

    def _emergency_stop(self):
        """Emergency stop callback from Safe Mode watchdog."""
        timestamp = rospy.Time.now().to_sec()

        # Force transition to EMERGENCY
        self._state_machine.transition_to(
            NavigationState.EMERGENCY,
            "safe_mode_watchdog",
            timestamp
        )

        # Publish zero velocity immediately
        cmd = Twist()
        self._cmd_vel_pub.publish(cmd)

        # Activate buzzer
        self._set_buzzer(True)

        rospy.logerr("EMERGENCY: Safe Mode watchdog triggered - stopping robot and activating buzzer")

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
