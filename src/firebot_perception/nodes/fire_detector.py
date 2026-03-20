#!/usr/bin/env python3.8
"""Fire detection node with YOLOv8 inference.

DET-01: YOLOv8 inference on RTX 3060 with FP16
DET-02: 5-frame sliding window for false positive suppression
DET-03: FireResult message with inference_latency
DET-04: Confidence threshold 0.5 (locked)
DET-05: Bandwidth-optimized compressed image transport
"""

import time
import math
from collections import deque
from dataclasses import dataclass
from typing import Optional, Tuple

import numpy as np
import cv2
import rospy
import torch
from sensor_msgs.msg import CompressedImage
from nav_msgs.msg import Odometry
from geometry_msgs.msg import Point
from firebot_msgs.msg import FireResult
from ultralytics import YOLO


# LOCKED CONSTANTS - Do not modify
CONFIDENCE_THRESHOLD = 0.5
INPUT_RESOLUTION = 640
SLIDING_WINDOW_SIZE = 5
SLIDING_WINDOW_THRESHOLD = 3
FP16_ENABLED = True
ODOM_FRESHNESS_THRESHOLD = 0.5  # seconds
CAMERA_FOV_DEGREES = 60.0

# Dynamic distance estimation parameters - Pinhole Camera Model (Wave 2)
# Formula: distance = (MARKER_SIZE * FOCAL_LENGTH) / pixel_width
MARKER_SIZE = 0.081  # meters - reference object size (fire marker)
FOCAL_LENGTH = 455.74  # fx from camera calibration in pixels
MIN_DISTANCE_ESTIMATE = 0.3  # Minimum distance estimate (meters)
MAX_DISTANCE_ESTIMATE = 10.0  # Maximum distance estimate (meters)
FALLBACK_DISTANCE = 2.0  # Fallback distance when estimation fails (meters)

# Legacy constants (deprecated - kept for reference)
REFERENCE_FIRE_SIZE_METERS = 0.3  # Assumed average fire diameter in meters
REFERENCE_FIRE_SIZE_PIXELS = 100.0  # Pixels at 1.0m distance (calibration value)
REFERENCE_DISTANCE_METERS = 1.0  # Reference distance


class SlidingWindowFilter:
    """5-frame sliding window with 3/5 threshold for false positive suppression."""

    def __init__(self, size: int = SLIDING_WINDOW_SIZE,
                 threshold: int = SLIDING_WINDOW_THRESHOLD):
        self.window = deque(maxlen=size)
        self.threshold = threshold
        self._status = "SEARCHING"

    def update(self, detected: bool) -> bool:
        """Update window with new detection and return filtered result."""
        self.window.append(1 if detected else 0)

        # Need at least threshold frames to make decision
        if len(self.window) < self.threshold:
            return False

        positive_count = sum(self.window)
        filtered = positive_count >= self.threshold

        # Update status based on window state
        if filtered:
            if self._status in ["SEARCHING", "LOST"]:
                self._status = "DETECTED"
            elif self._status == "DETECTED" and positive_count == SLIDING_WINDOW_SIZE:
                self._status = "CONFIRMED"
        else:
            if self._status in ["DETECTED", "CONFIRMED"]:
                self._status = "LOST"
            else:
                self._status = "SEARCHING"

        return filtered

    def reset(self):
        """Clear the window (e.g., on state transition)."""
        self.window.clear()
        self._status = "SEARCHING"

    @property
    def status(self) -> str:
        """Get current detection status."""
        return self._status


@dataclass(frozen=True)
class DetectionResult:
    """Immutable detection result container."""
    fire_detected: bool
    confidence: float
    center_x: float
    center_y: float
    bbox_width: float  # Bounding box width in pixels
    bbox_height: float  # Bounding box height in pixels
    latency_ms: float


