# Phase 3: Spatial Memory - Research

**Researched:** 2026-03-14
**Domain:** ROS Navigation, State Machines, YAML Persistence, Gimbal Control, No-TF Transforms
**Confidence:** HIGH

## Summary

This research covers the implementation patterns for Phase 3's spatial memory system, focusing on waypoint persistence, blind navigation with state machine recovery, and safe mode integration. The phase implements a mission_manager.py node that serves as the central navigation intelligence.

**Key Technical Decisions:**
1. **YAML Atomic Writes**: Using tempfile + os.rename pattern for crash-safe database updates
2. **State Machine**: Python enum with explicit transition guards (not external libraries)
3. **No-TF Transforms**: Pure algebraic projection using atan2 for bearing calculations
4. **Gimbal Control**: sensor_msgs/JointState for position commands on yaw joint
5. **Safe Mode**: 500ms watchdog timer on /firebot/odom_corrected topic

**Primary recommendation:** Implement as single mission_manager.py node with internal state machine, atomic YAML I/O via pathlib, and integrated Safe Mode watchdog that triggers emergency brake on all states.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- **Waypoint Database Location**: `src/fire_analyzer/data/waypoint_database.yaml`
- **Waypoint Format**: `{id: {x: float, y: float, yaw: float, timestamp: float}}`
- **Concurrency Model**: Single-node exclusive write (mission_manager.py only), read-only for other nodes
- **Atomic Write Strategy**: Write .tmp → validate → rename to .yaml
- **Blind Navigation Speed**: 0.15 m/s (hardcoded)
- **Blind Distance Fuse**: 1.0m maximum before forced SEARCHING
- **Pre-pointing**: Fully decoupled - gimbal rotates first, chassis stationary until aligned
- **SEARCHING Mode**: Stop-Scan with 360° rotation at 0.3 rad/s (~17°/s)
- **Gimbal On-Target Threshold**: ±5° (configurable but default locked)
- **Safe Mode Trigger**: /firebot/odom_corrected silent for >500ms
- **No-TF Architecture**: No tf2_ros imports, algebraic transforms only
- **Python Shebang**: `#!/usr/bin/env python3.8`

### Claude's Discretion
- Node file organization within src/firebot_navigation/
- State machine implementation (enum vs constants)
- Gimbal control interface (topic naming, message type)
- Logging verbosity for state transitions
- Configurable timeouts and thresholds (with documented defaults)

### Deferred Ideas (OUT OF SCOPE)
- Dynamic speed adjustment based on obstacle proximity
- Multi-waypoint path planning with spline interpolation
- SLAM integration for drift correction
- Predictive marker tracking (Kalman filter)
- Collaborative navigation (multi-robot)
- Adaptive SEARCHING patterns based on historical marker locations
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| NAV-06 | Waypoint persistence in YAML format | Atomic write pattern with tempfile + os.rename; single-writer design |
| NAV-07 | Blind navigation (0.5-1m dead reckoning) on marker loss | State machine BLIND_NAV state; 0.15 m/s cap; odometry accumulation |
| NAV-08 | SEARCHING state recovery (rotate to reacquire markers) | Stop-Scan pattern; 360° rotation at 0.3 rad/s; state transition guards |
| NAV-09 | Pre-pointing for smooth waypoint transitions | Algebraic bearing calculation via atan2; JointState gimbal commands |
| INF-08 | Safe Mode trigger on communication loss | 500ms watchdog timer; emergency brake on all states |
</phase_requirements>

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| PyYAML | 5.4+ | YAML waypoint database | ROS standard, safe_load available |
| pathlib | Built-in (Python 3.6+) | Atomic file operations | Modern Python, tempdir support |
| enum | Built-in (Python 3.4+) | State machine definition | Type-safe, iterable, comparable |
| dataclasses | Built-in (Python 3.7+) | Waypoint data structures | Immutable support, serialization |
| geometry_msgs | ROS Melodic/Humble | cmd_vel publishing | Standard ROS message type |
| sensor_msgs | ROS Melodic/Humble | JointState for gimbal | Standard ROS message type |
| std_msgs | ROS Melodic/Humble | Header timestamps | Standard ROS message type |
| nav_msgs | ROS Melodic/Humble | Odometry input | Standard ROS message type |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| tempfile | Built-in | Atomic write temp files | All YAML writes |
| json | Built-in | Validation fallback | Schema checking |
| threading.Timer | Built-in | Safe Mode watchdog | 500ms timeout detection |
| math | Built-in | Algebraic transforms | No-TF coordinate math |

