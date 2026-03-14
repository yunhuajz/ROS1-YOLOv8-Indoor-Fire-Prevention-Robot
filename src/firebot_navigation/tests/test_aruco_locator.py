#!/usr/bin/env python3.8
"""Unit tests for ArUco marker detection node.

Tests cover:
- Distance calculation with hardcoded formula
- Center calculation from corner points
- Image decoding from compressed format
- Marker detection with mocked OpenCV
- Multiple marker handling
- No-tf verification
"""

import unittest
from unittest.mock import Mock, patch, MagicMock
import numpy as np
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'nodes'))

# Mock rospy before importing aruco_locator
sys.modules['rospy'] = Mock()
sys.modules['sensor_msgs'] = Mock()
sys.modules['sensor_msgs.msg'] = Mock()

# Create a mock module that returns a fresh Mock for each MarkerDetection call
mock_msg_module = Mock()
def create_marker_detection():
    """Create a fresh MarkerDetection mock for each instantiation."""
    m = Mock()
    m.marker_id = None
    m.distance = 0.0
    m.center_x = 0.0
    m.header = Mock()
    return m
mock_msg_module.MarkerDetection = create_marker_detection

sys.modules['firebot_navigation'] = Mock()
sys.modules['firebot_navigation.msg'] = mock_msg_module

import aruco_locator


class TestArucoLocator(unittest.TestCase):
    """Test cases for ArUco locator node."""

    def setUp(self):
        """Set up test fixtures."""
        # Create a mock node to test methods
        with patch('aruco_locator.rospy'):
            self.node = aruco_locator.ArucoLocatorNode.__new__(aruco_locator.ArucoLocatorNode)
            self.node.aruco_dict = Mock()
            self.node.aruco_params = Mock()
            self.node.aruco_detector = Mock()
            self.node.detection_pub = Mock()

    def test_distance_calculation_hardcoded_formula(self):
        """Test 1: Distance calculation uses hardcoded formula (0.081 * 455.74) / pixel_width."""
        # Create a square marker corner (4 points)
        corner = np.array([
            [100.0, 100.0],  # top-left
            [191.0, 100.0],  # top-right (width = 91 pixels)
            [191.0, 191.0],  # bottom-right
            [100.0, 191.0]   # bottom-left
        ])

        distance = self.node.calculate_distance(corner)

        # Expected: (0.081 * 455.74) / 91 = 36.91494 / 91 = ~0.4056
        expected = (0.081 * 455.74) / 91.0
        self.assertAlmostEqual(distance, expected, places=5)

    def test_distance_calculation_91px_width(self):
        """Test 2: Distance with 91px width should be ~0.406m."""
        corner = np.array([
            [0.0, 0.0],
            [91.0, 0.0],
            [91.0, 91.0],
            [0.0, 91.0]
        ])

        distance = self.node.calculate_distance(corner)

        # (0.081 * 455.74) / 91 = 36.91494 / 91 = ~0.40566
        self.assertAlmostEqual(distance, 0.40566, places=3)

    def test_center_calculation(self):
        """Test 3: Center calculation - corners at x=[100,200,200,100] should give center_x=150."""
        corner = np.array([
            [100.0, 50.0],
            [200.0, 50.0],
            [200.0, 150.0],
            [100.0, 150.0]
        ])

        center_x = self.node.calculate_center(corner)

        self.assertEqual(center_x, 150.0)

    def test_center_calculation_various_positions(self):
        """Test center calculation with various marker positions."""
        test_cases = [
            # corners_x, expected_center
            ([0, 100, 100, 0], 50.0),
            ([200, 300, 300, 200], 250.0),
            ([320, 340, 340, 320], 330.0),
            ([0, 640, 640, 0], 320.0),
        ]

        for corners_x, expected in test_cases:
            corner = np.array([
                [corners_x[0], 0],
                [corners_x[1], 0],
                [corners_x[2], 100],
                [corners_x[3], 100]
            ])
            center_x = self.node.calculate_center(corner)
            self.assertAlmostEqual(center_x, expected, places=1)

    @patch('aruco_locator.cv2.imdecode')
    @patch('aruco_locator.np.frombuffer')
    def test_compressed_image_decoding(self, mock_frombuffer, mock_imdecode):
        """Test 4: Compressed image decoding uses cv2.imdecode(np.frombuffer(...), cv2.IMREAD_COLOR)."""
        # Setup mocks
        mock_msg = Mock()
        mock_msg.data = b'fake_image_data'
        mock_frombuffer.return_value = np.array([1, 2, 3], dtype=np.uint8)
        mock_imdecode.return_value = np.zeros((480, 640, 3), dtype=np.uint8)

        # Mock detector to return empty results
        self.node.aruco_detector.detectMarkers.return_value = (None, None, None)
        self.node.image_callback(mock_msg)

        # Verify cv2.imdecode was called with correct arguments
        mock_frombuffer.assert_called_once_with(mock_msg.data, np.uint8)
        mock_imdecode.assert_called_once()
        call_args = mock_imdecode.call_args
        self.assertEqual(call_args[0][1], aruco_locator.cv2.IMREAD_COLOR)

    @patch('aruco_locator.cv2.imdecode')
    def test_no_markers_no_publish(self, mock_imdecode):
        """Test 5: No markers detected (ids is None) should not publish any message."""
        # Setup
        mock_msg = Mock()
        mock_msg.data = b'fake_image_data'
        mock_msg.header = Mock()
        mock_imdecode.return_value = np.zeros((480, 640, 3), dtype=np.uint8)

        # Mock detector to return no markers (ids=None)
        self.node.aruco_detector.detectMarkers.return_value = (None, None, None)
        self.node.image_callback(mock_msg)

        # Verify no message was published
        self.node.detection_pub.publish.assert_not_called()

    @patch('aruco_locator.cv2.imdecode')
    def test_multiple_markers_individual_messages(self, mock_imdecode):
        """Test 6: Multiple markers should each get individual MarkerDetection message."""
        # Setup
        mock_msg = Mock()
        mock_msg.data = b'fake_image_data'
        mock_msg.header = Mock()
        mock_imdecode.return_value = np.zeros((480, 640, 3), dtype=np.uint8)

        # Mock detector to return 2 markers
        corners = [
            np.array([[[100, 100], [191, 100], [191, 191], [100, 191]]], dtype=np.float32),
            np.array([[[300, 100], [391, 100], [391, 191], [300, 191]]], dtype=np.float32)
        ]
        ids = np.array([[5], [10]])

        self.node.aruco_detector.detectMarkers.return_value = (corners, ids, None)
        self.node.image_callback(mock_msg)

        # Verify exactly 2 messages were published
        self.assertEqual(self.node.detection_pub.publish.call_count, 2)

        # Get all marker IDs from published messages
        published_ids = [call[0][0].marker_id for call in self.node.detection_pub.publish.call_args_list]

        # Verify both markers were detected
        self.assertIn(5, published_ids)
        self.assertIn(10, published_ids)

    def test_no_tf2_ros_imports(self):
        """Test 7: No tf2_ros imports in source code."""
        import inspect
        source = inspect.getsource(aruco_locator)

        self.assertNotIn('tf2_ros', source)
        self.assertNotIn('TransformBroadcaster', source)
        self.assertNotIn('transformations', source)

    @patch('aruco_locator.cv2.imdecode')
    def test_marker_detection_values(self, mock_imdecode):
        """Test complete marker detection flow with calculated values."""
        # Setup
        mock_msg = Mock()
        mock_msg.data = b'fake_image_data'
        mock_msg.header = Mock()
        mock_imdecode.return_value = np.zeros((480, 640, 3), dtype=np.uint8)

        # Single marker at known position
        corners = [
            np.array([[[100, 100], [191, 100], [191, 191], [100, 191]]], dtype=np.float32)
        ]
        ids = np.array([[42]])

        self.node.aruco_detector.detectMarkers.return_value = (corners, ids, None)
        self.node.image_callback(mock_msg)

        # Verify the published message
        call_args = self.node.detection_pub.publish.call_args
        detection = call_args[0][0]

        self.assertEqual(detection.marker_id, 42)
        self.assertAlmostEqual(detection.distance, 0.40566, places=3)
        self.assertEqual(detection.center_x, 145.5)  # (100 + 191 + 191 + 100) / 4 = 145.5

    def test_constants_values(self):
        """Verify constants are set to locked values."""
        self.assertEqual(aruco_locator.ArucoLocatorNode.ARUCO_DICT, 0)  # DICT_4X4_50 = 0
        self.assertEqual(aruco_locator.ArucoLocatorNode.MARKER_SIZE, 0.081)
        self.assertEqual(aruco_locator.ArucoLocatorNode.FX, 455.74)


