#!/usr/bin/env python3
"""Unit tests for fire_detector.py

Tests cover:
- SlidingWindowFilter (5-frame queue, 3/5 threshold, state transitions)
- SpatialAnchoring (algebraic transform, odometry timestamp validation)
- YOLO inference mocking (test without actual model)
- CompressedImage decoding patterns
- No-TF architecture verification
- Constants verification (locked values)
"""

import unittest
from unittest.mock import Mock, patch, MagicMock
import numpy as np
import sys
import os
import inspect

# Add parent directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'nodes'))

# Mock all ROS modules before importing fire_detector
sys.modules['rospy'] = Mock()
sys.modules['sensor_msgs'] = Mock()
sys.modules['sensor_msgs.msg'] = Mock()
sys.modules['nav_msgs'] = Mock()
sys.modules['nav_msgs.msg'] = Mock()
sys.modules['geometry_msgs'] = Mock()
sys.modules['geometry_msgs.msg'] = Mock()
sys.modules['firebot_msgs'] = Mock()
sys.modules['firebot_msgs.msg'] = Mock()
sys.modules['ultralytics'] = Mock()
sys.modules['torch'] = Mock()

# Configure geometry_msgs Point to be a simple class with x,y,z attributes
class MockPoint:
    def __init__(self):
        self.x = 0.0
        self.y = 0.0
        self.z = 0.0

mock_geometry = sys.modules['geometry_msgs.msg']
mock_geometry.Point = MockPoint

# Configure torch.cuda mock
mock_torch = sys.modules['torch']
mock_torch.cuda = Mock()
mock_torch.cuda.is_available = Mock(return_value=True)
mock_torch.cuda.get_device_name = Mock(return_value='NVIDIA GeForce RTX 3060')

import fire_detector


class TestSlidingWindowFilter(unittest.TestCase):
    """Tests for SlidingWindowFilter class."""

    def test_window_size_5_threshold_3(self):
        """Test 1: Verify 3/5 threshold logic - add 2 True -> False, 1 more -> True."""
        filter_obj = fire_detector.SlidingWindowFilter()

        # Add 2 True detections - should be False (not enough)
        self.assertFalse(filter_obj.update(True))
        self.assertFalse(filter_obj.update(True))

        # Add 1 more True - now 3/5, should be True
        self.assertTrue(filter_obj.update(True))

        # Add 2 False - now 3/5 True, still True (3 out of 5)
        self.assertTrue(filter_obj.update(False))
        self.assertTrue(filter_obj.update(False))

        # Add 1 more False - now 2/5 True, should be False
        self.assertFalse(filter_obj.update(False))

    def test_reset_clears_window(self):
        """Test 2: Verify reset() clears deque and resets status."""
        filter_obj = fire_detector.SlidingWindowFilter()

        # Add some detections
        filter_obj.update(True)
        filter_obj.update(True)
        filter_obj.update(True)

        # Reset
        filter_obj.reset()

        # Window should be empty, need threshold again
        self.assertEqual(len(filter_obj.window), 0)
        self.assertEqual(filter_obj.status, "SEARCHING")
        self.assertFalse(filter_obj.update(True))  # Only 1 detection

    def test_window_maintains_maxlen(self):
        """Test 3: Verify deque doesn't exceed size 5."""
        filter_obj = fire_detector.SlidingWindowFilter()

        # Add 10 True detections
        for _ in range(10):
            filter_obj.update(True)

        # Window should only have last 5
        self.assertEqual(len(filter_obj.window), 5)
        self.assertEqual(sum(filter_obj.window), 5)

    def test_threshold_boundary_exactly_3(self):
        """Test 4: Verify exactly 3/5 triggers detection."""
        filter_obj = fire_detector.SlidingWindowFilter()

        # Add exactly 3 True and 2 False in different orders
        self.assertFalse(filter_obj.update(True))   # 1/1
        self.assertFalse(filter_obj.update(False))  # 1/2
        self.assertFalse(filter_obj.update(True))   # 2/3
        self.assertTrue(filter_obj.update(True))    # 3/4 -> True

    def test_state_transition_searching_to_detected(self):
        """Test 5: Verify SEARCHING -> DETECTED transition."""
        filter_obj = fire_detector.SlidingWindowFilter()

        self.assertEqual(filter_obj.status, "SEARCHING")

        # Trigger detection
        filter_obj.update(True)
        filter_obj.update(True)
        filter_obj.update(True)

        self.assertEqual(filter_obj.status, "DETECTED")

    def test_state_transition_detected_to_confirmed(self):
        """Test 6: Verify DETECTED -> CONFIRMED transition (5/5 frames)."""
        filter_obj = fire_detector.SlidingWindowFilter()

        # First get to DETECTED
        filter_obj.update(True)
        filter_obj.update(True)
        filter_obj.update(True)
        self.assertEqual(filter_obj.status, "DETECTED")

        # Add 2 more True to get 5/5
        filter_obj.update(True)
        filter_obj.update(True)

        self.assertEqual(filter_obj.status, "CONFIRMED")

    def test_state_transition_detected_to_lost(self):
        """Test 7: Verify DETECTED -> LOST transition."""
        filter_obj = fire_detector.SlidingWindowFilter()

        # Get to DETECTED
        for _ in range(3):
            filter_obj.update(True)
        self.assertEqual(filter_obj.status, "DETECTED")

        # Add False until below threshold
        filter_obj.update(False)
        filter_obj.update(False)
        filter_obj.update(False)

        self.assertEqual(filter_obj.status, "LOST")

    def test_state_transition_lost_to_searching(self):
        """Test 8: Verify LOST -> SEARCHING transition when below threshold."""
        filter_obj = fire_detector.SlidingWindowFilter()

        # Get to LOST state first
        for _ in range(3):
            filter_obj.update(True)
        self.assertEqual(filter_obj.status, "DETECTED")

        # Now go below threshold (add False to drop below 3/5)
        filter_obj.update(False)
        filter_obj.update(False)
        filter_obj.update(False)  # Now at 2/6 but window is capped at 5, so 2/5

        # Should be LOST since we were DETECTED before
        self.assertEqual(filter_obj.status, "LOST")

        # Continue with no detections - stays LOST until reset
        # After reset, should be SEARCHING
        filter_obj.reset()
        self.assertEqual(filter_obj.status, "SEARCHING")


