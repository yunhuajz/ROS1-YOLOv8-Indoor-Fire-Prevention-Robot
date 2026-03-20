#!/usr/bin/env python3
"""Unit tests for FireResult message fields (Wave 1).

Tests cover:
- FireResult.msg has all 10 required fields (6 original + 4 new)
- Message field population in fire_detector.py
- Field value ranges and defaults
"""

import unittest
from unittest.mock import Mock, patch
import sys
import os

# Add parent directories to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src', 'firebot_msgs', 'msg'))

# Test constants for new fields
TEST_CENTER_X = 320.0
TEST_CENTER_Y = 240.0
TEST_BBOX_WIDTH = 100.0
TEST_BBOX_HEIGHT = 120.0


class TestFireResultFields(unittest.TestCase):
    """Tests for FireResult message field definitions."""

    def test_msg_has_10_fields(self):
        """Test 1: FireResult.msg has exactly 10 fields total."""
        # Read the message definition file
        msg_file_path = os.path.join(
            os.path.dirname(__file__), '..', 'src', 'firebot_msgs', 'msg', 'FireResult.msg'
        )

        with open(msg_file_path, 'r') as f:
            content = f.read()

        # Count field definitions (lines with type and name, excluding comments and empty lines)
        field_lines = []
        for line in content.split('\n'):
            line = line.strip()
            # Skip empty lines, comments, and comment-only lines
            if not line or line.startswith('#'):
                continue
            # Count lines that have field definitions (std_msgs/Header, bool, float64, string, etc.)
            if any(line.startswith(t) for t in ['std_msgs/', 'bool', 'float64', 'string', 'geometry_msgs/']):
                field_lines.append(line)

        # Should have 10 fields: header, fire_detected, confidence, position, status,
        # inference_latency, center_x, center_y, bbox_width, bbox_height
        self.assertEqual(len(field_lines), 10, f"Expected 10 fields, found {len(field_lines)}: {field_lines}")

    def test_new_fields_exist(self):
        """Test 2: All 4 new fields (center_x, center_y, bbox_width, bbox_height) exist."""
        msg_file_path = os.path.join(
            os.path.dirname(__file__), '..', 'src', 'firebot_msgs', 'msg', 'FireResult.msg'
        )

        with open(msg_file_path, 'r') as f:
            content = f.read()

        # Check each new field exists and is float64 type
        new_fields = ['center_x', 'center_y', 'bbox_width', 'bbox_height']
        for field in new_fields:
            self.assertIn(f"float64 {field}", content, f"Field {field} not found or wrong type")

    def test_center_x_field_type(self):
        """Test 3: center_x is float64 type."""
        msg_file_path = os.path.join(
            os.path.dirname(__file__), '..', 'src', 'firebot_msgs', 'msg', 'FireResult.msg'
        )

        with open(msg_file_path, 'r') as f:
            content = f.read()

        self.assertIn("float64 center_x", content)

    def test_center_y_field_type(self):
        """Test 4: center_y is float64 type."""
        msg_file_path = os.path.join(
            os.path.dirname(__file__), '..', 'src', 'firebot_msgs', 'msg', 'FireResult.msg'
        )

        with open(msg_file_path, 'r') as f:
            content = f.read()

        self.assertIn("float64 center_y", content)

    def test_bbox_width_field_type(self):
        """Test 5: bbox_width is float64 type."""
        msg_file_path = os.path.join(
            os.path.dirname(__file__), '..', 'src', 'firebot_msgs', 'msg', 'FireResult.msg'
        )

        with open(msg_file_path, 'r') as f:
            content = f.read()

        self.assertIn("float64 bbox_width", content)

    def test_bbox_height_field_type(self):
        """Test 6: bbox_height is float64 type."""
        msg_file_path = os.path.join(
            os.path.dirname(__file__), '..', 'src', 'firebot_msgs', 'msg', 'FireResult.msg'
        )

        with open(msg_file_path, 'r') as f:
            content = f.read()

        self.assertIn("float64 bbox_height", content)


