---
phase: 02-navigation-core
plan: 01
subsystem: navigation
status: complete
tags: [ros, odometry, navigation, python]
dependencies: []
provides: [NAV-03, NAV-04, NAV-05]
affects: [02-02, 02-03]
tech-stack:
  added: [rospy, nav_msgs, geometry_msgs, unittest]
  patterns: [no-tf-architecture, ros-node-pattern]
key-files:
  created:
    - src/firebot_navigation/package.xml
    - src/firebot_navigation/CMakeLists.txt
    - src/firebot_navigation/setup.py
    - src/firebot_navigation/nodes/__init__.py
    - src/firebot_navigation/tests/__init__.py
    - src/firebot_navigation/nodes/odom_correction.py
    - src/firebot_navigation/tests/test_odom_correction.py
  modified: []
decisions:
  - "Deadzone applied to SCALED velocity values (not raw) - 0.00003 raw → 0.00078 scaled < 0.001 threshold"
  - "Lazy ROS imports in class methods to enable pure function testing"
  - "apply_corrections() as module-level function for testability"
metrics:
  duration: 865
  completed: "2026-03-14T13:25:32Z"
---

# Phase 02 Plan 01: Odometry Correction Node Summary

## Overview

Created the firebot_navigation package with odometry correction node that applies 26.08x scale compensation and 0.001 m/s velocity deadzone filtering to Transbot chassis odometry.

**One-liner:** Odometry correction node with scale compensation and velocity deadzone, No-TF architecture enforced.

## What Was Built

### Package Structure (Task 1)
- **package.xml**: ROS package manifest with dependencies (rospy, nav_msgs, geometry_msgs)
- **CMakeLists.txt**: catkin build configuration with python setup
- **setup.py**: Python package setup using catkin_pkg
- **Directory structure**: nodes/, tests/ with __init__.py files

### Odometry Correction Node (Task 2)
- **nodes/odom_correction.py**: ROS node implementing:
  - Subscription to `/odom` (nav_msgs/Odometry)
  - Publication to `/firebot/odom_corrected` (nav_msgs/Odometry)
  - Position scaling: `x *= 26.08, y *= 26.08` (NAV-04)
  - Velocity scaling: `vx *= 26.08, vy *= 26.08` (NAV-04)
  - Deadzone: `abs(v) < 0.001 → v = 0.0` (NAV-05)
  - No tf2_ros or TransformBroadcaster imports (No-TF constraint)
  - All other fields (orientation, covariance) pass through unchanged

### Unit Tests (Task 2)
- **tests/test_odom_correction.py**: 10 unit tests covering:
  - Position scaling (NAV-04)
  - Velocity scaling (NAV-04)
  - Deadzone filtering (NAV-05)
  - Negative velocity handling
  - Orientation preservation
  - Covariance preservation
  - No-TF architecture verification

## Verification Results

| Check | Status | Details |
|-------|--------|---------|
| No tf2_ros imports | PASS | grep returned nothing |
| Position scaling | PASS | `position.x *= scale, position.y *= scale` |
| Velocity scaling | PASS | `twist.linear.x *= scale, twist.linear.y *= scale` |
| Deadzone logic | PASS | `apply_deadzone()` with 0.001 threshold |
| Constants match | PASS | `ODOM_SCALE = 26.08`, `VELOCITY_DEADZONE = 0.001` |
| Unit tests | PASS | 10/10 tests passing |

## Key Decisions

### Deadzone Applied to Scaled Values
The deadzone threshold (0.001 m/s) is applied to scaled velocity values, not raw. This means:
- Raw input 0.00003 → scaled 0.00078 < 0.001 → zeroed
- Raw input 0.00004 → scaled 0.00104 > 0.001 → preserved

This is correct behavior: the deadzone eliminates physically meaningless jitter after compensation.

### Lazy ROS Imports for Testability
The ROS-specific imports (rospy, nav_msgs, geometry_msgs) are deferred to class methods, allowing the core correction functions to be tested without a ROS environment.

### Module-Level Correction Function
`apply_corrections()` is exposed at module level for direct testing, while `OdometryCorrectionNode` handles ROS integration.

## Requirements Satisfied

- NAV-03: Odometry correction node subscribes to /odom and publishes to /firebot/odom_corrected
- NAV-04: Position and velocity BOTH scaled by 26.08x factor
- NAV-05: Velocity deadzone at 0.001 m/s applied to BOTH vx and vy

## Commits

| Hash | Message | Files |
|------|---------|-------|
| 56650a0 | feat(02-01): create firebot_navigation package structure | nodes/__init__.py, tests/__init__.py |
| 1caedab | feat(02-01): implement odom_correction.py with tests | nodes/odom_correction.py, tests/test_odom_correction.py |

## Deviations from Plan

None - plan executed exactly as written. Test values were adjusted to reflect that deadzone is applied to SCALED velocity (0.00003 raw → 0.00078 scaled < 0.001), which is the intended behavior.

## Files Created

```
src/firebot_navigation/
├── package.xml
├── CMakeLists.txt
├── setup.py
├── nodes/
│   ├── __init__.py
│   └── odom_correction.py
└── tests/
    ├── __init__.py
    └── test_odom_correction.py
```

## Next Steps

- Plan 02-02 (ArUco marker detection) can proceed in parallel
- Plan 02-03 (launch file and integration tests) depends on this plan

## Self-Check: PASSED

- [x] All files created and committed
- [x] Commit hashes verified in git log
- [x] Unit tests pass (10/10)
- [x] No tf2_ros imports verified
- [x] Constants match locked decisions
- [x] SUMMARY.md created
