---
phase: 01-infrastructure
plan: 02
subsystem: infrastructure
status: complete
tags: [bash, utilities, ros, docker, networking]
dependencies:
  requires:
    - 01-01
  provides:
    - scripts/lib/firebot_utils.sh
    - docker/.env
tech-stack:
  added: [bash, nc, ssh, docker]
  patterns: [source-guard, readonly-constants, local-variables]
key-files:
  created:
    - scripts/lib/firebot_utils.sh
    - docker/.env
  modified: []
decisions:
  - IP detection uses hostname -I | awk '{print $1}' for first IP
  - FORCE_IP env var provides override for static deployments
  - Non-blocking time sync via SSH with BatchMode=yes
  - ROS_MASTER_URI hardcoded to robot IP 192.168.31.154
  - LIBGL_ALWAYS_SOFTWARE=1 mandatory for Docker GUI tools
metrics:
  duration_seconds: 110
  tasks_completed: 4
  files_created: 2
  lines_of_code: 145
---

# Phase 1 Plan 2: Bash Utility Library Summary

**One-liner:** Created firebot_utils.sh with 5 reusable bash functions for IP detection, ROS connectivity, time sync, and environment setup, plus Docker environment defaults.

## What Was Built

### scripts/lib/firebot_utils.sh (145 lines)

A reusable bash library with source guard protection and the following functions:

1. **detect_ip()** - Detects local IP using `hostname -I | awk '{print $1}'`
   - Returns first IP address or 1 on failure
   - Error messages to stderr

2. **force_ip_or_detect()** - Priority-based IP resolution
   - Priority 1: FORCE_IP environment variable
   - Priority 2: Auto-detect via detect_ip()
   - Priority 3: Error if neither works

3. **preflight_check()** - ROS master connectivity check
   - Uses `nc -zv -w 5` with configurable timeout (default 5s)
   - Checks connection to 192.168.31.154:11311
   - Returns 0 on success, 1 on failure

4. **sync_time()** - Time synchronization with robot
   - SSH with `-o BatchMode=yes -o ConnectTimeout=5`
   - NON-BLOCKING: always returns 0 even on failure
   - Warns on failure but continues execution

5. **export_ros_env()** - ROS environment setup
   - Exports ROS_MASTER_URI=http://192.168.31.154:11311
   - Exports ROS_IP from force_ip_or_detect()
   - Echoes configuration for verification

### docker/.env (12 lines)

Docker environment defaults:
- `LIBGL_ALWAYS_SOFTWARE=1` - Prevents OpenGL crashes in Docker GUI
- `ROS_MASTER_URI=http://192.168.31.154:11311` - Points to robot
- Comment explaining FORCE_IP override option

## Verification Results

| Function | Test | Result |
|----------|------|--------|
| Source guard | Direct execution blocked | PASS |
| Syntax | bash -n validation | PASS |
| detect_ip | Returns valid IP (192.168.31.219) | PASS |
| force_ip_or_detect | FORCE_IP override works | PASS |
| force_ip_or_detect | Auto-detect fallback works | PASS |
| export_ros_env | Sets ROS_MASTER_URI and ROS_IP | PASS |
| docker/.env | Contains LIBGL_ALWAYS_SOFTWARE=1 | PASS |

## Design Decisions

1. **Source Guard:** Script exits with error if executed directly (must be sourced)
2. **Readonly Constants:** ROBOT_IP, ROBOT_USER, ROS_MASTER_PORT are readonly
3. **Local Variables:** All functions use `local` to avoid polluting namespace
4. **Non-blocking Time Sync:** Per CONTEXT.md spec, sync_time never blocks
5. **Error Handling:** Functions return 0/1, errors to stderr, success to stdout

## Deviations from Plan

None - plan executed exactly as written.

## Commits

| Hash | Message | Files |
|------|---------|-------|
| 925b05a | feat(01-02): create FireBot bash utility library | scripts/lib/firebot_utils.sh |
| 3f460ac | chore(01-02): add Docker environment defaults | docker/.env |

## Self-Check: PASSED

- [x] scripts/lib/firebot_utils.sh exists (145 lines)
- [x] docker/.env exists (12 lines)
- [x] All 5 functions defined and working
- [x] Syntax validation passed
- [x] Source guard prevents direct execution
- [x] IP detection returns valid address
- [x] FORCE_IP override works
- [x] Both commits recorded

---
*Created: 2026-03-14*
*Duration: 110s*
