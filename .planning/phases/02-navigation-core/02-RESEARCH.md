# Phase 2: Navigation Core - Research

**Researched:** 2026-03-14
**Domain:** ROS Navigation, OpenCV ArUco Detection, Monocular Distance Estimation
**Confidence:** HIGH

## Summary

Phase 2 implements the navigation core with two ROS nodes: `odom_correction.py` for odometry scale compensation (26.08x) and velocity deadzone filtering, and `aruco_locator.py` for ArUco marker detection with monocular distance estimation. The architecture follows the No-TF constraint established in Phase 1, using pure algebraic transformations.

**Primary recommendation:** Use the legacy `cv2.aruco.detectMarkers` API (not the newer ArucoDetector class) for maximum compatibility with ROS Melodic's OpenCV version. Implement odometry correction as a middleware pattern with transparent passthrough of all message fields except scaled position/twist values.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- **Scale factor**: ODOM_SCALE = 26.08 (linear compensation for physical scale recalibration)
- **Velocity deadzone**: abs(v) < 0.001 m/s → force to 0 (prevent静止漂移)
- **Input topic**: /odom (Transbot chassis standard output)
- **Output topic**: /firebot/odom_corrected (nav_msgs/Odometry)
- **ArUco Dictionary**: DICT_4X4_50 (optimized for 0.081m physical markers)
- **Marker size**: 0.081 meters (physical dimension)
- **Corner refinement**: CORNER_REFINE_SUBPIX (亚像素级精化)
- **Focal length**: fx = 455.74 (calibration constant)
- **Image source**: /usb_cam/image_raw/compressed
- **Coordinate output**: Absolute pixel coordinates (0-640), perception-control decoupling
- **No-TF architecture**: No tf2_ros library imports (avoid Python 2/3 binary conflicts)
- **Environment**: ROS Melodic + Python 3.8, shebang `#!/usr/bin/env python3.8`

### Claude's Discretion
- Node file organization (src/navigation/ vs src/firebot_navigation/)
- Exact CV2 ArUco API usage (cv2.aruco vs cv2.aruco_ArucoDetector)
- Launch file structure and naming
- Parameter loading method (rospy.get_param vs yaml)
- Exception handling granularity
- Logging verbosity levels

### Deferred Ideas (OUT OF SCOPE)
- Robot center-to-camera displacement transform (Phase 3 control logic)
- Camera-to-world coordinate projection (Phase 3 spatial memory)
- Marker semantic mapping (Phase 3 waypoint system)
- Blind navigation / dead reckoning (Phase 3)
- SEARCHING state recovery (Phase 3)
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| NAV-01 | ArUco marker detection with semantic mapping | cv2.aruco.detectMarkers with DICT_4X4_50 dictionary, CORNER_REFINE_SUBPIX |
| NAV-02 | Monocular distance estimation (fx=455.74 calibration) | Distance = (fx * marker_size) / perceived_width_pixels |
| NAV-03 | No-TF odometry processing from /firebot/odom_corrected | Direct nav_msgs/Odometry field access, no tf2_ros imports |
| NAV-04 | 26.08x linear odometry compensation | Scale position.x, position.y by 26.08 constant |
| NAV-05 | Velocity deadzone filtering | abs(twist.linear.x/y) < 0.001 → set to 0 |
</phase_requirements>

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| rospy | Melodic | ROS Python client | Standard ROS Melodic Python API |
| nav_msgs | Melodic | Odometry message types | ROS standard for robot pose/velocity |
| cv2 (OpenCV) | 3.4+ (Melodic) | ArUco detection, image decoding | Ships with ROS Melodic, includes aruco contrib module |
| numpy | 1.16+ | Array operations | Required for cv2, standard for image processing |
| sensor_msgs | Melodic | CompressedImage type | ROS standard for compressed image transport |

### Installation
```bash
# ROS Melodic packages (already installed on robot)
sudo apt-get install ros-melodic-nav-msgs ros-melodic-sensor-msgs ros-melodic-geometry-msgs

# Python dependencies (development PC)
pip install numpy opencv-contrib-python==4.5.5.64  # Version compatible with ROS Melodic's OpenCV
```

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| cv2.aruco.detectMarkers (legacy) | cv2.aruco.ArucoDetector (OpenCV 4.7+) | Newer API cleaner but requires OpenCV 4.7+, not available in ROS Melodic |
| CompressedImage | Raw Image | Compressed uses ~1/10th bandwidth, critical for 1MB/s constraint |
| DICT_4X4_50 | DICT_6X6_50 | 4x4 has faster detection and better远距离识别率 under compression artifacts |