### ROS Message Types
| Message | Package | Usage |
|---------|---------|-------|
| Odometry | nav_msgs | Input from /firebot/odom_corrected |
| MarkerDetection | firebot_navigation | Input from aruco_locator.py |
| Twist | geometry_msgs | Output to /firebot/cmd_vel |
| JointState | sensor_msgs | Output to /firebot/gimbal_cmd |
| String | std_msgs | Output to /firebot/mission_status |

**Installation:**
```bash
# ROS packages (already installed)
# python3-yaml for PyYAML
# No additional pip packages required
```

## Architecture Patterns

### Recommended Project Structure
```
src/firebot_navigation/
├── nodes/
│   ├── __init__.py
│   ├── odom_correction.py      # Phase 2 - provides /firebot/odom_corrected
│   ├── aruco_locator.py        # Phase 2 - provides /firebot/marker_detection
│   └── mission_manager.py      # Phase 3 - central navigation intelligence
├── msg/
│   └── MarkerDetection.msg     # Phase 2 - marker detection message
├── launch/
│   └── navigation.launch       # Phase 2 - node orchestration
└── data/
    └── waypoint_database.yaml  # Phase 3 - persistent storage
```

### Pattern 1: Atomic YAML Write (NAV-06)
**What:** Crash-safe file writing using temp file + atomic rename
**When to use:** All database mutations to prevent corruption

**Implementation:**
```python
# Source: Python pathlib docs + atomic file operation patterns
import os
import tempfile
from pathlib import Path
import yaml

def save_waypoints_atomic(waypoints: dict, db_path: Path) -> None:
    """Save waypoints with atomic write to prevent corruption."""
    # Write to temp file in same directory for atomic rename
    temp_path = db_path.with_suffix('.yaml.tmp')

    # Serialize to YAML
    yaml_content = yaml.safe_dump(waypoints, default_flow_style=False)

    # Write to temp file
    temp_path.write_text(yaml_content, encoding='utf-8')

    # Atomic rename (POSIX guarantees this is atomic)
    os.replace(temp_path, db_path)
```

**Key points:**
- Use `os.replace()` (Python 3.3+) - atomic on POSIX
- Temp file in same filesystem for rename to work
- `safe_dump` prevents arbitrary code execution
- Validation before rename optional but recommended

### Pattern 2: State Machine with Enum (NAV-07, NAV-08)
**What:** Explicit state definition with guarded transitions
**When to use:** Complex state logic with entry/exit actions

**Implementation:**
```python
# Source: Python enum documentation + state machine patterns
from enum import Enum, auto
from dataclasses import dataclass
from typing import Optional

class NavigationState(Enum):
    """Navigation state machine states."""
    IDLE = auto()
    VISUAL_TRACKING = auto()  # Following marker
    BLIND_NAV = auto()        # Dead reckoning
    SEARCHING = auto()        # 360° scan
    EMERGENCY_STOP = auto()   # Safe Mode triggered

@dataclass(frozen=True)
class StateTransition:
    """Immutable state transition record."""
    from_state: NavigationState
    to_state: NavigationState
    trigger: str
    timestamp: float

class NavigationStateMachine:
    """State machine with transition guards."""

    # Valid transitions: (from_state, to_state)
    VALID_TRANSITIONS = {
        (NavigationState.IDLE, NavigationState.VISUAL_TRACKING),
        (NavigationState.VISUAL_TRACKING, NavigationState.BLIND_NAV),
        (NavigationState.VISUAL_TRACKING, NavigationState.SEARCHING),
        (NavigationState.BLIND_NAV, NavigationState.VISUAL_TRACKING),
        (NavigationState.BLIND_NAV, NavigationState.SEARCHING),
        (NavigationState.SEARCHING, NavigationState.VISUAL_TRACKING),
        (NavigationState.SEARCHING, NavigationState.IDLE),  # Timeout
        # Safe Mode can trigger from ANY state
        (NavigationState.IDLE, NavigationState.EMERGENCY_STOP),
        (NavigationState.VISUAL_TRACKING, NavigationState.EMERGENCY_STOP),
        (NavigationState.BLIND_NAV, NavigationState.EMERGENCY_STOP),
        (NavigationState.SEARCHING, NavigationState.EMERGENCY_STOP),
    }

    def __init__(self):
        self._state = NavigationState.IDLE
        self._history: list[StateTransition] = []

    @property
    def state(self) -> NavigationState:
        return self._state

    def transition_to(self, new_state: NavigationState,
                      trigger: str, timestamp: float) -> bool:
        """Attempt state transition. Returns True if successful."""
        transition = (self._state, new_state)

        if transition not in self.VALID_TRANSITIONS:
            return False

        self._history.append(
            StateTransition(self._state, new_state, trigger, timestamp)
        )
        self._state = new_state
        return True
```