class FireDetectorNode:
    """Fire detection node with YOLOv8 inference."""

    def __init__(self):
        rospy.init_node('fire_detector', anonymous=True)

        # Initialize sliding window filter
        self.sliding_window = SlidingWindowFilter()

        # Load YOLOv8 model
        model_path = rospy.get_param('~model_path', 'data/models/fire_best.pt')
        try:
            self.model = YOLO(model_path)
        except Exception as e:
            rospy.logerr(f"Failed to load YOLO model from {model_path}: {e}")
            raise RuntimeError(f"Model loading failed: {e}")

        # Verify CUDA availability
        if not torch.cuda.is_available():
            rospy.logerr("CUDA not available - RTX 3060 required for inference")
            raise RuntimeError("CUDA required for FP16 inference on RTX 3060")

        rospy.loginfo(f"YOLOv8 loaded: {model_path}")
        rospy.loginfo(f"CUDA device: {torch.cuda.get_device_name(0)}")
        rospy.loginfo(f"FP16 enabled: {FP16_ENABLED}")
        rospy.loginfo(f"Confidence threshold: {CONFIDENCE_THRESHOLD}")
        rospy.loginfo(f"Input resolution: {INPUT_RESOLUTION}x{INPUT_RESOLUTION}")

        # State
        self.current_odom: Optional[Odometry] = None
        self.inference_times: deque = deque(maxlen=30)
        self.frame_count = 0

        # Subscribers
        self.image_sub = rospy.Subscriber(
            '/usb_cam/image_raw/compressed',
            CompressedImage,
            self.image_callback,
            queue_size=1
        )

        self.odom_sub = rospy.Subscriber(
            '/firebot/odom_corrected',
            Odometry,
            self.odom_callback
        )

        # Publisher
        self.detection_pub = rospy.Publisher(
            '/firebot/detection_result',
            FireResult,
            queue_size=10
        )

        rospy.loginfo("Fire detector initialized")
        rospy.loginfo("Subscribing to: /usb_cam/image_raw/compressed")
        rospy.loginfo("Subscribing to: /firebot/odom_corrected")
        rospy.loginfo("Publishing to: /firebot/detection_result")

    def odom_callback(self, msg: Odometry):
        """Store latest odometry for spatial anchoring."""
        self.current_odom = msg

    def image_callback(self, msg: CompressedImage):
        """Process compressed image and run inference."""
        try:
            # Decode compressed image using REQUIRED cv2.imdecode pattern
            np_arr = np.frombuffer(msg.data, np.uint8)
            cv_image = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

            if cv_image is None:
                rospy.logwarn("Failed to decode compressed image - skipping frame")
                return

            # Resize to YOLO input size (maintains aspect ratio if needed)
            input_img = cv2.resize(cv_image, (INPUT_RESOLUTION, INPUT_RESOLUTION))

            # Run YOLOv8 inference with timing
            result = self._run_inference(input_img)

            # Update sliding window filter
            filtered_detected = self.sliding_window.update(result.fire_detected)

            # Calculate spatial position using No-TF algebraic transform
            position = Point()
            if filtered_detected:
                position = self._calculate_position(result)

            # Get status from sliding window
            status = self.sliding_window.status

            # Create and publish FireResult message
            fire_result = FireResult()
            fire_result.header = msg.header
            fire_result.header.frame_id = "map"
            fire_result.fire_detected = filtered_detected
            fire_result.confidence = result.confidence if filtered_detected else 0.0
            fire_result.position = position
            fire_result.inference_latency = self._get_average_latency()
            fire_result.status = status
            # Populate new fields for P-control and distance calculation (Wave 1)
            fire_result.center_x = result.center_x if filtered_detected else 0.0
            fire_result.center_y = result.center_y if filtered_detected else 0.0
            fire_result.bbox_width = result.bbox_width if filtered_detected else 0.0
            fire_result.bbox_height = result.bbox_height if filtered_detected else 0.0

            self.detection_pub.publish(fire_result)

            # Log detection events
            if filtered_detected and status in ["DETECTED", "CONFIRMED"]:
                rospy.loginfo(
                    f"Fire {status}: conf={fire_result.confidence:.3f}, "
                    f"pos=({position.x:.2f}, {position.y:.2f}), "
                    f"latency={fire_result.inference_latency:.1f}ms"
                )

            # Periodic GPU memory cleanup
            self.frame_count += 1
            if self.frame_count % 100 == 0:
                torch.cuda.empty_cache()
                rospy.logdebug(f"GPU cache cleared after {self.frame_count} frames")

        except Exception as e:
            rospy.logerr(f"Error in image_callback: {e}")

    def _run_inference(self, image: np.ndarray) -> DetectionResult:
        """Run YOLOv8 inference with FP16 on RTX 3060."""
        start_time = time.perf_counter()

        # Run YOLOv8 inference with locked parameters
        results = self.model(
            image,
            stream=True,           # Memory-efficient generator
            half=FP16_ENABLED,     # FP16 on RTX 3060 Tensor Cores
            device=0,              # RTX 3060 GPU
            conf=CONFIDENCE_THRESHOLD,  # Fixed 0.5 threshold
            imgsz=INPUT_RESOLUTION,     # Fixed 640x640
            verbose=False          # Suppress console output
        )

        # Process first (and only) result
        fire_detected = False
        confidence = 0.0
        center_x = 0.0
        center_y = 0.0
        bbox_width = 0.0
        bbox_height = 0.0

        for result in results:
            boxes = result.boxes
            if len(boxes) > 0:
                fire_detected = True
                confidence = float(boxes.conf[0])
                xyxy = boxes.xyxy[0].cpu().numpy()
                bbox_width = float(xyxy[2] - xyxy[0])  # x2 - x1
                bbox_height = float(xyxy[3] - xyxy[1])  # y2 - y1
                center_x = float((xyxy[0] + xyxy[2]) / 2)
                center_y = float((xyxy[1] + xyxy[3]) / 2)
            break  # Only process first result

        # Calculate latency
        latency_ms = (time.perf_counter() - start_time) * 1000
        self.inference_times.append(latency_ms)

        return DetectionResult(
            fire_detected=fire_detected,
            confidence=confidence,
            center_x=center_x,
            center_y=center_y,
            bbox_width=bbox_width,
            bbox_height=bbox_height,
            latency_ms=latency_ms
        )

    def _calculate_position(self, result: DetectionResult) -> Point:
        """Calculate fire position using No-TF algebraic transform with dynamic distance estimation.

        Uses formula: fire_x = robot_x + dist * cos(robot_yaw + pan_offset)

        Distance is estimated from bounding box size using:
        distance = REFERENCE_DISTANCE * (REFERENCE_FIRE_SIZE_PIXELS / perceived_size)
        """
        point = Point()

        if self.current_odom is None:
            rospy.logwarn("No odometry available for spatial anchoring")
            return point

        # Check odometry freshness (>500ms old = skip)
        odom_age = rospy.Time.now() - self.current_odom.header.stamp
        if odom_age.to_sec() > ODOM_FRESHNESS_THRESHOLD:
            rospy.logwarn(
                f"Odometry stale ({odom_age.to_sec():.3f}s > {ODOM_FRESHNESS_THRESHOLD}s), "
                "skipping spatial anchoring"
            )
            return point

        # Extract robot position
        robot_x = self.current_odom.pose.pose.position.x
        robot_y = self.current_odom.pose.pose.position.y

        # Extract yaw from quaternion (No-TF algebraic)
        q = self.current_odom.pose.pose.orientation
        robot_yaw = math.atan2(
            2.0 * (q.w * q.z + q.x * q.y),
            1.0 - 2.0 * (q.y * q.y + q.z * q.z)
        )

        # Dynamic distance estimation using pinhole camera model (Wave 2)
        estimated_distance = self._calculate_fire_distance(
            result.bbox_width, result.bbox_height
        )

        rospy.logdebug(
            f"Pinhole distance: {estimated_distance:.2f}m "
            f"(bbox: {result.bbox_width:.0f}x{result.bbox_height:.0f}px)"
        )

        # Calculate pan offset from image center
        # Convert pixel displacement to angular offset
        fov_rad = math.radians(CAMERA_FOV_DEGREES)
        pixels_per_rad = INPUT_RESOLUTION / fov_rad
        pan_offset = (result.center_x - INPUT_RESOLUTION / 2) / pixels_per_rad

        # Algebraic projection (No-TF)
        total_angle = robot_yaw + pan_offset
        point.x = robot_x + estimated_distance * math.cos(total_angle)
        point.y = robot_y + estimated_distance * math.sin(total_angle)
        point.z = 0.0

        return point

    def _get_average_latency(self) -> float:
        """Calculate rolling average inference latency."""
        if not self.inference_times:
            return 0.0
        return float(sum(self.inference_times) / len(self.inference_times))

    def _calculate_fire_distance(self, bbox_width: float, bbox_height: float) -> float:
        """Calculate fire distance using pinhole camera model.

        Formula: distance = (MARKER_SIZE * FOCAL_LENGTH) / pixel_width

        Args:
            bbox_width: Bounding box width in pixels
            bbox_height: Bounding box height in pixels

        Returns:
            Estimated distance in meters, clamped to valid range
        """
        # Use bbox_width as primary dimension, fallback to bbox_height if width is 0
        pixel_size = bbox_width if bbox_width > 0 else bbox_height

        if pixel_size <= 0:
            rospy.logwarn_throttle(5.0, "Using fallback distance (bbox size unavailable)")
            return FALLBACK_DISTANCE

        # Pinhole camera model: distance = (real_size * focal_length) / apparent_size
        estimated_distance = (MARKER_SIZE * FOCAL_LENGTH) / pixel_size

        # Clamp to reasonable range
        estimated_distance = max(MIN_DISTANCE_ESTIMATE,
                                min(MAX_DISTANCE_ESTIMATE, estimated_distance))

        rospy.logdebug(
            f"Pinhole distance: {estimated_distance:.2f}m "
            f"(pixel_size: {pixel_size:.1f}px, formula: ({MARKER_SIZE}*{FOCAL_LENGTH})/{pixel_size:.1f})"
        )

        return estimated_distance

    def run(self):
        """Run the node."""
        rospy.spin()


def main():
    """Main entry point."""
    try:
        node = FireDetectorNode()
        node.run()
    except rospy.ROSInterruptException:
        pass


if __name__ == '__main__':
    main()