## Architecture Patterns

### Recommended Project Structure
```
src/
├── firebot_msgs/          # Existing: message definitions
└── firebot_navigation/    # NEW: navigation nodes
    ├── nodes/
    │   ├── __init__.py
    │   ├── odom_correction.py    # NAV-03, NAV-04, NAV-05
    │   └── aruco_locator.py      # NAV-01, NAV-02
    ├── msg/               # NEW: custom navigation messages
    │   └── MarkerDetection.msg   # marker_id, distance, center_x
    ├── launch/
    │   └── navigation.launch      # Start both nodes
    └── package.xml
```

### Pattern 1: Middleware Node (odom_correction.py)
**What:** Subscribe to /odom, transform data, publish to /firebot/odom_corrected
**When to use:** When transparent transformation of standard messages is needed
**Example:**
```python
#!/usr/bin/env python3.8
import rospy
from nav_msgs.msg import Odometry

ODOM_SCALE = 26.08
VELOCITY_DEADZONE = 0.001

class OdometryCorrection:
    def __init__(self):
        self.pub = rospy.Publisher('/firebot/odom_corrected', Odometry, queue_size=10)
        self.sub = rospy.Subscriber('/odom', Odometry, self.callback)

    def callback(self, msg):
        # Apply scale compensation to position
        msg.pose.pose.position.x *= ODOM_SCALE
        msg.pose.pose.position.y *= ODOM_SCALE

        # Apply velocity deadzone
        if abs(msg.twist.twist.linear.x) < VELOCITY_DEADZONE:
            msg.twist.twist.linear.x = 0.0
        if abs(msg.twist.twist.linear.y) < VELOCITY_DEADZONE:
            msg.twist.twist.linear.y = 0.0

        self.pub.publish(msg)

if __name__ == '__main__':
    rospy.init_node('odom_correction')
    node = OdometryCorrection()
    rospy.spin()
```

### Pattern 2: Compressed Image Processor (aruco_locator.py)
**What:** Subscribe to compressed image, decode with cv2.imdecode, process with ArUco
**When to use:** Bandwidth-constrained environments (1MB/s target)
**Example:**
```python
#!/usr/bin/env python3.8
import rospy
import cv2
import numpy as np
from sensor_msgs.msg import CompressedImage
# Custom message for marker output

class ArucoLocator:
    def __init__(self):
        self.sub = rospy.Subscriber('/usb_cam/image_raw/compressed',
                                     CompressedImage, self.callback)
        # ArUco setup
        self.aruco_dict = cv2.aruco.Dictionary_get(cv2.aruco.DICT_4X4_50)
        self.aruco_params = cv2.aruco.DetectorParameters_create()
        self.aruco_params.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX

    def callback(self, msg):
        # Decode compressed image
        np_arr = np.frombuffer(msg.data, np.uint8)
        cv_image = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

        # Detect markers
        corners, ids, _ = cv2.aruco.detectMarkers(
            cv_image, self.aruco_dict, parameters=self.aruco_params)

        if ids is not None:
            for i, marker_id in enumerate(ids.flatten()):
                # Calculate distance using pinhole camera model
                # distance = (fx * marker_size) / perceived_width
                corner = corners[i][0]  # Shape: (4, 2)
                width_pixels = np.linalg.norm(corner[0] - corner[1])
                distance = (455.74 * 0.081) / width_pixels

                # Calculate center
                center_x = np.mean(corner[:, 0])

                # Publish marker detection
                rospy.loginfo(f"Marker {marker_id}: dist={distance:.2f}m, center={center_x:.1f}")
```