### Pattern 3: No-TF Coordinate Transforms (NAV-09)
**What:** Algebraic projection without tf2_ros
**When to use:** Required per project constraints

**Implementation:**
```python
# Source: odometry correction patterns + trigonometry
import math

def calculate_bearing(current_x: float, current_y: float,
                      target_x: float, target_y: float) -> float:
    """Calculate bearing from current position to target.

    Returns angle in radians (-pi to pi), where 0 is +x axis.
    """
    dx = target_x - current_x
    dy = target_y - current_y
    return math.atan2(dy, dx)

def normalize_angle(angle: float) -> float:
    """Normalize angle to [-pi, pi] range."""
    while angle > math.pi:
        angle -= 2 * math.pi
    while angle < -math.pi:
        angle += 2 * math.pi
    return angle

def angular_difference(angle1: float, angle2: float) -> float:
    """Calculate smallest signed difference between two angles."""
    diff = normalize_angle(angle1 - angle2)
    return diff

def is_aligned(current_yaw: float, target_yaw: float,
               threshold: float = 0.087) -> bool:  # 5 degrees
    """Check if current yaw is within threshold of target."""
    return abs(angular_difference(current_yaw, target_yaw)) < threshold
```

### Pattern 4: Safe Mode Watchdog (INF-08)
**What:** Timeout-based safety system for communication loss
**When to use:** All states must respect 500ms odom silence

**Implementation:**
```python
# Source: ROS watchdog patterns + threading.Timer
import threading
import rospy

class SafeModeWatchdog:
    """500ms watchdog for /firebot/odom_corrected topic."""

    TIMEOUT_SECONDS = 0.5  # 500ms per specification

    def __init__(self, emergency_callback):
        self._emergency_callback = emergency_callback
        self._timer: Optional[threading.Timer] = None
        self._lock = threading.Lock()
        self._is_triggered = False

    def feed(self):
        """Reset the watchdog timer (call on each odom message)."""
        with self._lock:
            if self._timer:
                self._timer.cancel()
            self._is_triggered = False
            self._timer = threading.Timer(
                self.TIMEOUT_SECONDS,
                self._trigger_emergency
            )
            self._timer.start()

    def _trigger_emergency(self):
        """Called when timeout expires."""
        with self._lock:
            self._is_triggered = True
        self._emergency_callback()

    @property
    def is_safe(self) -> bool:
        """Returns True if watchdog has not triggered."""
        with self._lock:
            return not self._is_triggered
```

### Pattern 5: Gimbal Control via JointState
**What:** Position control of gimbal yaw using JointState messages
**When to use:** Pre-pointing and tracking

**Implementation:**
```python
# Source: ROS JointState message interface patterns
from sensor_msgs.msg import JointState
import rospy

class GimbalController:
    """Gimbal control via JointState messages."""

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
        """Command gimbal to target yaw angle."""
        msg = JointState()
        msg.header.stamp = rospy.Time.now()
        msg.name = [self.YAW_JOINT_NAME]
        msg.position = [target_yaw]
        msg.velocity = []  # Position control mode
        msg.effort = []
        self._pub.publish(msg)

    def is_on_target(self, target_yaw: float) -> bool:
        """Check if gimbal is aligned with target."""
        diff = abs(normalize_angle(self._current_yaw - target_yaw))
        return diff < self.ON_TARGET_THRESHOLD
```

### Pattern 6: Blind Navigation Accumulator
**What:** Distance tracking during dead reckoning
**When to use:** NAV-07 blind navigation with 1.0m fuse

