---
phase: "05"
plan: "02"
subsystem: "firebot_web"
tags: ["academic", "reporting", "statistics", "markdown", "json"]
dependency_graph:
  requires: ["05-01"]
  provides: ["05-03"]
  affects: []
tech_stack:
  added: ["statistics", "dataclasses", "pathlib", "json"]
  patterns: ["Markdown with embedded JSON", "Linear interpolation percentiles", "Drift rate calculation"]
key_files:
  created:
    - src/firebot_web/scripts/generate_report.py
    - src/firebot_web/nodes/report_generator.py
    - tests/test_report_generator.py
    - tests/test_statistics.py
    - reports/.gitkeep
  modified: []
decisions:
  - "Linear interpolation for percentiles (not nearest-rank) for smoother academic analysis"
  - "JSON blocks embedded in Markdown for machine-parseable thesis toolchain"
  - "Drift rate calculated as avg_drift / total_distance (meters per meter traveled)"
  - "Report triggered automatically on mission state IDLE transition"
metrics:
  duration_minutes: 25
  completed_date: "2026-03-16"
  tests_passed: 64
  lines_of_code: 1570
---

# Phase 5 Plan 2: Academic Report Generator Summary

**One-liner:** Academic report generator producing Markdown reports with embedded JSON data blocks for thesis toolchain integration, including latency histograms, drift analysis, patrol completion stats, and fire detection summaries.

## Implementation Summary

### Task 1: Create generate_report.py (Standalone Script)

Created `/home/yh/fire/src/firebot_web/scripts/generate_report.py` with:

**AcademicReportGenerator class:**
- Data collection for latency, positions, mission data, fire detection events
- Report generation with 4 sections: Latency Analysis, Drift Analysis, Patrol Completion, Fire Detection Summary
- Timestamped filename generation (`firebot_report_{mission_id}_{timestamp}.md`)

**Statistical Functions:**
- `calculate_percentiles(data, percentiles)`: Linear interpolation for p50, p90, p95, p99 with mean, std, min, max
- `calculate_drift_rate(positions, reference_positions)`: Odometry accuracy analysis with drift rate in m/m
- `calculate_patrol_stats(...)`: Mission completion metrics with searching event tracking

**Report Format:**
```markdown
# FireBot Mission Report
**Generated:** 2026-03-16T14:17:37

## Latency Analysis
```json
{"latencies": [...], "mean": 14.29, "p50": 14.2, "p99": 15.96, ...}
```

## Drift Analysis
```json
{"drift_rate_m_per_m": 0.002, "total_distance_m": 9.53, ...}
```
```

### Task 2: Create report_generator.py (ROS Node)

Created `/home/yh/fire/src/firebot_web/nodes/report_generator.py` with:

**ReportGeneratorNode class:**
- Subscribes to `/firebot/mission_status` (MissionState) - mission tracking
- Subscribes to `/firebot/detection_result` (FireResult) - latency & fire events
- Subscribes to `/firebot/odom_corrected` (Odometry) - position tracking
- Auto-generates report on mission completion (state transition to IDLE)
- Manual trigger via `/firebot/generate_report` service (std_srvs/Trigger)
- Publishes report paths to `/firebot/report_generated` topic

### Task 3: Create tests/test_report_generator.py

**25 unit tests covering:**
- Report structure (title, timestamp, all 4 sections)
- Section ordering (Latency → Drift → Patrol → Fire)
- JSON embedding (all 4 sections have parseable JSON)
- Markdown validity (proper headers, closed code blocks, horizontal rule)
- File saving (creates file, contains mission ID, readable content)

### Task 4: Create tests/test_statistics.py

**39 unit tests covering:**
- Mean calculation (simple, single value, empty, negative, decimal, large values)
- Percentile calculation (p50, p99, multiple percentiles, ordering)
- Drift rate calculation (linear paths, reference comparison, no drift)
- Patrol stats (completion rates, duration conversion, searching events)
- Edge cases (identical values, two values, negative coordinates)

### Task 5: Create reports/.gitkeep

Ensures the `reports/` directory exists in git for report output.

## Verification

### Test Results
```
tests/test_report_generator.py: 25 PASSED
tests/test_statistics.py: 39 PASSED
Total: 64 tests passed
```

### Sample Report Generated
```bash
$ python src/firebot_web/scripts/generate_report.py --sample
Sample report generated: reports/firebot_report_sample_20260316_141737.md
```

Report contains all required sections with valid JSON embedded.

### File Check
- [x] src/firebot_web/scripts/generate_report.py (350+ lines)
- [x] src/firebot_web/nodes/report_generator.py (280+ lines)
- [x] tests/test_report_generator.py (250+ lines)
- [x] tests/test_statistics.py (320+ lines)
- [x] reports/.gitkeep

## Deviations from Plan

None - plan executed exactly as written.

## Key Design Decisions

1. **Linear Interpolation for Percentiles**: Used `(p/100) * (n-1)` with linear interpolation between indices rather than nearest-rank method, providing smoother percentile values for academic analysis.

2. **Embedded JSON in Markdown**: All data sections use ` ```json ` code blocks containing machine-parseable JSON, enabling automated thesis toolchain extraction while maintaining human readability.

3. **Drift Rate Metric**: Calculated as `avg_drift_m / total_distance_m` (meters of drift per meter traveled), providing a normalized accuracy metric comparable across different mission lengths.

4. **Mission Auto-Trigger**: Reports generated automatically when mission state transitions from active to IDLE, ensuring reports are always created without manual intervention.

## Commits

| Hash | Message | Files |
|------|---------|-------|
| ddff3ec | feat(05-02): implement academic report generator | All 5 files |

## Next Steps

Ready for Plan 05-03: Waypoint visualization with 2D Canvas.
