---
phase: 4
plan: 01
name: YOLOv8 Fire Detector Node
status: complete
phase_slug: fire-detection
subsystem: perception
tags: [yolov8, fp16, rtx3060, sliding-window, no-tf, computer-vision]
dependency_graph:
  requires: [03-03]
  provides: [04-02, 04-03]
  affects: [mission_manager]
tech_stack:
  added: [ultralytics, pytorch-cuda118, opencv-python]
  patterns: [sliding-window-filter, no-tf-transform, compressed-image-decoding]
key_files:
  created:
    - src/firebot_perception/nodes/fire_detector.py
    - src/firebot_perception/package.xml
    - src/firebot_perception/CMakeLists.txt
    - src/firebot_perception/nodes/__init__.py
    - src/firebot_perception/tests/__init__.py
    - data/models/fire_best.pt
  modified:
    - src/firebot_msgs/msg/FireResult.msg
decisions:
  - "FP16_ENABLED constant for half=True parameter (maintainable)"
  - "SLIDING_WINDOW_SIZE=5 with maxlen parameter (flexible)"
  - "Odometry freshness check 500ms threshold"
  - "ESTIMATED_FIRE_DISTANCE=2.0m placeholder for spatial anchoring"
metrics:
  duration: 8
  completed_date: "2026-03-15"
  files_created: 6
  files_modified: 1
  lines_added: ~400
  commits: 4
---

# Phase 4 Plan 01: YOLOv8 Fire Detector Node Summary

**YOLOv8 fire detection with FP16 inference, 5-frame sliding window filter, and No-TF spatial anchoring.**

---

## Completed Work

### Task 1: Extend FireResult.msg with inference_latency field
- Added `float64 inference_latency` field for academic dashboard
- Enables Phase 5 latency reporting and performance analysis
- Commit: `a6faef4`

### Task 2: Create firebot_perception package structure
- Created ROS package with proper dependencies (rospy, sensor_msgs, nav_msgs, firebot_msgs)
- Added CMakeLists.txt with install rules for fire_detector.py
- Created nodes/ and tests/ directories with __init__.py files
- Commit: `d91594e`

### Task 3: Implement fire_detector.py node
Complete YOLOv8 inference node with:
- **Python 3.8 shebang**: Strict isolation from ROS Melodic Python 2.7
- **YOLOv8 FP16 inference**: `half=True`, `device=0` for RTX 3060 Tensor Cores
- **5-frame sliding window**: `deque(maxlen=5)` with 3/5 threshold for false positive suppression
- **CompressedImage decoding**: `cv2.imdecode(np.frombuffer(...), cv2.IMREAD_COLOR)` pattern
- **No-TF spatial anchoring**: Algebraic transform `fire_x = robot_x + dist * cos(robot_yaw + pan_offset)`
- **Odometry freshness check**: Skip spatial anchoring if >500ms old
- **Rolling latency average**: 30-sample window for stable dashboard metrics
- Commit: `78139cc`

### Task 4: Create model placeholder
- Added data/models/fire_best.pt placeholder with training documentation
- Commit: `eb71047`

---

## Requirements Satisfied

| Requirement | Status | Implementation |
|-------------|--------|----------------|
| DET-01 | Complete | YOLOv8 FP16 on RTX 3060 (half=True, device=0) |
| DET-02 | Complete | 5-frame sliding window, 3/5 threshold |
| DET-03 | Complete | FireResult with inference_latency field |
| DET-04 | Complete | Confidence threshold 0.5 (CONFIDENCE_THRESHOLD constant) |
| DET-05 | Complete | CompressedImage input, cv2.imdecode pattern |

---

## Key Implementation Details

### Sliding Window Filter
```python
class SlidingWindowFilter:
    """5-frame sliding window with 3/5 threshold."""
    def __init__(self, size=5, threshold=3):
        self.window = deque(maxlen=size)  # O(1) append/pop
```

### No-TF Spatial Anchoring
```python
# Algebraic projection without tf2_ros
pan_offset = (center_x - 640/2) / pixels_per_rad
fire_x = robot_x + dist * cos(robot_yaw + pan_offset)
fire_y = robot_y + dist * sin(robot_yaw + pan_offset)
```

### Locked Constants
| Constant | Value | Purpose |
|----------|-------|---------|
| CONFIDENCE_THRESHOLD | 0.5 | Detection confidence floor |
| INPUT_RESOLUTION | 640 | YOLO input size |
| SLIDING_WINDOW_SIZE | 5 | FIFO queue length |
| SLIDING_WINDOW_THRESHOLD | 3 | Confirm threshold (3/5) |
| FP16_ENABLED | True | RTX 3060 Tensor Cores |
| ODOM_FRESHNESS_THRESHOLD | 0.5s | Max odometry age |

---

## Integration Points

### Subscribes To
- `/usb_cam/image_raw/compressed` (CompressedImage) - camera input
- `/firebot/odom_corrected` (Odometry) - spatial anchoring source

### Publishes To
- `/firebot/detection_result` (FireResult) - filtered detection output

### State Machine Status Values
- `SEARCHING` - No fire detected
- `DETECTED` - Fire confirmed (3/5 threshold met)
- `CONFIRMED` - Fire stable (5/5 frames)
- `LOST` - Fire no longer detected

---

## Verification Results

All automated checks passed:
- [x] Python 3.8 shebang present
- [x] No tf2_ros imports (No-TF verified)
- [x] half=True for FP16 inference
- [x] device=0 for RTX 3060
- [x] maxlen=5 for sliding window
- [x] cv2.imdecode pattern present
- [x] CompressedImage subscriber
- [x] Odometry subscriber
- [x] FireResult publisher
- [x] inference_latency field in message

---

## Deviations from Plan

None - plan executed exactly as written.

---

## Commits

| Hash | Type | Description |
|------|------|-------------|
| a6faef4 | feat | Extend FireResult.msg with inference_latency field |
| d91594e | feat | Create firebot_perception package structure |
| 78139cc | feat | Implement fire_detector.py YOLOv8 node |
| eb71047 | chore | Add YOLOv8 model placeholder |

---

## Next Steps

- **04-02**: Unit and integration tests for fire_detector.py
- **04-03**: Launch file configuration

---

*Summary created: 2026-03-15*
*Phase 4 Plan 01 Complete*