**Implementation:**
```python
# Source: odometry integration patterns
import math
from dataclasses import dataclass

@dataclass(frozen=True)
class BlindNavState:
    """Immutable blind navigation state."""
    start_x: float
    start_y: float
    accumulated_distance: float
    start_time: float

class BlindNavigator:
    """Dead reckoning with distance fuse."""

    MAX_BLIND_DISTANCE = 1.0  # meters
    BLIND_SPEED_LIMIT = 0.15  # m/s

    def __init__(self):
        self._state: Optional[BlindNavState] = None

    def start(self, current_x: float, current_y: float,
              timestamp: float) -> BlindNavState:
        """Begin blind navigation."""
        self._state = BlindNavState(current_x, current_y, 0.0, timestamp)
        return self._state

    def update(self, current_x: float, current_y: float) -> BlindNavState:
        """Update accumulated distance."""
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

    def should_trigger_searching(self) -> bool:
        """Check if blind distance exceeds fuse limit."""
        if self._state is None:
            return False
        return self._state.accumulated_distance >= self.MAX_BLIND_DISTANCE
```

### Anti-Patterns to Avoid
- **Direct YAML write to final file:** Can corrupt database on crash
- **Mutable state objects:** Use dataclasses with frozen=True
- **Thread-unsafe state transitions:** Lock shared state during transitions
- **Ignoring Safe Mode:** All states must check watchdog
- **Blocking file I/O in callbacks:** Use timer-based async writes or minimal blocking
- **Using tf2_ros:** Project constraint - no TransformBroadcaster
- **Gimbal + chassis simultaneous movement:** Pre-pointing requires chassis stationary

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| YAML parsing | Custom parser | PyYAML safe_load/dump | Handles edge cases, anchors, safe mode |
| Atomic file write | Manual copy | tempfile + os.replace | Atomic on POSIX, no partial writes |
| State machine library | transitions, pytransitions | Python enum + validation | Simple needs, no external deps, explicit control |
| Quaternion math | Manual implementation | tf.transformations (if allowed) | But project forbids tf2_ros, so use math.atan2 |
| Odometry extrapolation | Dead reckoning | Just use current pose + velocity | Accurate enough for 0.5-1m blind travel |
| Waypoint database | SQLite/Redis | YAML file + atomic writes | Simplicity, ROS ecosystem compatibility |

**Key insight:** The "Don't Hand-Roll" list is short because project constraints (No-TF, Python 3.8) require custom implementations. The state machine and coordinate transforms are intentionally hand-rolled to avoid dependencies.

## Common Pitfalls

### Pitfall 1: YAML Write Corruption
**What goes wrong:** Writing directly to waypoint_database.yaml crashes mid-write, leaving corrupted partial file
**Why it happens:** File systems don't guarantee atomic writes; power loss/crash during write
**How to avoid:** Always write to temp file, then os.rename() which is atomic on POSIX
**Warning signs:** YAML parsing errors on startup, missing waypoints, file size 0 bytes

### Pitfall 2: State Machine Race Conditions
**What goes wrong:** Multiple callbacks try to transition state simultaneously, causing invalid state
**Why it happens:** ROS callbacks are multi-threaded by default
**How to avoid:** Use threading.Lock around state transitions, or use ROS single-threaded spinner
**Warning signs:** Assertion errors on invalid transitions, state "jumping" unexpectedly

### Pitfall 3: Safe Mode False Positives
**What goes wrong:** Watchdog triggers during normal high-latency periods
**Why it happens:** Timer drift, processing delays in callbacks
**How to avoid:** 500ms is generous - ensure odom publishes at 10Hz (100ms), watchdog resets in callback directly
**Warning signs:** Robot stops unexpectedly, emergency brake during normal operation

### Pitfall 4: Blind Navigation Drift
**What goes wrong:** Position error >10% after 1m blind travel, robot misses waypoints
**Why it happens:** Odometry drift accumulates, wheel slip, uneven terrain
**How to avoid:** 1.0m hard fuse limit, transition to SEARCHING, use markers to re-localize
**Warning signs:** Consistent overshoot/undershoot, SEARCHING triggers frequently

### Pitfall 5: Gimbal Pre-pointing Timeout
**What goes wrong:** Robot waits indefinitely for gimbal alignment
**Why it happens:** Gimbal hardware doesn't reach threshold, feedback loop broken
**How to avoid:** Add timeout to pre-pointing phase (e.g., 5 seconds), log warning and proceed
**Warning signs:** Robot stationary, gimbal oscillating around target

### Pitfall 6: SEARCHING State Oscillation
**What goes wrong:** Rapid switching between SEARCHING and BLIND_NAV
**Why it happens:** Marker briefly detected at edge of FOV, then lost
**How to avoid:** Add hysteresis - require N consecutive detections or minimum confidence
**Warning signs:** State machine history shows rapid transitions, robot rotating erratically

## Code Examples

