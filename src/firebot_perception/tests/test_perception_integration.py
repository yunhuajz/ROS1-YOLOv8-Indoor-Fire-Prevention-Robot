#!/usr/bin/env python3
"""Integration tests for fire_detector.py

Tests cover:
- Full node lifecycle
- Mock compressed image publisher
- Mock odometry publisher
- FireResult subscriber verification
- End-to-end detection flow
- Image callback flow
"""

import unittest
from unittest.mock import Mock, patch, MagicMock, call
import numpy as np
import sys
import os
import time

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

# Configure firebot_msgs module properly
class MockFireResult:
    """A class that mimics FireResult message."""
    def __init__(self):
        self.header = Mock()
        self.fire_detected = False
        self.confidence = 0.0
        self.position = MockPoint()
        self.status = "SEARCHING"
        self.inference_latency = 0.0

# Create a proper mock module that returns MockFireResult when FireResult is accessed
class MockFirebotMsgsModule:
    FireResult = MockFireResult

mock_firebot_module = MockFirebotMsgsModule()
sys.modules['firebot_msgs.msg'] = mock_firebot_module

# Configure torch.cuda mock
mock_torch = sys.modules['torch']
mock_torch.cuda = Mock()
mock_torch.cuda.is_available = Mock(return_value=True)
mock_torch.cuda.get_device_name = Mock(return_value='NVIDIA GeForce RTX 3060')
mock_torch.cuda.empty_cache = Mock()

import fire_detector


class TestNodeInitialization(unittest.TestCase):
    """Tests for node initialization."""

    @patch('fire_detector.rospy.init_node')
    @patch('fire_detector.rospy.Subscriber')
    @patch('fire_detector.rospy.Publisher')
    @patch('fire_detector.YOLO')
    def test_node_initializes_ros_node(self, mock_yolo, mock_pub, mock_sub, mock_init):
        """Test 1: Mock rospy.init_node called with correct name."""
        mock_init.return_value = None
        mock_yolo.return_value = Mock()

        node = fire_detector.FireDetectorNode()

        mock_init.assert_called_once_with('fire_detector', anonymous=True)

    @patch('fire_detector.rospy.init_node')
    @patch('fire_detector.rospy.Subscriber')
    @patch('fire_detector.rospy.Publisher')
    @patch('fire_detector.YOLO')
    def test_subscribers_created(self, mock_yolo, mock_pub, mock_sub, mock_init):
        """Test 2: Image and odom subscribers exist with correct topics."""
        mock_init.return_value = None
        mock_yolo.return_value = Mock()

        node = fire_detector.FireDetectorNode()

        # Check that Subscriber was called for both topics
        calls = mock_sub.call_args_list
        topics = [call[0][0] for call in calls]

        self.assertIn('/usb_cam/image_raw/compressed', topics)
        self.assertIn('/firebot/odom_corrected', topics)

    @patch('fire_detector.rospy.init_node')
    @patch('fire_detector.rospy.Subscriber')
    @patch('fire_detector.rospy.Publisher')
    @patch('fire_detector.YOLO')
    def test_publisher_created(self, mock_yolo, mock_pub, mock_sub, mock_init):
        """Test 3: FireResult publisher exists with correct topic."""
        mock_init.return_value = None
        mock_yolo.return_value = Mock()

        node = fire_detector.FireDetectorNode()

        # Check that Publisher was called for detection_result
        calls = mock_pub.call_args_list
        topics = [call[0][0] for call in calls]

        self.assertIn('/firebot/detection_result', topics)


from collections import deque

