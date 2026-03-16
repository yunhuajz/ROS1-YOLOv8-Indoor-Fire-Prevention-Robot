# Phase 5: Web Dashboard - Context

**Gathered:** 2026-03-16
**Status:** Decisions locked, ready for planning

<domain>
## Phase Boundary

Deploy Flask-based real-time monitoring dashboard with single-page SPA layout for operational monitoring and post-mission academic reporting. Create read-only web interface that displays pose coordinates, inference FPS, bandwidth utilization, and waypoint visualization without allowing remote control commands.

</domain>

<decisions>
## Implementation Decisions

### Dashboard Layout (Area 1)
- **Architecture**: Single-page SPA (Single Page Application)
- **Layout**: 3-column design + bottom console panel
  - **Left Column**: Pose coordinates graph (x, y trajectory visualization)
  - **Center Column**: Perception monitoring (YOLO detection status, confidence, latency)
  - **Right Column**: State machine status (current state, progress, blind distance, marker visibility)
  - **Bottom Panel**: Console/logs output for real-time debugging messages
- **Technology**: HTML5 + JavaScript (vanilla or lightweight framework), no heavy frontend frameworks
- **Rationale**: Clean, focused layout matching operational needs; bottom console provides immediate feedback without separate log window

### ROS-Web Bridge Architecture (Area 2)
- **Approach**: Lightweight rospy + Flask threading (NOT rosbridge_suite)
- **Rationale**: Maintain "clean room" Docker environment without additional dependencies; avoid rosbridge_suite complexity
- **Implementation Pattern**:
  - Main thread: Flask HTTP server
  - Secondary thread: rospy subscriber with thread-safe global variables
  - Flask reads from global state to serve HTTP requests
- **API Design**: RESTful JSON endpoint at `/api/status`
  - Aggregates all telemetry: pose, perception, state machine, bandwidth
  - Flattened JSON structure for easy frontend consumption
- **Update Mechanism**: Frontend polling at 5-10 Hz (not WebSocket)
  - Sufficient for monitoring dashboard
  - Simpler than WebSocket, no additional dependencies
- **Port Configuration**: Auto-fallback 5000 → 5001
  - Detect port occupation at startup
  - If 5000 is occupied, automatically try 5001
  - Log chosen port clearly on startup

### Academic Report Format (Area 3)
- **Format**: Markdown with embedded JSON data blocks
- **Rationale**: Academic papers require Markdown; embedded JSON enables automated processing by thesis toolchain
- **Report Sections**:
  1. **Latency Analysis**: Inference latency histogram (using FireResult.inference_latency)
  2. **Drift Rate**: Comparison between commanded positions and actual odometry
  3. **Patrol Completion Statistics**: 0→1→2→1→0 loop success rate
  4. **Fire Detection Summary**: Detection events, confidence curves, false positive rate
  5. **Waypoint Coverage**: Visual summary of visited waypoints vs planned
- **Data Embedding**: JSON blocks within Markdown for machine parsing
  ```markdown
  ## Latency Analysis
  ```json
  {"latencies": [12.5, 14.2, 11.8, ...], "mean": 13.2, "p99": 18.5}
  ```
  ```
- **Generation**: Triggered post-mission or on-demand via dashboard button

### Waypoint Visualization (Area 4)
- **Technology**: 2D Canvas or SVG (not Three.js/WebGL)
- **Rationale**: Simpler, lighter, sufficient for top-down 2D view; avoids WebGL complexity
- **Visualization Content**:
  - **Static**: Waypoint anchors from waypoint_database.yaml (id, x, y, yaw)
  - **Dynamic**: Real-time odometry position overlay
  - **Visual Elements**: Coordinate axes, waypoint markers, robot position indicator, yaw direction arrow
- **No-TF Display**: Show raw odometry coordinates (already compensated 26.08x) without additional transforms
- **Coordinate System**: Match robot coordinate frame (x forward, y left, origin at start)

