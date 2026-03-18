# Phase 6: Brain Activation & Logic Closure - Context

**Gathered:** 2026-03-18
**Status:** Ready for planning

<domain>
## Phase Boundary

Activate dormant code paths to complete the autonomous 0→1→2→1→0 patrol loop. This phase does NOT add new features — it fixes architectural defects identified in readsrc.md: empty state implementations, hardcoded distances, message type mismatches, and uninstantiated classes. The goal is a fully functional state machine that can track fire, inspect at close range, and return to patrol.

</domain>

<decisions>
## Implementation Decisions

### State Machine Activation (TRACKING + INSPECTING)

**TRACKING State Logic:**
- Replace `pass` with P-control rotation to center fire in camera frame
- Angular velocity: `Kp * (fire_center_x - image_center_x)` where Kp is a tunable gain
- Image center: 320 pixels (640-width camera)
- Forward velocity: Approach toward fire when centered (within ±5° threshold)
- State transition: When distance < 1.0m → INSPECTING

**INSPECTING State Logic:**
- Implement A-G (Approach-Go) atomic inspection sequence
- Approach: Slow forward motion (0.1 m/s) until distance < 0.5m
- Go: Rotate around fire at fixed radius for multi-angle verification
- Timeout: 30 seconds maximum before returning to TRACKING
- Confirmation logic: If fire confirmed → EMERGENCY, if lost → SEARCHING

**Location:** `src/firebot_navigation/nodes/mission_manager.py` lines 1024-1032

### Dynamic Distance Calculation

**Formula:** `(marker_size * focal_length) / pixel_width`
- Marker size: 0.081m (from ArUco configuration)
- Focal length: `fx = 455.74` (camera calibration constant)
- Pixel width: Bounding box width from YOLOv8 detection

**Implementation:**
- Delete `ESTIMATED_FIRE_DISTANCE = 2.0` constant
- Add `calculate_fire_distance(pixel_width)` method
- Use in spatial anchoring: `fire_x = robot_x + distance * cos(robot_yaw + pan_offset)`

**Location:** `src/firebot_perception/nodes/fire_detector.py` line 36

### Message Type Correction

**Fix:** Change publisher type from `JointState` to `firebot_msgs/MissionState`
- Current (broken): `self._mission_pub = rospy.Publisher('/firebot/mission_status', JointState, ...)`
- Correct: `self._mission_pub = rospy.Publisher('/firebot/mission_status', MissionState, ...)`
- Import: `from firebot_msgs.msg import MissionState`

**Impact:** Web dashboard can correctly subscribe and display mission status

**Location:** `src/firebot_navigation/nodes/mission_manager.py` lines 662-664

### Core Class Instantiation

**BlindNavigator:**
- Already defined in `mission_manager.py` but never instantiated
- Purpose: Dead-reckoning navigation when markers lost
- Parameters: 0.15 m/s speed cap, 1.0m fuse before SEARCHING
- Instantiate in `__init__`: `self._blind_nav = BlindNavigator(self._cmd_vel_pub)`

**PrePointingController:**
- Already defined in `mission_manager.py` but never instantiated
- Purpose: Gimbal pre-alignment before chassis rotation
- Parameters: ±5° (0.087 rad) alignment threshold
- Instantiate in `__init__`: `self._pre_pointer = PrePointingController(self._gimbal_pub)`

**Location:** `src/firebot_navigation/nodes/mission_manager.py` constructor

### Dead Code Cleanup

**ArUco Zombie Code:**
- `aruco_locator.py` 文件完整存在但从未被系统使用
- `_marker_callback()` 方法 (第733-743行) 记录信息但 `_update_state_machine()` 中无相关条件判断
- `MARKER_LOST_THRESHOLD = 2.0` 定义了但从未使用
- **决策:** 移除 ArUco 相关代码，简化架构，避免维护负担和开发者混淆

**FireDetector.reset() 死代码:**
- `reset()` 方法已定义但从未被调用
- **决策:** 保留方法但添加文档说明其用途，或评估是否需要在状态转换时调用

### Closed-Loop Patrol Implementation

**State Transition Sequence:**
```
IDLE(0) → SEARCHING(1) → TRACKING(2) → INSPECTING(3) → TRACKING(2) → SEARCHING(1) → IDLE(0)
```

**Complete Transitions:**
- IDLE → SEARCHING: On `start` command or no fire detected
- SEARCHING → TRACKING: Fire detected and confirmed (3/5 frames)
- TRACKING → INSPECTING: Distance < 1.0m
- INSPECTING → EMERGENCY: Fire confirmed at close range
- INSPECTING → TRACKING: Fire lost during inspection
- TRACKING → SEARCHING: Fire lost during tracking
- EMERGENCY → IDLE: Auto-recovery (5 consecutive safe checks) or `stop` command
- ANY → PATROLLING: On `patrol` command
- PATROLLING → IDLE: All waypoints visited or `stop` command

**Location:** `src/firebot_navigation/nodes/mission_manager.py` state machine

</decisions>

<specifics>
## Specific Ideas

- P-control rotation should feel smooth, not jerky — use gradual angular acceleration
- A-G inspection sequence inspired by industrial robot verification protocols
- Distance calculation must handle edge case where pixel_width = 0 (no detection)
- State transitions should have hysteresis to prevent oscillation at boundary conditions

</specifics>

<code_context>
## Existing Code Insights

### Reusable Assets

- **BlindNavigator class**: Already implemented with dead-reckoning logic, just needs instantiation
- **PrePointingController class**: Already implemented with gimbal alignment, just needs instantiation
- **SafeModeWatchdog**: Active and functional (500ms timeout)
- **WaypointDatabase**: Fully functional with atomic YAML persistence
- **NavigationStateMachine**: Transition guards already in `VALID_TRANSITIONS`

### Established Patterns

- **No-TF architecture**: All coordinate transforms use algebraic formulas (atan2, cos, sin)
- **Shebang isolation**: `#!/usr/bin/env python3.8` for ROS Melodic compatibility
- **Thread safety**: Use `self._fire_lock` for fire detection callbacks
- **Atomic operations**: `os.replace()` for file writes

### Integration Points

| Component | File | Connection |
|-----------|------|------------|
| State publisher | mission_manager.py:662-664 | → Web dashboard |
| Fire detection | fire_detector.py:36 | → mission_manager callback |
| Gimbal control | mission_manager.py | → `/firebot/gimbal_cmd` topic |
| Velocity commands | mission_manager.py | → `/cmd_vel` topic |
| Mission status | MissionState.msg | → Dashboard + logging |

### Critical Constants (LOCKED)

```python
# From STATE.md - DO NOT MODIFY
ODOM_SCALE = 26.08
VELOCITY_DEADZONE = 0.001
BLIND_SPEED_LIMIT = 0.15
BLIND_DISTANCE_FUSE = 1.0
SEARCHING_ANGULAR_VELOCITY = 0.3
GIMBAL_THRESHOLD = 0.087  # ±5°
SAFE_MODE_TIMEOUT = 0.5   # 500ms
CONFIDENCE_THRESHOLD = 0.5
SLIDING_WINDOW_SIZE = 5
SLIDING_WINDOW_THRESHOLD = 3
fx = 455.74
MARKER_SIZE = 0.081
```

</code_context>

<deferred>
## Deferred Ideas

- Multi-fire tracking — future phase after basic loop is stable
- Machine learning for P-control gain tuning — research project
- Advanced inspection patterns (spiral, zigzag) — Phase 7 consideration
- Fire size estimation from pixel area — add to backlog

</deferred>

---

*Phase: 06-brain-activation-logic-closure*
*Context gathered: 2026-03-18*