### Waypoint Database Operations
```python
from dataclasses import dataclass, asdict
from typing import Dict
import yaml
from pathlib import Path

@dataclass(frozen=True)
class Waypoint:
    """Immutable waypoint definition."""
    x: float
    y: float
    yaw: float
    timestamp: float

    def to_dict(self) -> dict:
        return {
            'x': self.x,
            'y': self.y,
            'yaw': self.yaw,
            'timestamp': self.timestamp
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'Waypoint':
        return cls(
            x=float(data['x']),
            y=float(data['y']),
            yaw=float(data['yaw']),
            timestamp=float(data['timestamp'])
        )

class WaypointDatabase:
    """Atomic waypoint database with single-writer semantics."""

    def __init__(self, db_path: Path):
        self._db_path = db_path
        self._cache: Dict[int, Waypoint] = {}
        self._load()

    def _load(self) -> None:
        """Load waypoints from YAML."""
        if not self._db_path.exists():
            return

        data = yaml.safe_load(self._db_path.read_text())
        if data:
            self._cache = {
                int(k): Waypoint.from_dict(v)
                for k, v in data.items()
            }

    def save(self, waypoint_id: int, waypoint: Waypoint) -> None:
        """Save waypoint with atomic write."""
        self._cache[waypoint_id] = waypoint
        self._persist()

    def _persist(self) -> None:
        """Persist cache to disk atomically."""
        data = {k: v.to_dict() for k, v in self._cache.items()}
        temp_path = self._db_path.with_suffix('.yaml.tmp')
        temp_path.write_text(yaml.safe_dump(data), encoding='utf-8')
        os.replace(temp_path, self._db_path)

    def get(self, waypoint_id: int) -> Waypoint | None:
        return self._cache.get(waypoint_id)
```

### SEARCHING State Implementation
```python
import rospy
from geometry_msgs.msg import Twist

class SearchingController:
    """360° Stop-Scan pattern for marker reacquisition."""

    SCAN_ANGULAR_VELOCITY = 0.3  # rad/s (~17°/s)
    SCAN_TIMEOUT_SECONDS = 60.0   # Max time in SEARCHING

    def __init__(self):
        self._start_time: Optional[float] = None
        self._start_yaw: Optional[float] = None

    def start(self, current_yaw: float, timestamp: float) -> None:
        """Begin SEARCHING state."""
        self._start_time = timestamp
        self._start_yaw = current_yaw

    def get_command(self, current_yaw: float,
                    timestamp: float) -> Tuple[Twist, bool]:
        """Get velocity command and completion status.

        Returns: (Twist message, is_complete)
        """
        cmd = Twist()
        cmd.angular.z = self.SCAN_ANGULAR_VELOCITY

        # Check if completed 360°
        if self._start_yaw is None:
            return cmd, False

        yaw_traveled = abs(normalize_angle(current_yaw - self._start_yaw))
        is_complete = yaw_traveled >= 2 * math.pi - 0.1  # Allow small tolerance

        # Check timeout
        elapsed = timestamp - self._start_time
        if elapsed > self.SCAN_TIMEOUT_SECONDS:
            is_complete = True

        return cmd, is_complete
```

