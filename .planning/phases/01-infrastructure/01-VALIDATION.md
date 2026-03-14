---
phase: 1
slug: infrastructure
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-14
---

# Phase 1 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | bats (bash testing) + rostest |
| **Config file** | tests/bats/bats.conf (Wave 0 installs) |
| **Quick run command** | `bats tests/bats/*.bats` |
| **Full suite command** | `catkin_make run_tests_firebot_msgs` |
| **Estimated runtime** | ~15 seconds |

---

## Sampling Rate

- **After every task commit:** Run `bats tests/bats/*.bats` for bash functions
- **After every plan wave:** Run full suite (bash tests + rostest if applicable)
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 30 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 01-01-01 | 01 | 1 | INF-01 | unit | `bats tests/bats/test_ip_detection.bats` | ❌ W0 | ⬜ pending |
| 01-01-02 | 01 | 1 | INF-02 | unit | `bats tests/bats/test_preflight.bats` | ❌ W0 | ⬜ pending |
| 01-01-03 | 01 | 1 | INF-03 | unit | `bats tests/bats/test_sync_time.bats` | ❌ W0 | ⬜ pending |
| 01-02-01 | 02 | 1 | INF-04 | unit | `bats tests/bats/test_ros_env.bats` | ❌ W0 | ⬜ pending |
| 01-02-02 | 02 | 1 | INF-06 | unit | `bats tests/bats/test_build_workspace.bats` | ❌ W0 | ⬜ pending |
| 01-03-01 | 03 | 2 | INF-05 | integration | `rostest firebot_msgs test_fire_result_msg.test` | ❌ W0 | ⬜ pending |
| 01-04-01 | 04 | 2 | INF-07 | manual | N/A | N/A | ⬜ pending |
| 01-05-01 | 05 | 3 | INF-08 | design | Documentation review | N/A | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/bats/bats.conf` — bats configuration
- [ ] `tests/bats/test_ip_detection.bats` — IP detection tests
- [ ] `tests/bats/test_preflight.bats` — preflight check tests
- [ ] `tests/bats/test_sync_time.bats` — time sync tests
- [ ] `tests/bats/test_ros_env.bats` — ROS environment tests
- [ ] `tests/bats/test_build_workspace.bats` — build script tests

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Docker GUI stability | INF-07 | Requires Docker container with GUI tools | 1. Start Docker container<br>2. Run `export LIBGL_ALWAYS_SOFTWARE=1`<br>3. Launch rviz<br>4. Verify no OpenGL crashes |
| Safe Mode trigger latency | INF-08 | Requires physical robot connection | 1. Document architecture in code<br>2. Phase 3 implements actual trigger<br>3. Verify 500ms threshold in design doc |

*All other behaviors have automated verification.*

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 30s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
