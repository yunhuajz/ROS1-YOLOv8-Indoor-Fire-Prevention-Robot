---
phase: 05-web-dashboard
plan: 03
subsystem: web
tags: [javascript, canvas, visualization, coordinate-transforms]
requires: [05-01]
provides: [waypoint-viz, coordinate-transforms]
affects: [firebot_web, waypoint_database]
tech-stack:
  added: [HTML5 Canvas API, JavaScript ES6 classes, coordinate transforms]
  patterns: [Y-flip transform, Polling with AbortController, Immutable updates]
key-files:
  created:
    - src/firebot_web/static/waypoint_viz.html
    - src/firebot_web/static/waypoint_viz.js
    - tests/test_waypoint_viz.py
  modified: []
decisions:
  - "Canvas-based 2D rendering with Y-flip for robot frame compatibility"
  - "Scale factor 50 pixels/meter for balanced zoom level"
  - "5 Hz polling via /api/status for real-time position overlay"
  - "Fallback to inline waypoint data when API unavailable"
metrics:
  duration: "25 minutes"
  completed_at: "2026-03-16T06:59:00Z"
  tests: 22
  tests_passed: 22
  files_created: 3
  lines_added: ~1225
---

# Phase 5 Plan 3: Waypoint Visualization Summary

**Canvas-based 2D waypoint visualization with real-time robot position overlay.**

## Overview

Implemented a standalone waypoint visualization page that displays waypoints from the waypoint database and overlays the robot's real-time position using Canvas-based 2D rendering. The visualization uses Y-flip coordinate transforms to correctly map the robot frame (x forward, y left) to the Canvas frame (x right, y down).

## Key Features

### WEB-04: Coordinate Visualization
- Standalone page at `/waypoint_viz.html`
- Canvas element with 800x600 resolution
- Grid background for spatial reference
- Link back to main dashboard

### Waypoint Display
- Circular markers for each waypoint (8cm radius scaled)
- Yaw direction indicator for each waypoint
- Waypoint list panel showing coordinates
- Fallback to inline data when API unavailable

### Robot Position Overlay
- Real-time position via `/api/status` polling at 5 Hz
- Robot body circle (10cm radius scaled)
- Yaw direction arrow with arrowhead
- Status indicator showing data freshness

### Coordinate Transform
```javascript
// Robot frame: x forward, y left
// Canvas frame: x right, y down (origin top-left)
// Use ctx.scale(1, -1) to flip Y for robot frame
// Center canvas at (canvas.width/2, canvas.height/2)

robotToCanvas(robotX, robotY) {
    const canvasX = centerX + robotX * scale;
    const canvasY = centerY - robotY * scale;  // Y-flip
    return { x: canvasX, y: canvasY };
}

canvasToRobot(canvasX, canvasY) {
    const robotX = (canvasX - centerX) / scale;
    const robotY = -(canvasY - centerY) / scale;  // Inverse Y-flip
    return { x: robotX, y: robotY };
}
```

## Files Created

| File | Purpose | Lines |
|------|---------|-------|
| `src/firebot_web/static/waypoint_viz.html` | Standalone visualization page | 220 |
| `src/firebot_web/static/waypoint_viz.js` | Canvas rendering and transforms | 525 |
| `tests/test_waypoint_viz.py` | Coordinate transform tests | 480 |

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    Browser Client                        │
│  ┌─────────────────────┐  ┌─────────────────────────┐   │
│  │  Waypoint Canvas    │  │     Info Panel          │   │
│  │                     │  │  ┌─────────────────┐    │   │
│  │  Grid Background    │  │  │ Robot Position  │    │   │
│  │  Waypoint Markers   │  │  │  X: 1.50        │    │   │
│  │  Robot Position     │  │  │  Y: 2.50        │    │   │
│  │  Yaw Arrows         │  │  │  Yaw: 45.0 deg  │    │   │
│  │  Coordinate Axes    │  │  └─────────────────┘    │   │
│  │  Scale Indicator    │  │  ┌─────────────────┐    │   │
│  └─────────────────────┘  │  │ Waypoint List   │    │   │
│                           │  │  WP 0: (0, 0)   │    │   │
│    ctx.scale(1, -1)       │  │  WP 1: (2.5, 0) │    │   │
│    (Y-flip for robot)     │  │  WP 2: (2.5, 2) │    │   │
│                           │  └─────────────────┘    │   │
└───────────────────────────┴─────────────────────────┘   │
                          │                               │
                          │ 5 Hz Polling                  │
                          ▼                               │
                  ┌───────────────┐                       │
                  │  /api/status  │◀── Flask Server      │
                  │  (JSON)       │    (web_dashboard.py) │
                  └───────────────┘                       │
