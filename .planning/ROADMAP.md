# Roadmap: FireBot v10.0

**Created:** 2026-03-14
**Core Value:** Autonomous 0→1→2→1→0 patrol loop with zero false-positive fire detection

## Phase Overview

| # | Phase | Goal | Requirements | Success Criteria |
|---|-------|------|--------------|------------------|
| 1 | Infrastructure | Robust distributed compute foundation | INF-01 to INF-08 | Network auto-config, Safe Mode, commander script working |
| 2 | Navigation Core | Accurate movement with compensated odometry | NAV-01 to NAV-05 | 26.08x scale, 0.001 deadzone, ArUco detection |
| 3 | Spatial Memory | Complete    | 2026-03-14 | 116 tests, mission.launch, blind nav + SEARCHING |
| 4 | Fire Detection | YOLOv8 inference pipeline | DET-01 to DET-05 | Real-time fire detection with 5-frame filtering |
| 5 | Web Dashboard | Monitoring and reporting | WEB-01 to WEB-06 | Real-time dashboard + academic reports |
| 6 | Brain Activation | P-control rotation, distance-based transitions | REQ-06-01 to REQ-06-06 | Pinhole distance, P-control, complete autonomous loop |

## Phase Details

### Phase 1: Infrastructure
**Goal:** Establish robust distributed compute foundation with automatic network discovery and safety mechanisms

**Requirements:** INF-01, INF-02, INF-03, INF-04, INF-05, INF-06, INF-07, INF-08

**Plans:** 4 plans in 3 waves

**Plan list:**
- [x] 01-01-PLAN.md — Create ROS message package (FireResult.msg)
- [x] 01-02-PLAN.md — Create utility library and Docker configuration
- [x] 01-03-PLAN.md — Create commander script with --fast flag
- [x] 01-04-PLAN.md — Document Safe Mode architecture (deferred to Phase 3)

**Success Criteria:**
1. `./firebot_commander.sh` successfully detects local IP (auto or FORCE_IP override)
2. Pre-flight check fails gracefully with clear error if robot master unreachable
3. Time sync function executes without SSH authentication prompts (key-based)
4. ROS environment correctly exported (MASTER_URI, ROS_IP)
5. Catkin workspace builds FireResult.msg successfully
6. `--fast` flag skips compilation when requested
7. `LIBGL_ALWAYS_SOFTWARE=1` prevents GUI crashes in Docker
8. Safe Mode architecture documented for Phase 3 implementation

**Notes:**
- Critical path: All subsequent phases depend on this infrastructure
- Wave 1 (01-01): Message package - foundation, no dependencies
- Wave 2 (01-02): Utility library - functions for commander
- Wave 3 (01-03, 01-04): Commander script + Safe Mode docs - depends on Waves 1-2
- Risk: SSH key setup for time sync must be documented
- Docker rendering is common pain point — LIBGL export essential

### Phase 2: Navigation Core
**Goal:** Enable accurate robot movement with compensated odometry and marker detection

**Requirements:** NAV-01, NAV-02, NAV-03, NAV-04, NAV-05

**Plans:** 3/3 plans complete

**Plan list:**
- [x] 02-01-PLAN.md — Create odometry correction node (26.08x scale + deadzone)
- [x] 02-02-PLAN.md — Create ArUco marker detection node (distance estimation)
- [x] 02-03-PLAN.md — Create launch file and integration tests

**Success Criteria:**
1. ArUco markers detected at 10+ Hz with accurate corner positions
2. Monocular distance estimation achieves <5% error at 1-3m range
3. No-TF odometry subscriber receives and parses /firebot/odom_corrected
4. 26.08x compensation produces metrically accurate positions
5. Velocity deadzone eliminates jitter at low speeds

**Notes:**
- fx=455.74 calibration parameter critical for distance accuracy
- No-TF approach avoids Python 2/3 conflicts
- Test with measured ground truth for compensation validation
- Wave 1 (02-01, 02-02): Independent nodes - odom_correction and aruco_locator can run in parallel
- Wave 2 (02-03): Integration - launch file depends on both nodes existing

### Phase 3: Spatial Memory
**Goal:** Implement waypoint persistence and resilient navigation with blind recovery

**Requirements:** NAV-06, NAV-07, NAV-08, NAV-09, INF-08

**Plans:** 3/3 plans complete

**Plan list:**
- [x] 03-01-PLAN.md — Create waypoint database module (atomic YAML persistence)
- [x] 03-02-PLAN.md — Create mission manager node (state machine + blind nav + SEARCHING)
- [x] 03-03-PLAN.md — Create launch file and integration tests

**Success Criteria:**
1. Waypoints saved to YAML with timestamps and coordinates (NAV-06)
2. Robot dead-reckons 0.5-1m without markers while maintaining <10% position error (NAV-07)
3. SEARCHING state triggers after 1m blind travel or confidence threshold (NAV-08)
4. SEARCHING recovery reacquires markers within 30 seconds (NAV-08)
5. Pre-pointing smooths transitions between waypoints (NAV-09)
6. Safe Mode triggers emergency brake on 500ms odom silence (INF-08)
7. **All 116 tests passing**
8. **mission.launch launches complete navigation stack**

**Notes:**
- 0→1→2→1→0 loop requires reliable waypoint memory
- Blind navigation safety: Safe Mode still active during dead reckoning
- Pre-pointing improves patrol smoothness
- Wave 1 (03-01): Waypoint database - pure Python, no dependencies
- Wave 2 (03-02): Mission manager - depends on waypoint database
- Wave 3 (03-03): Integration - launch file depends on all nodes
- **Completed:** 2026-03-14

### Phase 4: Fire Detection
**Goal:** Deploy YOLOv8 inference with bandwidth optimization and false positive suppression