### Core Supplementary Constraints
- **Safety Priority**: Read-only web interface (GET requests only)
- **No Remote Control**: Web interface is monitoring-only; all control must go through physical robot interface
- **Rationale**: Safety requirement - prevents accidental remote commands during active missions
- **Enforcement**: Flask routes only handle GET; reject POST/PUT/DELETE with 405 Method Not Allowed

</decisions>

<specifics>
## Specific Ideas

- "Port 5000→5001 auto-fallback ensures dashboard starts even if port temporarily occupied"
- "Thread-safe global variables bridge rospy callbacks and Flask HTTP responses"
- "5-10 Hz polling is sufficient for monitoring; operators don't need millisecond updates"
- "Bottom console panel shows real-time logs without separate terminal window"
- "Markdown + JSON academic reports serve dual purpose: human-readable and thesis-toolchain-parsable"
- "Canvas/SVG 2D visualization is lighter than Three.js and sufficient for waypoint display"
- "26.08x odometry compensation displayed as-is - already applied in odom_correction node"
- "Read-only safety constraint: no accidental remote commands during mission"
- "inference_latency field from FireResult drives academic latency histograms"
- "MissionState.status provides state machine visualization for operators"

</specifics>

<code_context>
## Existing Code Insights

### Reusable Assets
- FireResult.msg - contains fire_detected, confidence, inference_latency fields
- MissionState.msg - contains state, progress, blind_distance, marker_visible fields
- waypoint_database.py - waypoint YAML persistence with {id: {x, y, yaw, timestamp}} format
- odom_correction.py - publishes /firebot/odom_corrected with 26.08x compensation

### Integration Points
- **Input Topics**:
  - /firebot/odom_corrected (nav_msgs/Odometry) - robot pose
  - /firebot/detection_result (FireResult) - fire detection status
  - /firebot/mission_status (MissionState) - state machine status
- **Data Files**:
  - src/firebot_navigation/data/waypoint_database.yaml - waypoint anchors
- **Output**:
  - HTTP server at localhost:5000 (or 5001)
  - /api/status endpoint for JSON telemetry
  - reports/ directory for generated Markdown academic reports

### Established Patterns
- No-TF architecture (algebraic transforms only) - display raw compensated coordinates
- Python 3.8 shebang enforcement
- Docker environment isolation
- Hardcoded constants (26.08x scale already applied in odom_correction)
- YAML atomic persistence pattern from waypoint_database.py

</code_context>

<deferred>
## Deferred Ideas

- WebSocket real-time updates (overkill for this use case)
- Three.js/WebGL 3D visualization (too complex, 2D sufficient)
- rosbridge_suite integration (avoided for clean Docker environment)
- Remote control via web interface (safety violation)
- Video streaming in dashboard (out of scope per PROJECT.md)
- Real-time bidirectional control (safety constraint)

</deferred>

<risks>
## Safety Risk Assessment

### System Risks
| Risk | Severity | Mitigation |
|------|----------|------------|
| Remote control command injection | CRITICAL | Read-only GET interface only; reject POST/PUT/DELETE |
| Port conflict on startup | LOW | Auto-fallback 5000→5001 with clear logging |
| Thread race condition | MEDIUM | Thread-safe global variables with locks |
| Bandwidth saturation from polling | LOW | 5-10 Hz polling rate, not WebSocket |
| Stale data display | MEDIUM | Timestamp all data, show age indicator |
| Flask debug mode in production | MEDIUM | Explicitly disable debug mode, use production WSGI |

### Performance Risks
| Risk | Severity | Mitigation |
|------|----------|------------|
| High CPU from Canvas rendering | LOW | Simple 2D scatter plot, not complex graphics |
| Memory leak from global variables | LOW | Bounded queues, periodic cleanup |
| Large YAML file loading | LOW | Waypoint database typically small (<100 waypoints) |

</risks>

---

*Phase: 05-web-dashboard*
*Context finalized: 2026-03-16*