class TestDistanceFormula(unittest.TestCase):
    """Specific tests for the hardcoded distance formula."""

    def setUp(self):
        """Set up test node."""
        with patch('aruco_locator.rospy'):
            self.node = aruco_locator.ArucoLocatorNode.__new__(aruco_locator.ArucoLocatorNode)

    def test_hardcoded_formula_literal_in_code(self):
        """Verify the literal (0.081 * 455.74) appears in source code."""
        import inspect
        source = inspect.getsource(aruco_locator.ArucoLocatorNode.calculate_distance)

        # Check that the hardcoded formula is present
        self.assertIn('0.081 * 455.74', source)

    def test_distance_varies_with_width(self):
        """Test that distance varies correctly with pixel width."""
        # Wider marker = closer distance
        wide_corner = np.array([[0, 0], [182, 0], [182, 182], [0, 182]], dtype=np.float32)
        narrow_corner = np.array([[0, 0], [91, 0], [91, 91], [0, 91]], dtype=np.float32)

        wide_distance = self.node.calculate_distance(wide_corner)
        narrow_distance = self.node.calculate_distance(narrow_corner)

        # Wider marker should be half the distance (182 = 2 * 91)
        self.assertAlmostEqual(wide_distance, narrow_distance / 2, places=5)


if __name__ == '__main__':
    unittest.main()
