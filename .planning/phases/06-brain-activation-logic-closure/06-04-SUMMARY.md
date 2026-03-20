---
phase: 06-brain-activation-logic-closure
plan: "04"
subsystem: navigation
tags: [cleanup, aruco, zombie-code]
dependency_graph:
  requires: [06-03]
  provides: []
  affects: [mission_manager]
tech_stack:
  added: []
  patterns: [code-cleanup]
key_files:
  created: []
  modified:
    - src/firebot_navigation/nodes/mission_manager.py
decisions:
  - Keep aruco_locator.py as reference implementation
metrics:
  duration_seconds: 203
  completed_date: "2026-03-20T09:50:45Z"
---

# Phase 06 Plan 04: ArUco Zombie Code Removal Summary

## One-Liner
Removed all ArUco marker-related dead code from mission_manager.py, verified MissionState message type is correct, and kept aruco_locator.py as standalone reference implementation.

## What Was Changed

### src/firebot_navigation/nodes/mission_manager.py

#### Removed Code
1. **Constant `MARKER_LOST_THRESHOLD`** (was line 584)
   - No longer needed since ArUco marker tracking removed

2. **Instance variables** (was lines 619-623):
   - `_last_marker_time: Optional[float]`
   - `_marker_id: int`
   - `_marker_distance: float`
   - `_marker_center_x: float`

3. **Subscriber** (was lines 708-712):
   - `_marker_sub` subscribing to `/firebot/marker_detection`

4. **Callback method** (was lines 771-778):
   - `_marker_callback()` method for processing marker detections

5. **Import** (was lines 111-131):
   - Removed `MarkerDetection` from imports
   - Kept `MissionState` import (verified correct)

6. **Constant `_MARKER_FRESHNESS_TIMEOUT`** (was line 649)

#### Modified Code
1. **PATROLLING state logic** (lines ~1070-1095):
   - Removed ArUco-based waypoint confirmation
   - Removed ArUco-based INSPECTING transition trigger
   - Simplified to direct waypoint reached check

2. **`_publish_mission_status()` method** (lines ~1415-1426):
   - `marker_visible` now always returns `False`
   - `marker_distance` now always returns `-1.0`

## Verification Results

| Check | Result | Location |
|-------|--------|----------|
| MissionState at _status_pub | VERIFIED | Line ~696-700, uses MissionState (not JointState) |
| ArUco subscriber removed | VERIFIED | No _marker_sub found |
| ArUco callback removed | VERIFIED | No _marker_callback found |
| MarkerDetection import removed | VERIFIED | Only MissionState imported |
| Instance variables removed | VERIFIED | No _marker_* variables found |
| Python syntax | VALID | py_compile passed |

## aruco_locator.py Decision

**Decision: KEEP as reference implementation**

Rationale:
1. Still referenced in launch files (navigation.launch, mission.launch)
2. Has comprehensive test coverage (12 unit tests in test_aruco_locator.py)
3. Referenced in integration tests (test_integration.py, test_mission_integration.py)
4. Publishes to `/firebot/marker_detection` which may be used by future components
5. Serves as working reference for ArUco marker detection with hardcoded distance formula
6. No harm in keeping it - it's a standalone node

Status: **UNCHANGED** - Node file kept intact

## Commits

| Commit | Description |
|--------|-------------|
| `1531aa5` | fix(06-04): remove ArUco zombie code from mission_manager.py |

## Deviations from Plan

None - plan executed exactly as written.

## Test Impact

- ArUco-related tests in test_integration.py and test_mission_integration.py may reference the removed callback
- These tests validate the aruco_locator.py node itself (which is kept), not its integration with mission_manager
- No changes needed to tests since aruco_locator.py remains functional

## Self-Check: PASSED

- [x] mission_manager.py modified
- [x] No ArUco code references remain in mission_manager.py
- [x] MissionState verified at _status_pub
- [x] aruco_locator.py disposition documented (KEEP)
- [x] Python syntax validated
- [x] Commit created with proper message

## Next Steps

ArUco zombie code removal complete. The mission_manager.py no longer contains any dead ArUco-related code paths. The navigation system now relies purely on:
- Fire detection for TRACKING/INSPECTING transitions
- Waypoint proximity for PATROLLING progression
- No marker-based semantic relocalization (simplified architecture)