### Anti-Patterns to Avoid
- **Importing tf2_ros in Python 3.8:** Will cause binary compatibility issues with ROS Melodic's Python 2.7 tf libraries
- **Mutating message objects before publishing:** Always create new message if fields need different values
- **Synchronous cv2.waitKey in callbacks:** Blocks ROS spin, use rospy.Rate instead
- **Ignoring compressed image format field:** Check msg.format ("jpeg", "png") for proper decoding

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| ArUco detection | Custom marker detection | cv2.aruco.detectMarkers | Handles perspective, occlusion, subpixel refinement |
| Distance estimation | Complex stereo setup | Monocular with known marker size | Single camera sufficient with fx calibration |
| Image decompression | Manual JPEG decoder | cv2.imdecode | Handles all formats, optimized |
| Odometry message creation | Manual field assignment | Copy + modify pattern | Ensures all fields valid, covariance preserved |

**Key insight:** The ArUco module includes CORNER_REFINE_SUBPIX which performs亚像素级 refinement automatically - no need for manual cornerSubPix calls.

## Common Pitfalls

### Pitfall 1: OpenCV API Version Mismatch
**What goes wrong:** Code uses cv2.aruco.ArucoDetector (OpenCV 4.7+) but ROS Melodic has OpenCV 3.4
**Why it happens:** Documentation defaults to newer API, legacy API deprecated but still works
**How to avoid:** Use cv2.aruco.Dictionary_get() and cv2.aruco.DetectorParameters_create() pattern
**Warning signs:** AttributeError: module 'cv2.aruco' has no attribute 'ArucoDetector'

### Pitfall 2: Compressed Image Decoding Errors
**What goes wrong:** cv2.imdecode returns None without clear error
**Why it happens:** Compressed stream corruption, format mismatch, or memory issue
**How to avoid:** Always check if cv_image is not None before processing
**Warning signs:** Silent failures, NoneType errors downstream

### Pitfall 3: Floating Point Precision in Odometry
**What goes wrong:** Scale multiplication accumulates error over time
**Why it happens:** Repeated scaling of odometry accumulates floating point drift
**How to avoid:** Scale only the output, maintain raw values for internal use if needed
**Warning signs:** Position drift even when robot stationary

### Pitfall 4: Corner Index Assumption
**What goes wrong:** Assuming corners[0][0] is always top-left
**Why it happens:** Marker orientation changes with rotation, corner order is consistent but not absolute
**How to avoid:** Use consistent width calculation: np.linalg.norm(corners[0][0] - corners[0][1])
**Warning signs:** Distance jumps when marker rotates

## Code Examples

### Odometry Correction Complete Pattern
```python
#!/usr/bin/env python3.8
"""
odom_correction.py - Scale and deadzone odometry from Transbot chassis.

Subscribes: /odom (nav_msgs/Odometry)
Publishes: /firebot/odom_corrected (nav_msgs/Odometry)
"""

import rospy
from nav_msgs.msg import Odometry

ODOM_SCALE = 26.08
VELOCITY_DEADZONE = 0.001  # m/s


def apply_deadzone(value, threshold):
    """Apply velocity deadzone to prevent drift."""
    return 0.0 if abs(value) < threshold else value


class OdometryCorrectionNode:
    def __init__(self):
        rospy.init_node('odom_correction')

        self.pub = rospy.Publisher(
            '/firebot/odom_corrected',
            Odometry,
            queue_size=10
        )

        self.sub = rospy.Subscriber(
            '/odom',
            Odometry,
            self.odom_callback
        )

        rospy.loginfo("Odometry correction node initialized")

    def odom_callback(self, msg):
        """Apply scale compensation and deadzone filtering."""
        # Scale linear position (NAV-04)
        msg.pose.pose.position.x *= ODOM_SCALE
        msg.pose.pose.position.y *= ODOM_SCALE
        msg.pose.pose.position.z *= ODOM_SCALE

        # Apply velocity deadzone (NAV-05)
        msg.twist.twist.linear.x = apply_deadzone(
            msg.twist.twist.linear.x, VELOCITY_DEADZONE)
        msg.twist.twist.linear.y = apply_deadzone(
            msg.twist.twist.linear.y, VELOCITY_DEADZONE)
        msg.twist.twist.linear.z = apply_deadzone(
            msg.twist.twist.linear.z, VELOCITY_DEADZONE)

        # Publish corrected odometry
        self.pub.publish(msg)

    def run(self):
        rospy.spin()


if __name__ == '__main__':
    node = OdometryCorrectionNode()
    node.run()
```

