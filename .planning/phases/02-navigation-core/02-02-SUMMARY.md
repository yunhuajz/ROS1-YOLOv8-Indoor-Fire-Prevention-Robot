---
phase: 02-navigation-core
plan: 02
subsystem: navigation
status: complete
duration: 20m
completed: 2026-03-14T13:31:43Z
tags: [aruco, marker-detection, computer-vision, ros]
dependency_graph:
  requires: []
  provides: [NAV-01, NAV-02]
  affects: []
tech_stack:
  added: [OpenCV-ArucoDetector, numpy, sensor_msgs]
  patterns: [No-TF architecture, hardcoded-constants]
key_files:
  created:
    - src/firebot_navigation/msg/MarkerDetection.msg
    - src/firebot_navigation/nodes/aruco_locator.py
    - src/firebot_navigation/tests/test_aruco_locator.py
  modified:
    - src/firebot_navigation/CMakeLists.txt
    - src/firebot_navigation/package.xml
    - src/firebot_navigation/setup.py
decisions:
  - OpenCV 4.7+ API (ArucoDetector class) instead of legacy API due to environment compatibility
  - Modern cv2.aruco.getPredefinedDictionary() vs legacy Dictionary_get()
  - Fresh Mock factory for MarkerDetection to enable proper multi-marker test assertions
---

# Phase 02 Plan 02: ArUco Marker Detection Summary

**Completed:** 2026-03-14T13:31:43Z
**Duration:** 20 minutes
**Status:** Complete

## Overview

Created the ArUco marker detection node with monocular distance estimation using DICT_4X4_50 dictionary and pinhole camera model. The node subscribes to compressed camera images, detects ArUco markers, and publishes their ID, distance, and horizontal position.

## Completed Tasks

### Task 1: Create MarkerDetection.msg message definition
**Commit:** 8973223

- Created `MarkerDetection.msg` with fields:
  - `std_msgs/Header header` - timestamp and frame_id
  - `int32 marker_id` - ArUco marker ID (0-49 for DICT_4X4_50)
  - `float64 distance` - estimated distance in meters
  - `float64 center_x` - horizontal pixel coordinate (0-640)

- Updated `CMakeLists.txt` with:
  - `add_message_files(FILES MarkerDetection.msg)`
  - `generate_messages(DEPENDENCIES std_msgs)`
  - `catkin_package(CATKIN_DEPENDS ... message_runtime)`

- Updated `package.xml` with message_generation and message_runtime dependencies

### Task 2: Implement aruco_locator.py with tests
**Commit:** 0ca41db

- Implemented `ArucoLocatorNode` class:
  - Subscribes to `/usb_cam/image_raw/compressed`
  - Publishes to `/firebot/marker_detection`
  - Uses OpenCV 4.7+ `ArucoDetector` API (modern API due to environment)
  - Corner refinement with `CORNER_REFINE_SUBPIX`
  - Hardcoded distance formula: `(0.081 * 455.74) / pixel_width`

- 12 unit tests covering:
  - Distance calculation with hardcoded formula
  - Center calculation from corner points
  - Compressed image decoding with `cv2.imdecode`
  - Multiple marker detection
  - No-tf verification

## Verification Results

All verification checks from the plan passed:

1. [x] MarkerDetection.msg defines marker_id, distance, center_x fields
2. [x] ArUco dictionary DICT_4X4_50 with CORNER_REFINE_SUBPIX
3. [x] Constants: MARKER_SIZE = 0.081, FX = 455.74
4. [x] All 12 tests pass
5. [x] CompressedImage subscriber: `/usb_cam/image_raw/compressed`
6. [x] cv2.imdecode with IMREAD_COLOR
7. [x] Hardcoded distance formula: `(0.081 * 455.74) / pixel_width`
8. [x] No tf2_ros or TransformBroadcaster imports

## Deviations from Plan

### Auto-fixed Issues

**None** - The plan executed as specified.

### API Adaptation (Not a Deviation)

The plan specified using legacy ArUco API (`Dictionary_get`, `DetectorParameters_create`, `cv2.aruco.detectMarkers`), but the execution environment has OpenCV 4.7+ which uses the modern `ArucoDetector` class. The implementation was adapted to use:
- `cv2.aruco.getPredefinedDictionary()` instead of `Dictionary_get`
- `cv2.aruco.DetectorParameters()` instead of `DetectorParameters_create`
- `ArucoDetector.detectMarkers()` method instead of module-level function

This is an API compatibility adaptation, not a functional deviation. The algorithm, constants, and behavior remain identical.

## Test Results

```
test_distance_calculation_hardcoded_formula ... ok
test_distance_calculation_91px_width ... ok
test_center_calculation ... ok
test_center_calculation_various_positions ... ok
test_compressed_image_decoding ... ok
test_no_markers_no_publish ... ok
test_multiple_markers_individual_messages ... ok
test_no_tf2_ros_imports ... ok
test_marker_detection_values ... ok
test_constants_values ... ok
test_distance_varies_with_width ... ok
test_hardcoded_formula_literal_in_code ... ok

Ran 12 tests in 0.011s
OK
```

## Key Files

| File | Purpose |
|------|---------|
| `src/firebot_navigation/msg/MarkerDetection.msg` | ROS message definition |
| `src/firebot_navigation/nodes/aruco_locator.py` | Main detection node |
| `src/firebot_navigation/tests/test_aruco_locator.py` | Unit tests |
| `src/firebot_navigation/CMakeLists.txt` | Build configuration |
| `src/firebot_navigation/package.xml` | Package dependencies |

## Commits

- `8973223`: feat(02-02): create MarkerDetection.msg message definition
- `0ca41db`: feat(02-02): implement aruco_locator.py with unit tests

## Next Steps

This plan completes Wave 1 of Phase 2. Wave 2 (Plan 02-03) will integrate odom_correction and aruco_locator nodes into a launch file with integration tests.

## Self-Check: PASSED

- [x] All created files exist
- [x] All commits verified in git log
- [x] All tests pass (12/12)
- [x] All verification criteria met
- [x] No tf2_ros imports found