class TestNoTfSpatialAnchoring(unittest.TestCase):
    """Tests for No-TF architecture verification."""

    def test_no_tf2_ros_imports(self):
        """Test 9: Source code inspection for forbidden tf2_ros imports."""
        source = inspect.getsource(fire_detector)

        self.assertNotIn('tf2_ros', source)
        self.assertNotIn('TransformBroadcaster', source)
        self.assertNotIn('tf.transformations', source)
        self.assertNotIn('import tf', source)

    def test_algebraic_transform_used(self):
        """Test 10: Verify algebraic yaw extraction from quaternion."""
        source = inspect.getsource(fire_detector.FireDetectorNode._calculate_position)

        # Should use math.atan2 for quaternion to yaw
        self.assertIn('math.atan2', source)
        # Should have the quaternion formula
        self.assertIn('2.0 * (q.w * q.z', source)


class TestConstants(unittest.TestCase):
    """Tests for locked constant values."""

    def test_confidence_threshold(self):
        """Test 11: Verify CONFIDENCE_THRESHOLD == 0.5."""
        self.assertEqual(fire_detector.CONFIDENCE_THRESHOLD, 0.5)

    def test_sliding_window_params(self):
        """Test 12: Verify SLIDING_WINDOW_SIZE == 5, SLIDING_WINDOW_THRESHOLD == 3."""
        self.assertEqual(fire_detector.SLIDING_WINDOW_SIZE, 5)
        self.assertEqual(fire_detector.SLIDING_WINDOW_THRESHOLD, 3)

    def test_fp16_enabled(self):
        """Test 13: Verify FP16_ENABLED == True."""
        self.assertTrue(fire_detector.FP16_ENABLED)

    def test_input_resolution(self):
        """Test 14: Verify INPUT_RESOLUTION == 640."""
        self.assertEqual(fire_detector.INPUT_RESOLUTION, 640)

    def test_odom_freshness_threshold(self):
        """Test 15: Verify ODOM_FRESHNESS_THRESHOLD == 0.5 seconds."""
        self.assertEqual(fire_detector.ODOM_FRESHNESS_THRESHOLD, 0.5)


