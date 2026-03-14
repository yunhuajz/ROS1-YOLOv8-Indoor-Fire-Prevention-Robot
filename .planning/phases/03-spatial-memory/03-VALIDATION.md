---
phase: 3
slug: spatial-memory
status: validated
nyquist_compliant: true
wave_0_complete: true
created: 2026-03-14
---

# Phase 3 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 7.x |
| **Config file** | src/firebot_navigation/tests/ (existing from Phase 2) |
| **Quick run command** | `cd src/firebot_navigation && python3.8 -m pytest tests/test_mission_manager.py -x -v` |
| **Full suite command** | `cd src/firebot_navigation && python3.8 -m pytest tests/ -v` |
| **Estimated runtime** | ~15 seconds |

---

## Sampling Rate

- **After every task commit:** Run quick unit tests for modified module
- **After every plan wave:** Run full test suite
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 30 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 03-01-01 | 01 | 1 | NAV-06 | unit | `pytest tests/test_waypoint_database.py -x -v` | W0 | green |
| 03-01-02 | 01 | 1 | NAV-06 | unit | `grep "os.rename\|os.replace" nodes/waypoint_database.py` | W0 | green |
| 03-02-01 | 02 | 1 | NAV-07 | unit | `pytest tests/test_mission_manager.py::test_blind_navigation -x -v` | W0 | green |
| 03-02-02 | 02 | 1 | NAV-07 | unit | `grep "0.15" nodes/mission_manager.py` | W0 | green |
| 03-02-03 | 02 | 1 | NAV-08 | unit | `pytest tests/test_mission_manager.py::test_searching_state -x -v` | W0 | green |
| 03-02-04 | 02 | 1 | NAV-08 | unit | `grep "0.3" nodes/mission_manager.py` | W0 | green |
| 03-02-05 | 02 | 1 | NAV-09 | unit | `pytest tests/test_mission_manager.py::test_prepointing -x -v` | W0 | green |
| 03-02-06 | 02 | 1 | NAV-09 | unit | `grep "atan2" nodes/mission_manager.py` | W0 | green |
| 03-02-07 | 02 | 1 | INF-08 | unit | `pytest tests/test_safe_mode.py -x -v` | W0 | green |
| 03-02-08 | 02 | 1 | INF-08 | unit | `grep "500" nodes/mission_manager.py` | W0 | green |
| 03-03-01 | 03 | 2 | All NAV | integration | `pytest tests/test_mission_integration.py -x -v` | W0 | green |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [x] `src/firebot_navigation/nodes/waypoint_database.py` — waypoint persistence module
- [x] `src/firebot_navigation/nodes/mission_manager.py` — mission control node
- [x] `src/firebot_navigation/tests/test_waypoint_database.py` — unit tests for NAV-06
- [x] `src/firebot_navigation/tests/test_mission_manager.py` — unit tests for NAV-07, NAV-08, NAV-09
- [x] `src/firebot_navigation/tests/test_safe_mode.py` — unit tests for INF-08
- [x] `src/firebot_navigation/msg/MissionState.msg` — custom message for state reporting

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Safe Mode trigger on real comm loss | INF-08 | Requires physical robot disconnect | 1. Run mission_manager on robot 2. Disconnect Wi-Fi 3. Verify immediate stop within 500ms |
| Blind navigation drift accumulation | NAV-07 | Requires physical odometry verification | 1. Block camera view 2. Measure actual vs reported displacement 3. Verify <10% error |
| SEARCHING marker reacquisition | NAV-08 | Requires physical markers | 1. Hide all markers from view 2. Trigger SEARCHING 3. Re-expose marker 4. Verify reacquisition |

---

## Validation Sign-Off

- [x] All tasks have `<automated>` verify or Wave 0 dependencies
- [x] Sampling continuity: no 3 consecutive tasks without automated verify
- [x] Wave 0 covers all MISSING references
- [x] No watch-mode flags
- [x] Feedback latency < 30s
- [x] `nyquist_compliant: true` set in frontmatter

**Approval:** validated 2026-03-14

---

## Validation Architecture (from RESEARCH.md)

### Dimension 1: State Transition Coverage
- Test all valid state transitions: IDLE → TRACKING → BLIND_NAV → SEARCHING → TRACKING
- Test invalid transitions are rejected (e.g., BLIND_NAV → IDLE without marker)

### Dimension 2: Boundary Conditions
- Test 1.0m fuse triggers exactly at threshold
- Test 0.15 m/s speed limit enforcement
- Test 500ms Safe Mode trigger

### Dimension 3: Error Handling
- Test corrupted YAML file handling
- Test missing waypoint ID handling
- Test malformed odometry message handling

### Dimension 4: No-TF Verification
- Verify no tf2_ros imports in mission_manager.py
- Verify algebraic transform accuracy vs ground truth

### Dimension 5: Atomic Write Verification
- Verify .tmp file creation before rename
- Verify no partial writes on crash simulation

### Dimension 6: Integration
- Test with real odom_correction.py output
- Test with real aruco_locator.py output
- Test gimbal command publication

### Dimension 7: Timing
- Verify 0.3 rad/s rotation rate in SEARCHING
- Verify pre-pointing alignment ±5° threshold

### Dimension 8: Determinism
- Same inputs → same state transitions
- Waypoint file format consistency