class TestImageCallbackFlow(unittest.TestCase):
    """Tests for image callback processing flow."""

    def setUp(self):
        """Set up test node with mocked components."""
        with patch('fire_detector.rospy'):
            with patch('fire_detector.YOLO') as mock_yolo:
                self.mock_model = Mock()
                mock_yolo.return_value = self.mock_model
                self.node = fire_detector.FireDetectorNode.__new__(fire_detector.FireDetectorNode)
                self.node.model = self.mock_model
                self.node.sliding_window = fire_detector.SlidingWindowFilter()
                self.node.detection_pub = Mock()
                self.node.current_odom = None
                self.node.inference_times = deque(maxlen=30)
                self.node.frame_count = 0

    @patch('fire_detector.cv2.imdecode')
    @patch('fire_detector.np.frombuffer')
    def test_callback_decodes_image(self, mock_frombuffer, mock_imdecode):
        """Test 4: CompressedImage -> cv2 image decoding."""
        # Setup mocks
        mock_msg = Mock()
        mock_msg.data = b'fake_jpeg_data'
        mock_msg.header = Mock()
        mock_frombuffer.return_value = np.array([1, 2, 3], dtype=np.uint8)
        mock_imdecode.return_value = np.zeros((480, 640, 3), dtype=np.uint8)

        # Mock YOLO to return no detection
        mock_result = Mock()
        mock_boxes = Mock()
        mock_boxes.__len__ = Mock(return_value=0)
        mock_result.boxes = mock_boxes
        self.mock_model.return_value = iter([mock_result])

        # Run callback
        self.node.image_callback(mock_msg)

        # Verify cv2.imdecode was called
        mock_frombuffer.assert_called_once_with(mock_msg.data, np.uint8)
        mock_imdecode.assert_called_once()

    @patch('fire_detector.cv2.imdecode')
    @patch('fire_detector.cv2.resize')
    @patch('fire_detector.np.frombuffer')
    def test_callback_runs_inference(self, mock_frombuffer, mock_resize, mock_imdecode):
        """Test 5: YOLO called on decoded and resized image."""
        # Setup mocks
        mock_msg = Mock()
        mock_msg.data = b'fake_jpeg_data'
        mock_msg.header = Mock()
        mock_frombuffer.return_value = np.array([1, 2, 3], dtype=np.uint8)
        mock_imdecode.return_value = np.zeros((480, 640, 3), dtype=np.uint8)
        mock_resize.return_value = np.zeros((640, 640, 3), dtype=np.uint8)

        # Mock YOLO
        mock_result = Mock()
        mock_boxes = Mock()
        mock_boxes.__len__ = Mock(return_value=0)
        mock_result.boxes = mock_boxes
        self.mock_model.return_value = iter([mock_result])

        # Run callback
        self.node.image_callback(mock_msg)

        # Verify YOLO was called
        self.mock_model.assert_called_once()

    @patch('fire_detector.cv2.imdecode')
    @patch('fire_detector.np.frombuffer')
    def test_callback_applies_sliding_window(self, mock_frombuffer, mock_imdecode):
        """Test 6: Sliding window filter updated after inference."""
        # Setup mocks
        mock_msg = Mock()
        mock_msg.data = b'fake_jpeg_data'
        mock_msg.header = Mock()
        mock_frombuffer.return_value = np.array([1, 2, 3], dtype=np.uint8)
        mock_imdecode.return_value = np.zeros((480, 640, 3), dtype=np.uint8)

        # Mock YOLO to return fire detection
        mock_result = Mock()
        mock_box = Mock()
        mock_box.conf = [0.85]
        mock_box.xyxy = [Mock()]
        mock_box.xyxy[0].cpu.return_value.numpy.return_value = np.array([100, 100, 200, 200])
        mock_result.boxes = mock_box
        mock_result.boxes.__len__ = Mock(return_value=1)

        self.mock_model.return_value = iter([mock_result])

        # Initial window should be empty
        self.assertEqual(len(self.node.sliding_window.window), 0)

        # Run callback 3 times to trigger detection
        for _ in range(3):
            self.node.image_callback(mock_msg)

        # Verify window has entries
        self.assertGreater(len(self.node.sliding_window.window), 0)

    @patch('fire_detector.cv2.imdecode')
    @patch('fire_detector.np.frombuffer')
    def test_callback_publishes_result(self, mock_frombuffer, mock_imdecode):
        """Test 7: FireResult published after processing."""
        # Setup mocks
        mock_msg = Mock()
        mock_msg.data = b'fake_jpeg_data'
        mock_msg.header = Mock()
        mock_frombuffer.return_value = np.array([1, 2, 3], dtype=np.uint8)
        mock_imdecode.return_value = np.zeros((480, 640, 3), dtype=np.uint8)

        # Mock YOLO
        mock_result = Mock()
        mock_boxes = Mock()
        mock_boxes.__len__ = Mock(return_value=0)
        mock_result.boxes = mock_boxes
        self.mock_model.return_value = iter([mock_result])

        # Run callback
        self.node.image_callback(mock_msg)

        # Verify publish was called
        self.node.detection_pub.publish.assert_called_once()