class TestDetectionResult(unittest.TestCase):
    """Tests for DetectionResult dataclass."""

    def test_detection_result_creation(self):
        """Test 16: DetectionResult can be created with all fields."""
        result = fire_detector.DetectionResult(
            fire_detected=True,
            confidence=0.85,
            center_x=320.0,
            center_y=240.0,
            bbox_width=100.0,
            bbox_height=80.0,
            latency_ms=15.5
        )

        self.assertTrue(result.fire_detected)
        self.assertEqual(result.confidence, 0.85)
        self.assertEqual(result.center_x, 320.0)
        self.assertEqual(result.center_y, 240.0)
        self.assertEqual(result.latency_ms, 15.5)

    def test_detection_result_immutable(self):
        """Test 17: DetectionResult is immutable (frozen dataclass)."""
        result = fire_detector.DetectionResult(
            fire_detected=True,
            confidence=0.85,
            center_x=320.0,
            center_y=240.0,
            bbox_width=100.0,
            bbox_height=80.0,
            latency_ms=15.5
        )

        # Should not be able to modify
        with self.assertRaises(Exception):
            result.confidence = 0.9


class TestYOLOInference(unittest.TestCase):
    """Tests for YOLO inference (mocked)."""

    def setUp(self):
        """Set up test node with mocked model."""
        with patch('fire_detector.rospy'):
            with patch('fire_detector.YOLO'):
                self.node = fire_detector.FireDetectorNode.__new__(fire_detector.FireDetectorNode)
                self.node.model = Mock()
                self.node.inference_times = Mock()
                self.node.inference_times.append = Mock()

    def test_inference_returns_detection_result(self):
        """Test 18: Mock YOLO returns proper DetectionResult structure."""
        # Setup mock YOLO result
        mock_result = Mock()
        mock_box = Mock()
        mock_box.conf = [0.85]
        mock_box.xyxy = [Mock()]
        mock_box.xyxy[0].cpu.return_value.numpy.return_value = np.array([100, 100, 200, 200])
        mock_result.boxes = mock_box
        mock_result.boxes.__len__ = Mock(return_value=1)

        self.node.model.return_value = iter([mock_result])

        # Create test image
        test_image = np.zeros((640, 640, 3), dtype=np.uint8)

        # Run inference
        result = self.node._run_inference(test_image)

        # Verify result structure
        self.assertIsInstance(result, fire_detector.DetectionResult)
        self.assertTrue(result.fire_detected)
        self.assertEqual(result.confidence, 0.85)
        self.assertEqual(result.center_x, 150.0)  # (100 + 200) / 2
        self.assertEqual(result.center_y, 150.0)  # (100 + 200) / 2

    def test_inference_no_detection(self):
        """Test 19: YOLO with no detections returns fire_detected=False."""
        # Setup mock with no boxes - use a mock object that supports len()
        mock_result = Mock()
        mock_boxes = Mock()
        mock_boxes.__len__ = Mock(return_value=0)
        mock_result.boxes = mock_boxes

        self.node.model.return_value = iter([mock_result])

        test_image = np.zeros((640, 640, 3), dtype=np.uint8)
        result = self.node._run_inference(test_image)

        self.assertFalse(result.fire_detected)
        self.assertEqual(result.confidence, 0.0)

    def test_inference_timing_measured(self):
        """Test 20: Verify latency_ms is populated."""
        mock_result = Mock()
        mock_boxes = Mock()
        mock_boxes.__len__ = Mock(return_value=0)
        mock_result.boxes = mock_boxes
        self.node.model.return_value = iter([mock_result])

        test_image = np.zeros((640, 640, 3), dtype=np.uint8)
        result = self.node._run_inference(test_image)

        self.assertGreater(result.latency_ms, 0)


