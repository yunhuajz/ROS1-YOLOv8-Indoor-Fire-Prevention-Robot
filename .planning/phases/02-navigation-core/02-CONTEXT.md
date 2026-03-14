# Phase 2: Navigation Core - Context

**Gathered:** 2026-03-14
**Status:** Ready for planning

<domain>
## Phase Boundary

Build navigation core with two ROS nodes: odom_correction.py (applies 26.08x scale compensation and velocity deadzone) and aruco_locator.py (detects ArUco markers with monocular distance estimation). Enable accurate robot movement with compensated odometry and visual marker detection. No-TF architecture enforced — all coordinate transforms via algebraic projection.

</domain>

<decisions>
## Implementation Decisions

### Odometry Correction (odom_correction.py)
- **Scale factor**: ODOM_SCALE = 26.08 (linear compensation for physical scale recalibration)
  - Applies to BOTH position (x, y) AND velocity (vx, vy)
- **Velocity deadzone**: abs(vx) < 0.001 m/s AND abs(vy) < 0.001 m/s → force BOTH to 0 (prevent静止漂移)
- **Input topic**: /odom (Transbot chassis standard output)
- **Output topic**: /firebot/odom_corrected (nav_msgs/Odometry)
- **Architecture**: Middleware pattern — subscribe, transform, publish
- **No-TF**: No tf2_ros imports

### ArUco Marker Detection (aruco_locator.py)
- **Dictionary**: DICT_4X4_50 (optimized for 0.081m physical markers, better远距离识别率 under compression)
- **Marker size**: 0.081 meters (physical dimension)
- **Corner refinement**: CORNER_REFINE_SUBPIX (亚像素级精化 for stable distance estimation)
- **Focal length**: fx = 455.74 (calibration constant for monocular distance)
- **Image source**: /usb_cam/image_raw/compressed (bandwidth optimization)
- **Image decoding**: cv2.imdecode REQUIRED — `cv2.imdecode(np.frombuffer(msg.data, np.uint8), cv2.IMREAD_COLOR)`
- **Distance formula**: HARD CODED — `distance = (0.081 * 455.74) / perceived_width_pixels`
- **Output metrics**: marker_id, marker_dist (meters), marker_center_x (pixels)
- **No-TF**: No coordinate transforms in this node

### Coordinate System
- **marker_center_x**: Image absolute pixel coordinate (0 at left, 640 at right for VGA)
- **Rationale**: Keep locator node pure (perception only), let control logic handle center deviation
- **Resolution assumption**: VGA (640x480) — adaptive if different

### No-TF Architecture
- **Constraint**: No tf2_ros library imports (avoid Python 2/3 binary conflicts)
- **Also forbidden**: tf.TransformBroadcaster, tf.TransformListener, any tf imports
- **Transform method**: Algebraic projection in downstream nodes
- **Robot-to-camera offset**: Deferred to control logic (Phase 3)
- **Verification**: grep -r "tf2_ros\|TransformBroadcaster" src/firebot_navigation/nodes/ must return nothing

### Environment
- **Shebang**: `#!/usr/bin/env python3.8` (strict enforcement)
- **Python version**: 3.8 only
- **OpenCV**: cv2 with compressed image support

### Claude's Discretion
- Node file organization (src/navigation/ vs src/firebot_navigation/)
- Exact CV2 ArUco API usage (cv2.aruco vs cv2.aruco_ArucoDetector)
- Launch file structure and naming
- Parameter loading method (rospy.get_param vs yaml)
- Exception handling granularity
- Logging verbosity levels

</decisions>

<specifics>
## Specific Ideas

- "DICT_4X4_50 optimized for 1MB/s bandwidth environment with compressed streams"
- "亚像素级角点检测 required for precise distance estimation with fx=455.74"
- "感知与控制解耦 — locator 只输出原始感知数据，控制逻辑处理偏差"
- "odom_correction as middleware — transparent transformation pipeline"
- "Hardcoded distance formula: (0.081 * 455.74) / pixel_width — no variable substitution"
- "cv2.imdecode REQUIRED for CompressedImage — cannot use msg.data directly"
- "Scale 26.08 applies to BOTH position (x, y) AND velocity (vx, vy)"
- "Deadzone 0.001 m/s applies to BOTH vx AND vy components"

</specifics>

<code_context>
## Existing Code Insights

### Reusable Assets
- firebot_msgs/msg/FireResult.msg (from Phase 1) — pattern for custom message definitions
- scripts/lib/firebot_utils.sh — network and ROS environment utilities

### Established Patterns
- ROS Melodic + Python 3.8 hybrid (No-TF to avoid binary conflicts)
- Compressed image transport for bandwidth optimization
- Middleware node pattern (subscribe → process → publish)

### Integration Points
- /odom topic from Transbot driver (input to odom_correction)
- /usb_cam/image_raw/compressed from camera driver (input to aruco_locator)
- /firebot/odom_corrected output feeds Phase 3 navigation logic
- aruco_locator output feeds Phase 3 control nodes

</code_context>

<deferred>
## Deferred Ideas

- Robot center-to-camera displacement transform (Phase 3 control logic)
- Camera-to-world coordinate projection (Phase 3 spatial memory)
- Marker semantic mapping (Phase 3 waypoint system)
- Blind navigation / dead reckoning (Phase 3)
- SEARCHING state recovery (Phase 3)

</deferred>

---

*Phase: 02-navigation-core*
*Context gathered: 2026-03-14*