### Pre-pointing with Gimbal
```python
class PrePointingController:
    """Pre-pointing: align gimbal before chassis movement."""

    ALIGNMENT_THRESHOLD = 0.087  # 5 degrees
    TIMEOUT_SECONDS = 5.0

    def __init__(self, gimbal: GimbalController):
        self._gimbal = gimbal
        self._target_yaw: Optional[float] = None
        self._start_time: Optional[float] = None

    def start(self, target_yaw: float, timestamp: float) -> None:
        """Start pre-pointing to target yaw."""
        self._target_yaw = target_yaw
        self._start_time = timestamp
        self._gimbal.set_yaw(target_yaw)

    def update(self, current_gimbal_yaw: float,
               timestamp: float) -> Tuple[bool, bool]:
        """Check pre-pointing status.

        Returns: (is_aligned, is_timeout)
        """
        if self._target_yaw is None:
            return False, False

        elapsed = timestamp - self._start_time
        is_timeout = elapsed > self.TIMEOUT_SECONDS

        is_aligned = self._gimbal.is_on_target(self._target_yaw)

        return is_aligned, is_timeout
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| transitions library | Python enum | Project decision | No external deps, explicit control |
| Direct file write | Atomic rename | Phase 3 spec | Crash-safe waypoint persistence |
| TF transforms | Algebraic projection | Phase 1 decision | Simpler, no tf2_ros dependency |
| Gimbal velocity control | JointState position | Phase 3 discretion | Precise pointing, easier validation |
| Simultaneous movement | Sequential pre-pointing | Phase 3 spec | Better visual reacquisition |

**Deprecated/outdated:**
- tf2_ros: Project explicitly forbids - use math.atan2 instead
- SQLite for waypoints: Overkill for simple key-value store, YAML preferred
- Kalman filtering: Deferred to Phase 4+ - simple dead reckoning for now

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 7.x + unittest.mock |
| Config file | None (uses pytest defaults) |
| Quick run command | `pytest tests/test_mission_manager.py -x -v` |
| Full suite command | `pytest tests/ -v --tb=short` |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| NAV-06 | Atomic waypoint write/read | unit | `pytest tests/test_mission_manager.py::TestWaypointDatabase -x` | ❌ Wave 0 |
| NAV-06 | YAML format validation | unit | `pytest tests/test_mission_manager.py::TestWaypointFormat -x` | ❌ Wave 0 |
| NAV-07 | Blind nav distance accumulation | unit | `pytest tests/test_mission_manager.py::TestBlindNavigator -x` | ❌ Wave 0 |
| NAV-07 | 0.15 m/s speed limit | unit | `pytest tests/test_mission_manager.py::TestBlindSpeedLimit -x` | ❌ Wave 0 |
| NAV-07 | 1.0m fuse trigger | unit | `pytest tests/test_mission_manager.py::TestBlindFuse -x` | ❌ Wave 0 |
| NAV-08 | SEARCHING 360° rotation | unit | `pytest tests/test_mission_manager.py::TestSearchingState -x` | ❌ Wave 0 |
| NAV-08 | 0.3 rad/s scan rate | unit | `pytest tests/test_mission_manager.py::TestScanRate -x` | ❌ Wave 0 |
| NAV-09 | Pre-pointing bearing calc | unit | `pytest tests/test_mission_manager.py::TestPrePointing -x` | ❌ Wave 0 |
| NAV-09 | Gimbal on-target check | unit | `pytest tests/test_mission_manager.py::TestGimbalAlignment -x` | ❌ Wave 0 |
| INF-08 | Safe Mode 500ms trigger | unit | `pytest tests/test_mission_manager.py::TestSafeModeWatchdog -x` | ❌ Wave 0 |
| INF-08 | Emergency brake on timeout | unit | `pytest tests/test_mission_manager.py::TestEmergencyBrake -x` | ❌ Wave 0 |
| (Arch) | State machine transitions | unit | `pytest tests/test_mission_manager.py::TestStateMachine -x` | ❌ Wave 0 |
| (Arch) | No tf2_ros imports | static | `grep -r "tf2_ros" src/` | ❌ Wave 0 |

### Sampling Rate
- **Per task commit:** `pytest tests/test_mission_manager.py -x -v`
- **Per wave merge:** `pytest tests/ -v --tb=short`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `tests/test_mission_manager.py` - covers NAV-06, NAV-07, NAV-08, NAV-09, INF-08
- [ ] `tests/conftest.py` - shared fixtures for ROS mocking
- [ ] `src/firebot_navigation/data/` - directory for waypoint_database.yaml

## Sources

### Primary (HIGH confidence)
- Phase 2 implementation (`odom_correction.py`, `aruco_locator.py`) - established patterns
- Phase 3 CONTEXT.md - locked decisions and constraints
- REQUIREMENTS.md - NAV-06 through NAV-09 specifications
- STATE.md - project decisions (No-TF, ROS versions, algorithm constraints)
- Python 3.8 stdlib - enum, dataclasses, pathlib, tempfile docs

### Secondary (MEDIUM confidence)
- ROS Melodic/Humble documentation - message types (Odometry, Twist, JointState)
- PyYAML documentation - safe_load/dump patterns
- POSIX file system semantics - atomic rename guarantees

### Tertiary (LOW confidence)
- Web search: State machine patterns in Python (verified against enum docs)
- Web search: ROS gimbal control patterns (verified against JointState msg spec)

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH - Established in Phase 1/2, no new dependencies
- Architecture: HIGH - Context explicitly defines patterns
- Pitfalls: MEDIUM - Based on common ROS/Python patterns + Phase 2 experience
- Testing: HIGH - Pattern established in Phase 2 tests

**Research date:** 2026-03-14
**Valid until:** 2026-04-14 (30 days for stable ROS/Python stack)

---

*Research complete. Ready for planning phase.*