class TestSpatialAnchoring(unittest.TestCase):
    """Tests for spatial anchoring (No-TF algebraic transform)."""

    def setUp(self):
        """Set up test node."""
        with patch('fire_detector.rospy'):
            with patch('fire_detector.YOLO'):
                self.node = fire_detector.FireDetectorNode.__new__(fire_detector.FireDetectorNode)
                self.node.current_odom = None

    def test_calculate_position_no_odom(self):
        """Test 21: Returns empty Point if no odometry."""
        result = fire_detector.DetectionResult(
            fire_detected=True, confidence=0.85,
            center_x=320.0, center_y=240.0,
            bbox_width=100.0, bbox_height=80.0,
            latency_ms=10.0
        )

        point = self.node._calculate_position(result)

        self.assertEqual(point.x, 0.0)
        self.assertEqual(point.y, 0.0)
        self.assertEqual(point.z, 0.0)

    def test_calculate_position_stale_odom(self):
        """Test 22: Skip if odometry >500ms old."""
        # Setup stale odometry
        mock_odom = Mock()
        mock_odom.header.stamp.secs = 0
        mock_odom.header.stamp.nsecs = 0
        mock_odom.pose.pose.position.x = 1.0
        mock_odom.pose.pose.position.y = 2.0

        self.node.current_odom = mock_odom

        # Mock the subtraction result (rospy.Time.now() - stamp)
        mock_age = Mock()
        mock_age.to_sec.return_value = 1.0  # 1 second > 0.5 threshold

        with patch('fire_detector.rospy.Time.now') as mock_now:
            mock_now.return_value = Mock()
            mock_now.return_value.__sub__ = Mock(return_value=mock_age)
            result = fire_detector.DetectionResult(
                fire_detected=True, confidence=0.85,
                center_x=320.0, center_y=240.0,
                bbox_width=100.0, bbox_height=80.0,
                latency_ms=10.0
            )
            point = self.node._calculate_position(result)

            self.assertEqual(point.x, 0.0)
            self.assertEqual(point.y, 0.0)

    def test_quaternion_to_yaw(self):
        """Test 23: Verify yaw extraction from quaternion."""
        # Create odometry with known quaternion (90 degrees yaw)
        mock_odom = Mock()
        mock_odom.header.stamp.secs = 0
        mock_odom.header.stamp.nsecs = 0
        mock_odom.pose.pose.position.x = 0.0
        mock_odom.pose.pose.position.y = 0.0

        # Quaternion for 90 degrees (pi/2) yaw
        # w = cos(yaw/2), z = sin(yaw/2)
        import math
        mock_odom.pose.pose.orientation.w = math.cos(math.pi / 4)
        mock_odom.pose.pose.orientation.x = 0.0
        mock_odom.pose.pose.orientation.y = 0.0
        mock_odom.pose.pose.orientation.z = math.sin(math.pi / 4)

        self.node.current_odom = mock_odom

        # Mock the subtraction result (rospy.Time.now() - stamp) for fresh odometry
        mock_age = Mock()
        mock_age.to_sec.return_value = 0.1  # 0.1 seconds < 0.5 threshold

        with patch('fire_detector.rospy.Time.now') as mock_now:
            mock_now.return_value = Mock()
            mock_now.return_value.__sub__ = Mock(return_value=mock_age)
            result = fire_detector.DetectionResult(
                fire_detected=True, confidence=0.85,
                center_x=320.0, center_y=240.0,
                bbox_width=100.0, bbox_height=80.0,
                latency_ms=10.0
            )
            point = self.node._calculate_position(result)

            # With robot at origin, facing 90 degrees, fire at center
            # Should be at (0, calculated_distance) where calculated_distance uses bbox_width=100
            expected_distance = self.node._calculate_fire_distance(100.0, 80.0)
            self.assertAlmostEqual(point.x, 0.0, places=5)
            self.assertAlmostEqual(point.y, expected_distance, places=5)