**Requirements:** DET-01, DET-02, DET-03, DET-04, DET-05

**Plans:** 3 plans in 3 waves

**Plan list:**
- [ ] 04-01-PLAN.md — Create fire_detector.py node (YOLOv8 FP16, sliding window filter)
- [ ] 04-02-PLAN.md — Create unit and integration tests
- [ ] 04-03-PLAN.md — Create perception.launch and configuration

**Success Criteria:**
1. YOLOv8 inference runs at 15+ FPS on RTX 3060 with FP16 (DET-01)
2. 5-frame sliding window with 3/5 threshold reduces false positives to <1% (DET-02)
3. FireResult.msg includes inference_latency field for dashboard (DET-03)
4. 0.5 confidence threshold locked and enforced (DET-04)
5. CompressedImage input with cv2.imdecode (DET-05)
6. **All tests passing** (target: 15+ tests)
7. **perception.launch launches complete fire detection stack**

**Notes:**
- Wave 1 (04-01): fire_detector.py - package, message extension, YOLOv8 node
- Wave 2 (04-02): Tests - unit tests (sliding window, constants, No-TF), integration tests
- Wave 3 (04-03): Launch file - perception.launch with model path parameter
- RTX 3060 on laptop handles all inference (device=0, half=True)
- Strict Python 3.8 shebang isolation from ROS Melodic Python 2.7
- No-TF architecture: algebraic transforms only (fire_x = robot_x + dist * cos(robot_yaw + pan_offset))
- cv2.imdecode REQUIRED pattern from aruco_locator.py
- Locked constants: 0.5 threshold, 640x640 resolution, 5-frame window

### Phase 5: Web Dashboard
**Goal:** Real-time monitoring and post-mission academic reporting

**Requirements:** WEB-01, WEB-02, WEB-03, WEB-04, WEB-05, WEB-06

**Plans:** 3 plans in 3 waves

**Plan list:**
- [ ] 05-01-PLAN.md — Flask dashboard server with thread-safe ROS bridge
- [ ] 05-02-PLAN.md — Academic report generator (Markdown + JSON)
- [ ] 05-03-PLAN.md — Waypoint visualization with Canvas

**Success Criteria:**
1. Flask dashboard accessible at http://localhost:5000 (with 5001 fallback)
2. Pose coordinates update at 5+ Hz via frontend polling
3. Inference FPS and bandwidth displayed in real-time
4. Academic report auto-generated with charts (latency, drift, confidence curves)
5. Waypoint visualization overlays YAML data on map
6. GET-only API safety enforced (POST returns 405)
7. All 15+ tests passing

**Notes:**
- Wave 1 (05-01): Dashboard server - Flask + rospy threading, 3-column SPA
- Wave 2 (05-02): Report generator - standalone + ROS node, statistics module
- Wave 3 (05-03): Waypoint viz - Canvas 2D, coordinate transforms, YAML loading
- Dashboard serves dual purpose: operations + research validation
- Academic reports use Markdown with embedded JSON for thesis toolchain
- No-TF architecture: display raw compensated coordinates
- Thread-safe state buffer with queue.Queue(maxsize=N) for bounded memory
- Coordinate transform: ctx.scale(1, -1) to flip Y for robot frame (x fwd, y left)

## Success Criteria Summary

**Phase 1 (Infrastructure):**
- Commander script auto-configures network
- Safe Mode triggers on comm loss
- Docker GUI tools stable

**Phase 2 (Navigation Core):**
- Marker detection accurate
- Odometry compensated and stable

**Phase 3 (Spatial Memory):**
- Waypoints persist across restarts
- Blind nav + SEARCHING recovery reliable

**Phase 4 (Fire Detection):**
- YOLOv8 real-time inference
- <1% false positive rate

**Phase 5 (Web Dashboard):**
- Real-time monitoring functional
- Academic reports auto-generated

## Dependency Graph

```
Phase 1 (Infrastructure)
    ↓
Phase 2 (Navigation Core)
    ↓
Phase 3 (Spatial Memory)
    ↓
Phase 4 (Fire Detection) ← Phase 1
    ↓
Phase 5 (Web Dashboard) ← Phase 3, Phase 4
```

### Phase 6: Brain Activation & Logic Closure

**Goal:** Complete autonomous brain activation with P-control rotation, distance-based state transitions, and dynamic distance calculation

**Requirements:** REQ-06-01, REQ-06-02, REQ-06-03, REQ-06-04, REQ-06-05, REQ-06-06

**Depends on:** Phase 5

**Plans:** 4 plans in 4 waves

**Plan list:**
- [x] 06-01-PLAN.md — FireResult message extension (center_x, center_y, bbox_width, bbox_height)
- [x] 06-02-PLAN.md — Dynamic distance calculation with pinhole camera model
- [ ] 06-03-PLAN.md — P-control rotation for TRACKING
- [x] 06-04-PLAN.md — ArUco zombie code removal and complete brain activation

**Success Criteria:**
1. FireResult.msg includes all spatial fields for detection positioning
2. Distance calculated dynamically using (0.081 * 455.74) / pixel_width formula
3. Fallback to bbox_height when bbox_width unavailable
4. All distance calculation unit tests pass (8/8)
5. ArUco zombie code removed from mission_manager.py
6. MissionState message type verified at _status_pub

**Notes:**
- Wave 1 (06-01): FireResult message extension - foundation for spatial data
- Wave 2 (06-02): Dynamic distance calculation - enables accurate positioning
- Wave 3 (06-03): P-control rotation - active fire tracking
- Wave 4 (06-04): ArUco cleanup and complete brain activation - full autonomous loop

---
*Last updated: 2026-03-20 after 06-04 execution - 3/4 plans complete*