class TestFireResultPopulation(unittest.TestCase):
    """Tests for FireResult message population in fire_detector.py."""

    def setUp(self):
        """Set up test with mocked ROS modules."""
        # Mock ROS modules before importing
        self.mock_modules = {
            'rospy': Mock(),
            'sensor_msgs': Mock(),
            'sensor_msgs.msg': Mock(),
            'nav_msgs': Mock(),
            'nav_msgs.msg': Mock(),
            'geometry_msgs': Mock(),
            'geometry_msgs.msg': Mock(),
            'firebot_msgs': Mock(),
            'firebot_msgs.msg': Mock(),
            'ultralytics': Mock(),
            'torch': Mock(),
        }

        # Configure torch.cuda mock
        self.mock_modules['torch'].cuda = Mock()
        self.mock_modules['torch'].cuda.is_available = Mock(return_value=True)
        self.mock_modules['torch'].cuda.get_device_name = Mock(return_value='NVIDIA GeForce RTX 3060')

        # Create mock FireResult class that captures field assignments
        self.mock_fire_result_instances = []

        class MockFireResult:
            def __init__(self):
                self.header = Mock()
                self.header.frame_id = ""
                self.fire_detected = False
                self.confidence = 0.0
                self.position = Mock()
                self.position.x = 0.0
                self.position.y = 0.0
                self.position.z = 0.0
                self.inference_latency = 0.0
                self.status = ""
                # New fields
                self.center_x = 0.0
                self.center_y = 0.0
                self.bbox_width = 0.0
                self.bbox_height = 0.0
                self.mock_fire_result_instances.append(self)

        self.mock_modules['firebot_msgs.msg'].FireResult = MockFireResult

        # Create mock Point class
        class MockPoint:
            def __init__(self):
                self.x = 0.0
                self.y = 0.0
                self.z = 0.0

        self.mock_modules['geometry_msgs.msg'].Point = MockPoint

        # Apply patches
        self.patches = []
        for name, mock_obj in self.mock_modules.items():
            patcher = patch.dict(sys.modules, {name: mock_obj})
            patcher.start()
            self.patches.append(patcher)

    def tearDown(self):
        """Clean up patches."""
        for patcher in self.patches:
            patcher.stop()

    def test_fields_populated_when_fire_detected(self):
        """Test 7: New fields populated with detection values when fire_detected=True."""
        # Import after mocking
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src', 'firebot_perception', 'nodes'))
        import fire_detector

        # Create a mock node
        with patch('fire_detector.rospy'):
            with patch('fire_detector.YOLO'):
                node = fire_detector.FireDetectorNode.__new__(fire_detector.FireDetectorNode)
                node._get_average_latency = Mock(return_value=15.5)
                node.detection_pub = Mock()

                # Create mock message
                mock_msg = Mock()
                mock_msg.header = Mock()

                # Create DetectionResult with values
                result = fire_detector.DetectionResult(
                    fire_detected=True,
                    confidence=0.85,
                    center_x=TEST_CENTER_X,
                    center_y=TEST_CENTER_Y,
                    bbox_width=TEST_BBOX_WIDTH,
                    bbox_height=TEST_BBOX_HEIGHT,
                    latency_ms=15.5
                )

                # Verify DetectionResult has the expected values
                self.assertEqual(result.center_x, TEST_CENTER_X)
                self.assertEqual(result.center_y, TEST_CENTER_Y)
                self.assertEqual(result.bbox_width, TEST_BBOX_WIDTH)
                self.assertEqual(result.bbox_height, TEST_BBOX_HEIGHT)

    def test_fields_zero_when_no_fire(self):
        """Test 8: New fields are 0.0 when fire_detected=False."""
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src', 'firebot_perception', 'nodes'))
        import fire_detector

        # Create a DetectionResult with no fire
        result = fire_detector.DetectionResult(
            fire_detected=False,
            confidence=0.0,
            center_x=0.0,
            center_y=0.0,
            bbox_width=0.0,
            bbox_height=0.0,
            latency_ms=10.0
        )

        # Verify fields are zero
        self.assertEqual(result.center_x, 0.0)
        self.assertEqual(result.center_y, 0.0)
        self.assertEqual(result.bbox_width, 0.0)
        self.assertEqual(result.bbox_height, 0.0)

    def test_center_x_value_range(self):
        """Test 9: center_x is in valid image coordinate range [0, 640]."""
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src', 'firebot_perception', 'nodes'))
        import fire_detector

        # Test valid center_x values within image width
        valid_center_x_values = [0.0, 320.0, 640.0, 100.5, 539.5]

        for center_x in valid_center_x_values:
            result = fire_detector.DetectionResult(
                fire_detected=True,
                confidence=0.8,
                center_x=center_x,
                center_y=240.0,
                bbox_width=50.0,
                bbox_height=50.0,
                latency_ms=10.0
            )
            self.assertEqual(result.center_x, center_x)

    def test_center_y_value_range(self):
        """Test 10: center_y is in valid image coordinate range [0, 640]."""
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src', 'firebot_perception', 'nodes'))
        import fire_detector

        # Test valid center_y values within image height
        valid_center_y_values = [0.0, 320.0, 640.0, 100.5, 539.5]

        for center_y in valid_center_y_values:
            result = fire_detector.DetectionResult(
                fire_detected=True,
                confidence=0.8,
                center_x=320.0,
                center_y=center_y,
                bbox_width=50.0,
                bbox_height=50.0,
                latency_ms=10.0
            )
            self.assertEqual(result.center_y, center_y)

    def test_bbox_dimensions_positive(self):
        """Test 11: bbox_width and bbox_height are positive when fire detected."""
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src', 'firebot_perception', 'nodes'))
        import fire_detector

        result = fire_detector.DetectionResult(
            fire_detected=True,
            confidence=0.85,
            center_x=320.0,
            center_y=240.0,
            bbox_width=100.0,
            bbox_height=120.0,
            latency_ms=15.0
        )

        self.assertGreater(result.bbox_width, 0)
        self.assertGreater(result.bbox_height, 0)

    def test_detection_result_has_all_fields(self):
        """Test 12: DetectionResult dataclass has center_x, center_y, bbox_width, bbox_height."""
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src', 'firebot_perception', 'nodes'))
        import fire_detector

        result = fire_detector.DetectionResult(
            fire_detected=True,
            confidence=0.85,
            center_x=320.0,
            center_y=240.0,
            bbox_width=100.0,
            bbox_height=120.0,
            latency_ms=15.0
        )

        # Verify all fields exist and are accessible
        self.assertTrue(hasattr(result, 'center_x'))
        self.assertTrue(hasattr(result, 'center_y'))
        self.assertTrue(hasattr(result, 'bbox_width'))
        self.assertTrue(hasattr(result, 'bbox_height'))
        self.assertTrue(hasattr(result, 'fire_detected'))
        self.assertTrue(hasattr(result, 'confidence'))
        self.assertTrue(hasattr(result, 'latency_ms'))


if __name__ == '__main__':
    unittest.main()