class TestEndToEndDetection(unittest.TestCase):
    """Tests for end-to-end detection flows."""

    def setUp(self):
        """Set up test node with mocked components."""
        with patch('fire_detector.rospy'):
            with patch('fire_detector.YOLO') as mock_yolo:
                self.mock_model = Mock()
                mock_yolo.return_value = self.mock_model
                self.node = fire_detector.FireDetectorNode.__new__(fire_detector.FireDetectorNode)
                self.node.model = self.mock_model
                self.node.sliding_window = fire_detector.SlidingWindowFilter()
                self.node.detection_pub = Mock()
                self.node.current_odom = None
                self.node.inference_times = deque(maxlen=30)
                self.node.frame_count = 0

    @patch('fire_detector.cv2.imdecode')
    @patch('fire_detector.np.frombuffer')
    def test_fire_detected_flow(self, mock_frombuffer, mock_imdecode):
        """Test 8: Mock 5 consecutive fire detections, verify publish calls."""
        # Setup mocks
        mock_msg = Mock()
        mock_msg.data = b'fake_jpeg_data'
        mock_msg.header = Mock()
        mock_frombuffer.return_value = np.array([1, 2, 3], dtype=np.uint8)
        mock_imdecode.return_value = np.zeros((480, 640, 3), dtype=np.uint8)

        # Mock YOLO to return consistent fire detection
        mock_result = Mock()
        mock_box = Mock()
        mock_box.conf = [0.85]
        mock_box.xyxy = [Mock()]
        mock_box.xyxy[0].cpu.return_value.numpy.return_value = np.array([100, 100, 200, 200])
        mock_result.boxes = mock_box
        mock_result.boxes.__len__ = Mock(return_value=1)

        self.mock_model.return_value = iter([mock_result])

        # Process 5 frames
        for i in range(5):
            self.node.image_callback(mock_msg)

        # Verify multiple publish calls (one per frame)
        self.assertEqual(self.node.detection_pub.publish.call_count, 5)

    @patch('fire_detector.cv2.imdecode')
    @patch('fire_detector.np.frombuffer')
    def test_no_fire_flow(self, mock_frombuffer, mock_imdecode):
        """Test 9: Mock 5 consecutive no-fire, verify fire_detected remains False."""
        # Setup mocks
        mock_msg = Mock()
        mock_msg.data = b'fake_jpeg_data'
        mock_msg.header = Mock()
        mock_frombuffer.return_value = np.array([1, 2, 3], dtype=np.uint8)
        mock_imdecode.return_value = np.zeros((480, 640, 3), dtype=np.uint8)

        # Mock YOLO to return no detection
        mock_result = Mock()
        mock_boxes = Mock()
        mock_boxes.__len__ = Mock(return_value=0)
        mock_result.boxes = mock_boxes
        self.mock_model.return_value = iter([mock_result])

        # Process 5 frames
        for _ in range(5):
            self.node.image_callback(mock_msg)

        # Verify all results have fire_detected=False
        published_results = [call[0][0] for call in self.node.detection_pub.publish.call_args_list]
        for result in published_results:
            self.assertFalse(result.fire_detected)
            self.assertEqual(result.confidence, 0.0)


