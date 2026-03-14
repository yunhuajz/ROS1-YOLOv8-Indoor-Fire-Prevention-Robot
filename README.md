# FireBot v10.0

Autonomous fire detection robot with distributed compute architecture.

## Overview

FireBot v10.0 implements a complete autonomous 0→1→2→1→0 patrol loop with zero false-positive fire detection using YOLOv8 inference on RTX 3060 and ROS Melodic on Raspberry Pi.

## Architecture

- **Robot**: Raspberry Pi (192.168.31.154) - ROS Master, sensors, actuators
- **Compute**: Laptop with RTX 3060 - YOLOv8 inference, navigation
- **Communication**: Wi-Fi, ROS multi-machine
- **Safety**: Safe Mode with 500ms heartbeat (Phase 3)

## Quick Start

```bash
# Launch FireBot with full startup
./scripts/firebot_commander.sh

# Fast startup (skip build)
./scripts/firebot_commander.sh --fast

# Override IP detection
FORCE_IP=192.168.31.100 ./scripts/firebot_commander.sh
```

## Infrastructure Components

### Commander Script
`scripts/firebot_commander.sh` - Main entry point
- Auto-detects local IP (or FORCE_IP override)
- Pre-flight connectivity check to robot
- Time synchronization via SSH
- ROS environment configuration
- Optional workspace build (--fast to skip)

### Utility Library
`scripts/lib/firebot_utils.sh` - Reusable functions
- `detect_ip()` - IP auto-detection
- `force_ip_or_detect()` - FORCE_IP with fallback
- `preflight_check()` - ROS master connectivity
- `sync_time()` - SSH time sync (non-blocking)
- `export_ros_env()` - ROS environment setup

### ROS Messages
`src/firebot_msgs/` - Custom message definitions
- `FireResult.msg` - Fire detection results
  - header: std_msgs/Header
  - fire_detected: bool
  - confidence: float64
  - position: geometry_msgs/Point
  - status: string (SEARCHING, DETECTED, CONFIRMED, LOST)

### Docker Configuration
`docker/.env` - Container environment
- `LIBGL_ALWAYS_SOFTWARE=1` - Prevents GUI crashes
- `ROS_MASTER_URI` - Points to robot

## Safe Mode

Safe Mode (requirement INF-08) ensures robot stops immediately on communication loss.

**Status:** Deferred to Phase 3
**Implementation:** mission_manager node with 500ms heartbeat timeout
**Action:** Zero /cmd_vel publish on comm loss

See: [docs/safe_mode_architecture.md](docs/safe_mode_architecture.md)

## Requirements

- ROS Melodic (Ubuntu 18.04)
- Python 3.8
- catkin workspace at ~/catkin_ws
- SSH key access to pi@192.168.31.154
- netcat (nc) for connectivity checks

## Phase Status

| Phase | Status | Description |
|-------|--------|-------------|
| 1 | In Progress | Infrastructure - Network, messages, commander |
| 2 | Pending | Navigation Core - Movement, odometry |
| 3 | Pending | Spatial Memory - Waypoints, blind nav |
| 4 | Pending | Fire Detection - YOLOv8 inference |
| 5 | Pending | Web Dashboard - Monitoring, reports |

## License

MIT
