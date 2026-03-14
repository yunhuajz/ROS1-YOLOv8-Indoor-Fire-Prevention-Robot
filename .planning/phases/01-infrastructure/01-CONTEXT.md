# Phase 1 Context: Infrastructure

**Phase:** 1 - Infrastructure
**Goal:** Establish robust distributed compute foundation with automatic network discovery and safety mechanisms
**Created:** 2026-03-14

## Decisions Locked

### 1. Commander Script Structure: Modular Functions (B)

Split functionality into reusable library modules:

```
scripts/
├── firebot_commander.sh      # Main entry point
└── lib/
    └── firebot_utils.sh      # Reusable functions (sourceable)
```

**firebot_utils.sh exports:**
- `detect_ip()` - IP auto-detection via `hostname -I | awk '{print $1}'`
- `force_ip_or_detect()` - FORCE_IP override with fallback
- `preflight_check()` - `nc -zv 192.168.31.154 11311` connectivity test
- `sync_time()` - SSH time sync with error tolerance (warn, don't block)
- `export_ros_env()` - ROS_MASTER_URI, ROS_IP export
- `build_workspace()` - catkin_make with optional --fast skip

### 2. Safe Mode Trigger: ROS Node Timer (B)

Safe Mode implementation deferred to Phase 3 (mission_manager node):
- Phase 1 provides infrastructure only
- Safe Mode will be heartbeat-based timer in mission_manager
- Triggers `/cmd_vel` zero publish on comm loss
- 500ms threshold specified in requirements

### 3. FireResult.msg Definition

```msg
Header header
bool fire_detected
float64 confidence
geometry_msgs/Point position
string status
```

**Critical:** No image data in message (bandwidth optimization)
- Image stream stays independent (separate compressed topic)
- status field values: "SEARCHING", "DETECTED", "CONFIRMED", "LOST"

### 4. Catkin Package Structure: Single Package

Single `firebot_msgs` package for all custom messages:
- Simplifies CMakeLists.txt dependency chain
- Python 3.8 import stability
- Located at `src/firebot_msgs/`

### 5. SSH Time Sync Behavior

- Assumes passwordless SSH pre-configured
- On failure: print warning, continue startup
- Never block script execution

### 6. IP Resolution Priority

1. FORCE_IP environment variable (highest priority)
2. Auto-detect via `hostname -I | awk '{print $1}'`
3. Error if neither resolves

## Code Context

### Existing Assets
- None (fresh project)

### ROS Infrastructure Requirements
- ROS Melodic (Ubuntu 18.04)
- catkin workspace at ~/catkin_ws
- message_generation for FireResult.msg
- geometry_msgs dependency

### Docker Requirements
- LIBGL_ALWAYS_SOFTWARE=1 export mandatory
- GUI tools (rviz, rqt) must not crash

## Deferred to Later Phases

| Feature | Phase | Note |
|---------|-------|------|
| Safe Mode heartbeat | Phase 3 | mission_manager node implementation |
| mission_manager node | Phase 3 | Core navigation logic + safety |
| YOLOv8 inference | Phase 4 | RTX 3060 inference node |
| Web dashboard | Phase 5 | Flask monitoring interface |

## Phase 1 Success Criteria

1. `./firebot_commander.sh` detects local IP (auto or FORCE_IP override)
2. Pre-flight check fails gracefully with clear error if robot master unreachable
3. Time sync function executes without SSH authentication prompts (key-based)
4. ROS environment correctly exported (MASTER_URI, ROS_IP)
5. Catkin workspace builds FireResult.msg successfully
6. `--fast` flag skips compilation when requested
7. `LIBGL_ALWAYS_SOFTWARE=1` prevents GUI crashes in Docker
8. Safe Mode trigger architecture documented for Phase 3

## Key Files to Create

| File | Purpose |
|------|---------|
| `scripts/firebot_commander.sh` | Main launcher script |
| `scripts/lib/firebot_utils.sh` | Reusable function library |
| `src/firebot_msgs/CMakeLists.txt` | Message package build config |
| `src/firebot_msgs/package.xml` | ROS package manifest |
| `src/firebot_msgs/msg/FireResult.msg` | Fire detection message definition |
| `docker/.env` | Docker environment defaults |
| `docker/docker-compose.yml` | Container orchestration (optional) |

---
*Context locked: 2026-03-14*
*Ready for planning*