class TestSpatialAnchoringIntegration(unittest.TestCase):
    """Tests for spatial anchoring with odometry integration."""

    def setUp(self):
        """Set up test node with mocked components."""
        with patch('fire_detector.rospy'):
            with patch('fire_detector.YOLO') as mock_yolo:
                self.mock_model = Mock()
                mock_yolo.return_value = self.mock_model
                self.node = fire_detector.FireDetectorNode.__new__(fire_detector.FireDetectorNode)
                self.node.model = self.mock_model
                self.node.sliding_window = fire_detector.SlidingWindowFilter()
                self.node.detection_pub = Mock()
                self.node.current_odom = None
                self.node.inference_times = deque(maxlen=30)
                self.node.frame_count = 0

    def test_position_calculated_with_odom(self):
        """Test 10: Valid odometry -> position calculated."""
        # Setup odometry
        mock_odom = Mock()
        mock_odom.header.stamp.secs = 0
        mock_odom.header.stamp.nsecs = 0
        mock_odom.pose.pose.position.x = 1.0
        mock_odom.pose.pose.position.y = 2.0
        mock_odom.pose.pose.orientation.w = 1.0
        mock_odom.pose.pose.orientation.x = 0.0
        mock_odom.pose.pose.orientation.y = 0.0
        mock_odom.pose.pose.orientation.z = 0.0

        self.node.current_odom = mock_odom

        # Create detection result
        result = fire_detector.DetectionResult(
            fire_detected=True, confidence=0.85,
            center_x=320.0, center_y=240.0, latency_ms=10.0
        )

        # Mock time as fresh
        mock_age = Mock()
        mock_age.to_sec.return_value = 0.1

        with patch('fire_detector.rospy.Time.now') as mock_now:
            mock_now.return_value = Mock()
            mock_now.return_value.__sub__ = Mock(return_value=mock_age)
            point = self.node._calculate_position(result)

            # Position should be non-zero with valid odometry
            self.assertNotEqual(point.x, 0.0)
            self.assertNotEqual(point.y, 0.0)

    def test_position_skipped_without_odom(self):
        """Test 11: No odometry -> zero position."""
        # Ensure no odometry
        self.node.current_odom = None

        result = fire_detector.DetectionResult(
            fire_detected=True, confidence=0.85,
            center_x=320.0, center_y=240.0, latency_ms=10.0
        )

        point = self.node._calculate_position(result)

        # Position should be zero
        self.assertEqual(point.x, 0.0)
        self.assertEqual(point.y, 0.0)
        self.assertEqual(point.z, 0.0)


class TestFireResultFields(unittest.TestCase):
    """Tests for FireResult message fields."""

    def setUp(self):
        """Set up test node with mocked components."""
        with patch('fire_detector.rospy'):
            with patch('fire_detector.YOLO') as mock_yolo:
                self.mock_model = Mock()
                mock_yolo.return_value = self.mock_model
                self.node = fire_detector.FireDetectorNode.__new__(fire_detector.FireDetectorNode)
                self.node.model = self.mock_model
                self.node.sliding_window = fire_detector.SlidingWindowFilter()
                self.node.detection_pub = Mock()
                self.node.current_odom = None
                self.node.inference_times = deque(maxlen=30)
                self.node.frame_count = 0

    @patch('fire_detector.cv2.imdecode')
    @patch('fire_detector.np.frombuffer')
    def test_fire_result_has_all_fields(self, mock_frombuffer, mock_imdecode):
        """Test 12: FireResult has all required fields populated."""
        # Setup mocks
        mock_msg = Mock()
        mock_msg.data = b'fake_jpeg_data'
        mock_msg.header = Mock()
        mock_frombuffer.return_value = np.array([1, 2, 3], dtype=np.uint8)
        mock_imdecode.return_value = np.zeros((480, 640, 3), dtype=np.uint8)

        # Mock YOLO to return fire detection
        mock_result = Mock()
        mock_box = Mock()
        mock_box.conf = [0.85]
        mock_box.xyxy = [Mock()]
        mock_box.xyxy[0].cpu.return_value.numpy.return_value = np.array([100, 100, 200, 200])
        mock_result.boxes = mock_box
        mock_result.boxes.__len__ = Mock(return_value=1)

        self.mock_model.return_value = iter([mock_result])

        # Process 3 frames to trigger detection
        for _ in range(3):
            self.node.image_callback(mock_msg)

        # Get the last published result
        call_args = self.node.detection_pub.publish.call_args
        result = call_args[0][0]

        # Verify all required fields exist and are populated
        self.assertTrue(hasattr(result, 'fire_detected'))
        self.assertTrue(hasattr(result, 'confidence'))
        self.assertTrue(hasattr(result, 'position'))
        self.assertTrue(hasattr(result, 'status'))
        self.assertTrue(hasattr(result, 'inference_latency'))


if __name__ == '__main__':
    unittest.main()