class TestCompressedImageDecoding(unittest.TestCase):
    """Tests for CompressedImage decoding patterns."""

    def test_cv2_imdecode_pattern_in_source(self):
        """Test 24: Verify cv2.imdecode usage in source code."""
        source = inspect.getsource(fire_detector.FireDetectorNode.image_callback)

        self.assertIn('cv2.imdecode', source)
        self.assertIn('np.frombuffer', source)
        self.assertIn('IMREAD_COLOR', source)


class TestPinholeDistanceCalculation(unittest.TestCase):
    """Tests for pinhole camera model distance calculation (Wave 2)."""

    def test_marker_size_constant(self):
        """Test 25: MARKER_SIZE is 0.081 meters (locked)."""
        self.assertEqual(fire_detector.MARKER_SIZE, 0.081)

    def test_focal_length_constant(self):
        """Test 26: FOCAL_LENGTH is 455.74 pixels (locked)."""
        self.assertEqual(fire_detector.FOCAL_LENGTH, 455.74)

    def test_pinhole_formula_calculation(self):
        """Test 27: Pinhole formula produces correct distance."""
        # Formula: distance = (MARKER_SIZE * FOCAL_LENGTH) / pixel_width
        # For 100px width: distance = (0.081 * 455.74) / 100 = 0.369m
        expected_distance = (0.081 * 455.74) / 100.0
        self.assertAlmostEqual(expected_distance, 0.369, places=3)

    def test_calculate_fire_distance_with_width(self):
        """Test 28: _calculate_fire_distance uses bbox_width when available."""
        with patch('fire_detector.rospy'):
            node = fire_detector.FireDetectorNode.__new__(fire_detector.FireDetectorNode)

            # Test with width=100px
            distance = node._calculate_fire_distance(100.0, 120.0)
            expected = (fire_detector.MARKER_SIZE * fire_detector.FOCAL_LENGTH) / 100.0
            self.assertAlmostEqual(distance, expected, places=3)

    def test_calculate_fire_distance_fallback_to_height(self):
        """Test 29: _calculate_fire_distance falls back to bbox_height when width is 0."""
        with patch('fire_detector.rospy'):
            node = fire_detector.FireDetectorNode.__new__(fire_detector.FireDetectorNode)

            # Test with width=0, height=100px
            distance = node._calculate_fire_distance(0.0, 100.0)
            expected = (fire_detector.MARKER_SIZE * fire_detector.FOCAL_LENGTH) / 100.0
            self.assertAlmostEqual(distance, expected, places=3)

    def test_calculate_fire_distance_min_clamp(self):
        """Test 30: Distance is clamped to MIN_DISTANCE_ESTIMATE (0.3m)."""
        with patch('fire_detector.rospy'):
            node = fire_detector.FireDetectorNode.__new__(fire_detector.FireDetectorNode)

            # Very large pixel size should produce very small distance
            # (0.081 * 455.74) / 2000 = 0.018m, but clamped to 0.3m
            distance = node._calculate_fire_distance(2000.0, 2000.0)
            self.assertGreaterEqual(distance, fire_detector.MIN_DISTANCE_ESTIMATE)

    def test_calculate_fire_distance_max_clamp(self):
        """Test 31: Distance is clamped to MAX_DISTANCE_ESTIMATE (10.0m)."""
        with patch('fire_detector.rospy'):
            node = fire_detector.FireDetectorNode.__new__(fire_detector.FireDetectorNode)

            # Very small pixel size should produce very large distance
            # (0.081 * 455.74) / 1 = 36.9m, but clamped to 10.0m
            distance = node._calculate_fire_distance(1.0, 1.0)
            self.assertLessEqual(distance, fire_detector.MAX_DISTANCE_ESTIMATE)

    def test_calculate_fire_distance_fallback_distance(self):
        """Test 32: Returns FALLBACK_DISTANCE when both dimensions are 0."""
        with patch('fire_detector.rospy'):
            node = fire_detector.FireDetectorNode.__new__(fire_detector.FireDetectorNode)

            distance = node._calculate_fire_distance(0.0, 0.0)
            self.assertEqual(distance, fire_detector.FALLBACK_DISTANCE)


if __name__ == '__main__':
    unittest.main()
