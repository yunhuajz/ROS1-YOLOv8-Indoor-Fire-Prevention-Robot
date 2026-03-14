# Requirements: FireBot v10.0

**Defined:** 2026-03-14
**Core Value:** Complete autonomous 0→1→2→1→0 patrol loop with zero false-positive fire detection

## v1 Requirements

### INF - Infrastructure

- [ ] **INF-01**: IP auto-detection via `hostname -I | awk '{print $1}'` with FORCE_IP override
- [ ] **INF-02**: Pre-flight connectivity check via `nc -zv 192.168.31.154 11311` with error handling
- [ ] **INF-03**: Time synchronization via SSH to robot: `ssh pi@192.168.31.154 "sudo date -s '$(date)'"`
- [ ] **INF-04**: Environment export (ROS_MASTER_URI, ROS_IP) in commander script
- [ ] **INF-05**: Catkin workspace with message_generation for FireResult.msg
- [ ] **INF-06**: firebot_commander.sh with --fast/-f flag to skip compilation
- [ ] **INF-07**: Docker LIBGL_ALWAYS_SOFTWARE=1 export for GUI tools
- [ ] **INF-08**: Safe Mode trigger on communication loss (immediate stop)

### NAV - Navigation

- [ ] **NAV-01**: ArUco marker detection with semantic mapping
- [ ] **NAV-02**: Monocular distance estimation (fx=455.74 calibration)
- [ ] **NAV-03**: No-TF odometry processing from /firebot/odom_corrected
- [ ] **NAV-04**: 26.08x linear odometry compensation
- [ ] **NAV-05**: Velocity deadzone filtering
- [ ] **NAV-06**: Waypoint persistence in YAML format
- [ ] **NAV-07**: Blind navigation (0.5-1m dead reckoning) on marker loss
- [ ] **NAV-08**: SEARCHING state recovery (rotate to reacquire markers)
- [ ] **NAV-09**: Pre-pointing for smooth waypoint transitions

### DET - Fire Detection

- [ ] **DET-01**: YOLOv8 inference on RTX 3060
- [ ] **DET-02**: 5-frame sliding window for false positive suppression
- [ ] **DET-03**: FireResult message definition (compressed JPEG)
- [ ] **DET-04**: Confidence threshold configuration
- [ ] **DET-05**: Bandwidth-optimized image transport

### WEB - Dashboard

- [ ] **WEB-01**: Flask-based real-time monitoring dashboard
- [ ] **WEB-02**: Pose coordinate display (x, y, theta)
- [ ] **WEB-03**: Inference FPS monitoring
- [ ] **WEB-04**: Network bandwidth utilization display (MB/s)
- [ ] **WEB-05**: Post-mission academic report generation
- [ ] **WEB-06**: Waypoint visualization from waypoint_database.yaml

## v2 Requirements

### Advanced Features

- **ADV-01**: Multi-robot coordination
- **ADV-02**: Cloud-based log aggregation
- **ADV-03**: Automated mission scheduling
- **ADV-04**: Predictive maintenance alerts

## Out of Scope

| Feature | Reason |
|---------|--------|
| ROS2/Noetic migration | Hardware driver locked to Melodic for v10.0 stability |
| Real-time bidirectional control | Monitoring-only per safety requirements |
| Native mobile app | Web-first approach sufficient |
| Video streaming | JPEG frames only — bandwidth constraint |
| Voice alerts | Not required for industrial deployment |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| INF-01 | Phase 1 | Pending |
| INF-02 | Phase 1 | Pending |
| INF-03 | Phase 1 | Pending |
| INF-04 | Phase 1 | Pending |
| INF-05 | Phase 1 | Pending |
| INF-06 | Phase 1 | Pending |
| INF-07 | Phase 1 | Pending |
| INF-08 | Phase 1 | Pending |
| NAV-01 | Phase 2 | Pending |
| NAV-02 | Phase 2 | Pending |
| NAV-03 | Phase 2 | Pending |
| NAV-04 | Phase 2 | Pending |
| NAV-05 | Phase 2 | Pending |
| NAV-06 | Phase 3 | Pending |
| NAV-07 | Phase 3 | Pending |
| NAV-08 | Phase 3 | Pending |
| NAV-09 | Phase 3 | Pending |
| DET-01 | Phase 4 | Pending |
| DET-02 | Phase 4 | Pending |
| DET-03 | Phase 4 | Pending |
| DET-04 | Phase 4 | Pending |
| DET-05 | Phase 4 | Pending |
| WEB-01 | Phase 5 | Pending |
| WEB-02 | Phase 5 | Pending |
| WEB-03 | Phase 5 | Pending |
| WEB-04 | Phase 5 | Pending |
| WEB-05 | Phase 5 | Pending |
| WEB-06 | Phase 5 | Pending |

**Coverage:**
- v1 requirements: 25 total
- Mapped to phases: 25
- Unmapped: 0 ✓

---
*Requirements defined: 2026-03-14*
*Last updated: 2026-03-14 after initial definition*
