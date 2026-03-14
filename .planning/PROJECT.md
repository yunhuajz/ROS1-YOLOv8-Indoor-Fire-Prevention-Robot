# FireBot v10.0

## What This Is

FireBot v10.0 is an industrial-grade indoor fire patrol inspection system built on ROS Melodic. It replaces inefficient manual inspection with an autonomous mobile robot featuring "spatial memory" and "self-healing" capabilities for navigating smoke-filled industrial environments.

The system uses a distributed compute architecture: the robot (192.168.31.154) handles hardware drivers and data acquisition, while a laptop (RTX 3060) performs heavy inference (YOLOv8 fire detection) and SLAM mapping.

## Core Value

The system must complete a full autonomous 0→1→2→1→0 patrol loop with zero false-positive fire detection reports — proving viability for unsupervised industrial deployment.

## Requirements

### Validated

(None yet — ship to validate)

### Active

- [ ] Distributed infrastructure with automatic network discovery and Safe Mode triggers
- [ ] YOLOv8-based fire detection with 5-frame sliding window filtering
- [ ] ArUco marker semantic navigation with monocular distance estimation
- [ ] No-TF odometry processing with 26.08x linear compensation
- [ ] Blind navigation (0.5-1m dead reckoning) with SEARCHING recovery
- [ ] Waypoint persistence and spatial memory (YAML-based)
- [ ] Flask-based Web dashboard with real-time monitoring
- [ ] Academic performance report generation

### Out of Scope

- ROS2/Noetic migration — locked to Melodic for hardware driver stability
- Real-time chat functionality — monitoring only, no bidirectional control
- Mobile app — web-first interface
- Video recording/streaming — JPEG compressed frames only (bandwidth constraint)

## Context

**Hardware Platform:** Transbot chassis with Ubuntu 18.04 + ROS Melodic
**Compute:** Distributed — Raspberry Pi (robot) + RTX 3060 laptop (inference/SLAM)
**Environment:** Docker containers with Python 3.8 (strict shebang enforcement)
**Network:** Fixed IP deployment (192.168.31.154) with configurable override
**Key Challenge:** Python 2.7/3.8 binary compatibility requires No-TF architecture

## Constraints

- **OS**: Ubuntu 18.04 (Docker) — Transbot driver dependency
- **Middleware**: ROS Melodic — hardware compatibility locked
- **Language**: Python 3.8 via explicit shebang (`#!/usr/bin/env python3.8`)
- **Architecture**: Decentralized compute with collaborative autonomy
- **Network**: Wi-Fi bandwidth requires JPEG compression for image transport
- **Safety**: Communication loss must trigger Safe Mode (immediate stop)

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| No-TF architecture | Avoid Python 2.7/3.8 binary conflicts with tf2_ros | — Pending |
| Fixed IP deployment | Deterministic network topology in Docker | — Pending |
| JPEG compression | Wi-Fi bandwidth bottleneck mitigation | — Pending |
| 26.08x odometry compensation | Physical scale recalibration | — Pending |
| 5-frame sliding window | False positive suppression for fire detection | — Pending |

---
*Last updated: 2026-03-14 after initialization*