### ArUco Locator Complete Pattern
```python
#!/usr/bin/env python3.8
"""
aruco_locator.py - Detect ArUco markers and estimate monocular distance.

Subscribes: /usb_cam/image_raw/compressed (sensor_msgs/CompressedImage)
Publishes: /firebot/marker_detection (firebot_navigation/MarkerDetection)
"""

import rospy
import cv2
import numpy as np
from sensor_msgs.msg import CompressedImage
from firebot_navigation.msg import MarkerDetection

# Constants from CONTEXT.md
ARUCO_DICT = cv2.aruco.DICT_4X4_50
MARKER_SIZE = 0.081  # meters
FX = 455.74  # calibrated focal length


class ArucoLocatorNode:
    def __init__(self):
        rospy.init_node('aruco_locator')

        # ArUco detector setup
        self.dictionary = cv2.aruco.Dictionary_get(ARUCO_DICT)
        self.parameters = cv2.aruco.DetectorParameters_create()
        self.parameters.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX

        # ROS setup
        self.sub = rospy.Subscriber(
            '/usb_cam/image_raw/compressed',
            CompressedImage,
            self.image_callback
        )

        self.pub = rospy.Publisher(
            '/firebot/marker_detection',
            MarkerDetection,
            queue_size=10
        )

        rospy.loginfo("ArUco locator initialized")

    def calculate_distance(self, corners):
        """Calculate marker distance using pinhole camera model.

        Distance = (focal_length * real_marker_size) / perceived_size_in_pixels
        """
        # corners shape: (1, 4, 2) - one marker, 4 corners, (x,y)
        corner_array = corners[0][0]

        # Calculate marker width in pixels (top edge)
        top_edge = corner_array[0] - corner_array[1]
        width_pixels = np.linalg.norm(top_edge)

        if width_pixels < 1.0:  # Avoid division by zero
            return None

        distance = (FX * MARKER_SIZE) / width_pixels
        return distance

    def calculate_center(self, corners):
        """Calculate marker center in image coordinates."""
        corner_array = corners[0][0]
        center_x = np.mean(corner_array[:, 0])
        return center_x

    def image_callback(self, msg):
        """Process compressed image and detect markers."""
        try:
            # Decode compressed image
            np_arr = np.frombuffer(msg.data, np.uint8)
            cv_image = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

            if cv_image is None:
                rospy.logwarn("Failed to decode image")
                return

            # Detect markers
            corners, ids, rejected = cv2.aruco.detectMarkers(
                cv_image,
                self.dictionary,
                parameters=self.parameters
            )

            if ids is None:
                return  # No markers detected

            # Process each detected marker
            for i, marker_id in enumerate(ids.flatten()):
                marker_corners = corners[i]

                distance = self.calculate_distance([marker_corners])
                center_x = self.calculate_center([marker_corners])

                if distance is None:
                    continue

                # Publish detection
                detection_msg = MarkerDetection()
                detection_msg.header = msg.header
                detection_msg.marker_id = int(marker_id)
                detection_msg.distance = float(distance)
                detection_msg.center_x = float(center_x)

                self.pub.publish(detection_msg)

                rospy.logdebug(
                    f"Marker {marker_id}: {distance:.2f}m, "
                    f"center: {center_x:.1f}px"
                )

        except Exception as e:
            rospy.logerr(f"Error processing image: {e}")

    def run(self):
        rospy.spin()


if __name__ == '__main__':
    node = ArucoLocatorNode()
    node.run()
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| cv2.aruco.detectMarkers (pre-4.7) | cv2.aruco.ArucoDetector class (4.7+) | OpenCV 4.7 | New API object-oriented, but legacy still works |
| Raw image transport | CompressedImage transport | Always in ROS | 10x bandwidth reduction |
| Stereo depth | Monocular with known markers | ArUco introduction | Single camera sufficient for marker distance |
| tf2 for transforms | Algebraic projection (No-TF) | Phase 1 decision | Avoids Python 2/3 binary conflicts |

**Deprecated/outdated:**
- cv2.aruco.ArucoDetector: Not available in ROS Melodic's OpenCV 3.4/4.2
- tf2_ros in Python 3.8: Binary incompatible with ROS Melodic's tf
- Manual cornerSubPix: CORNER_REFINE_SUBPIX in detectMarkers handles this

## Open Questions

1. **OpenCV Version on Robot**
   - What we know: ROS Melodic typically ships OpenCV 3.4
   - What's unclear: Exact version on Transbot robot
   - Recommendation: Check version with `python3.8 -c "import cv2; print(cv2.__version__)"` during Wave 0

2. **Camera Resolution**
   - What we know: Assuming VGA (640x480) for center_x calculation
   - What's unclear: Actual camera resolution may differ
   - Recommendation: Add parameter for image width or detect from incoming images

3. **ArUco Parameter Tuning**
   - What we know: CORNER_REFINE_SUBPIX enabled
   - What's unclear: Adaptive threshold parameters for varying lighting
   - Recommendation: Start with defaults, tune adaptiveThreshWinSizeMin/Max if detection fails

## Validation Architecture

Per `.planning/config.json`, nyquist_validation is enabled.

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest with unittest.mock for ROS node testing |
| Config file | None - simple pytest.ini in src/firebot_navigation/ |
| Quick run command | `pytest tests/ -x -v --tb=short` |
| Full suite command | `pytest tests/ -v --cov=src/firebot_navigation --cov-report=term-missing` |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| NAV-04 | Position scaled by 26.08x | unit | `pytest tests/test_odom_correction.py::test_scale_compensation -x` | ❌ Wave 0 |
| NAV-05 | Velocity < 0.001 forced to 0 | unit | `pytest tests/test_odom_correction.py::test_deadzone -x` | ❌ Wave 0 |
| NAV-01 | ArUco markers detected | unit | `pytest tests/test_aruco_locator.py::test_marker_detection -x` | ❌ Wave 0 |
| NAV-02 | Distance calculated correctly | unit | `pytest tests/test_aruco_locator.py::test_distance_estimation -x` | ❌ Wave 0 |
| NAV-03 | /firebot/odom_corrected published | integration | `rostopic echo /firebot/odom_corrected` (manual) | ❌ Wave 0 |
| End-to-end | Both nodes run without errors | smoke | `launch_test launch/navigation.launch` | ❌ Wave 0 |

### Sampling Rate
- **Per task commit:** `pytest tests/test_<module>.py -x`
- **Per wave merge:** Full test suite with coverage
- **Phase gate:** All tests pass, manual verification on robot

### Wave 0 Gaps
- [ ] `tests/test_odom_correction.py` - covers NAV-04, NAV-05
- [ ] `tests/test_aruco_locator.py` - covers NAV-01, NAV-02
- [ ] `tests/conftest.py` - shared ROS node fixtures
- [ ] `package.xml` dependencies - nav_msgs, sensor_msgs, geometry_msgs
- [ ] `CMakeLists.txt` - Python node installation rules
- [ ] `setup.py` - catkin_python_setup() configuration

## Sources

### Primary (HIGH confidence)
- ROS Melodic nav_msgs/Odometry - http://docs.ros.org/en/melodic/api/nav_msgs/html/msg/Odometry.html
- ROS Melodic sensor_msgs/CompressedImage - http://docs.ros.org/en/melodic/api/sensor_msgs/html/msg/CompressedImage.html
- ROS Wiki rospy Publishers/Subscribers - http://wiki.ros.org/rospy/Overview/Publishers%20and%20Subscribers

### Secondary (MEDIUM confidence)
- OpenCV ArUco module documentation (training data, verified with code patterns)
- Phase 1 CONTEXT.md and STATE.md decisions
- FireBot perception skill patterns

### Tertiary (LOW confidence)
- ArUco distance estimation formula (physics-based pinhole camera model)
- OpenCV version assumptions (to be verified on robot)

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH - ROS Melodic well-documented, ArUco API stable
- Architecture: HIGH - Middleware pattern proven in Phase 1
- Pitfalls: MEDIUM - Some assumptions based on typical configurations, need robot verification

**Research date:** 2026-03-14
**Valid until:** 30 days for stable ROS/OpenCV APIs

---

*Sources included as required:*
- [ROS nav_msgs/Odometry Documentation](http://docs.ros.org/en/melodic/api/nav_msgs/html/msg/Odometry.html)
- [ROS sensor_msgs/CompressedImage Documentation](http://docs.ros.org/en/melodic/api/sensor_msgs/html/msg/CompressedImage.html)
- [ROS Wiki - Publishers and Subscribers](http://wiki.ros.org/rospy/Overview/Publishers%20and%20Subscribers)