└─────────────────────────────────────────────────────────┘
```

## Test Results

**22 tests passing (100%)**

| Test Class | Tests | Coverage |
|------------|-------|----------|
| TestCoordinateTransforms | 11 | robotToCanvas, canvasToRobot, round-trip |
| TestWaypointLoading | 6 | YAML parsing, file handling, data structure |
| TestWaypointVisualizerClass | 3 | Scale calculations, ID parsing |
| TestCanvasYFlip | 3 | Y-flip direction, coordinate compatibility |

### Key Tests
- `test_robot_to_canvas_origin`: Origin maps to canvas center
- `test_robot_to_canvas_positive_y`: Robot Y+ (left) maps to canvas Y- (up)
- `test_round_trip_transform`: robot->canvas->robot returns original
- `test_waypoint_loading_basic`: YAML waypoint format parsing
- `test_y_flip_direction`: Y-flip correctly inverts Y axis

## Requirements Compliance

| Requirement | Status | Evidence |
|-------------|--------|----------|
| WEB-04 | PASSED | Canvas displays waypoints with position overlay |
| WEB-06 | PASSED | Read-only GET interface (no control interface) |

## Integration Notes

### Access
```bash
# Start web dashboard
rosrun firebot_web web_dashboard.py

# Navigate to visualization
# http://localhost:5000/waypoint_viz.html
# (or http://localhost:5001 if 5000 occupied)
```

### Waypoint Format
Expected YAML format matches `waypoint_database.yaml`:
```yaml
waypoints:
  0: {x: 0.0, y: 0.0, yaw: 0.0, timestamp: 1710412800.0}
  1: {x: 2.5, y: 0.0, yaw: 1.57, timestamp: 1710412801.0}
```

### Fallback Data
If `/api/waypoints` is unavailable, visualizer uses inline fallback:
```javascript
const fallbackWaypoints = {
    0: { x: 0.0, y: 0.0, yaw: 0.0, timestamp: 1710412800.0 },
    1: { x: 2.5, y: 0.0, yaw: 1.57, timestamp: 1710412801.0 },
    2: { x: 2.5, y: 2.0, yaw: 3.14, timestamp: 1710412802.0 }
};
```

## Design Decisions

1. **Y-flip via ctx.scale(1, -1)**: Simple, efficient transform that maps robot frame directly to canvas. Robot Y+ (left) becomes canvas Y- (up) which is visually correct.

2. **50 pixels/meter scale**: Balances detail and viewport coverage. 800x600 canvas shows approximately 16x12 meter field of view centered at origin.

3. **5 Hz polling**: Sufficient for waypoint visualization (less frequent than main dashboard's 10 Hz since waypoints are static).

4. **Standalone page**: Separates waypoint map from main dashboard for focused navigation planning and debugging.

5. **Coordinate axes display**: X axis (red) and Y axis (green) shown at origin to clarify frame orientation.

## Self-Check

- [x] All files created and committed
- [x] 22 tests passing
- [x] Coordinate transforms verified (round-trip identity)
- [x] Y-flip transform implemented with ctx.scale(1, -1)
- [x] Robot pose overlay via /api/status polling
- [x] Waypoint markers with yaw indicators
- [x] Scale indicator showing 1m reference
- [x] Link back to main dashboard

## Deviations from Plan

None - plan executed exactly as written.

---

**Commit:** 392467b
