---
status: testing
phase: 05-web-dashboard
source:
  - 05-01-SUMMARY.md
  - 05-02-SUMMARY.md
  - 05-03-SUMMARY.md
started: 2026-03-16T15:10:00Z
updated: 2026-03-16T15:10:00Z
---

## Current Test

number: 1
name: Dashboard Cold Start
expected: |
  Kill any running Flask server. Start web_dashboard.py. Server boots without errors, detects port 5000 (or falls back to 5001), displays clear console message showing chosen port and ROS connection status.
awaiting: user response

## Tests

### 1. Dashboard Cold Start
expected: Server starts cleanly, shows port (5000 or 5001), ROS subscribers initialize without errors
result: pending

### 2. Dashboard 3-Column Layout
expected: Opening http://localhost:5000 (or 5001) shows 3-column SPA - Left: pose visualization with Canvas; Center: fire detection status panel; Right: mission state panel; Bottom: console/log output
result: pending

### 3. API Status Endpoint
expected: curl http://localhost:5000/api/status returns JSON with pose {x, y, yaw}, fire {detected, confidence}, mission {state, progress}, timestamps
result: pending

### 4. Frontend Polling Updates
expected: Dashboard automatically refreshes data every 100-200ms (5-10 Hz), data age indicator shows <500ms for fresh data
result: pending

### 5. GET-Only Safety Enforcement
expected: curl -X POST http://localhost:5000/api/status returns 405 Method Not Allowed with error message about safety policy
result: pending

### 6. Canvas Pose Visualization
expected: Left panel Canvas shows robot position as dot with trajectory history trail, coordinate axes visible, robot moves as position updates from /firebot/odom_corrected
result: pending

### 7. Academic Report Generation
expected: Running generate_report.py creates reports/firebot_report_{timestamp}.md with 4 sections (Latency Analysis, Drift Analysis, Patrol Completion, Fire Detection Summary), each containing embedded JSON data blocks
result: pending

### 8. Report JSON Machine-Parseable
expected: JSON blocks within Markdown report can be extracted and parsed by thesis toolchain (valid JSON, consistent schema)
result: pending

### 9. Report Generator ROS Node
expected: report_generator.py node runs, subscribes to mission topics, auto-generates report when mission completes (state transitions to IDLE)
result: pending

### 10. Waypoint Visualization Page
expected: Opening http://localhost:5000/waypoint_viz.html shows standalone Canvas with waypoints from waypoint_database.yaml displayed as circles with IDs
result: pending

### 11. Robot Position Overlay
expected: Waypoint viz shows real-time robot position overlay, robot marker moves as odometry updates, yaw direction arrow rotates correctly
result: pending

### 12. Coordinate Transform Correctness
expected: Robot at (1, 0) appears right of origin; Robot at (0, 1) appears above origin (Y-flip working correctly for robot frame x-forward y-left)
result: pending

## Summary

total: 12
passed: 0
issues: 0
pending: 12
skipped: 0

## Gaps

[none yet]
