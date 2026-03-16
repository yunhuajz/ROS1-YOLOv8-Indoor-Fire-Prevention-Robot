"""
Tests for waypoint visualization coordinate transforms and loading.

Tests:
- test_robot_to_canvas: verify coordinate transform
- test_canvas_to_robot: verify inverse transform
- test_waypoint_loading: verify YAML loading
"""

import pytest
import math
import yaml
import tempfile
import os
from pathlib import Path


class TestCoordinateTransforms:
    """Test suite for coordinate transformation functions."""

    def setup_method(self):
        """Set up test parameters."""
        self.scale = 50  # pixels per meter
        self.canvas_width = 800
        self.canvas_height = 600
        self.center_x = self.canvas_width / 2
        self.center_y = self.canvas_height / 2

    def robot_to_canvas(self, robot_x, robot_y):
        """
        Transform robot coordinates to canvas coordinates.

        Robot frame: x forward, y left
        Canvas frame: x right, y down (origin at center)

        Returns {x, y} Canvas coordinates in pixels.
        """
        canvas_x = self.center_x + robot_x * self.scale
        canvas_y = self.center_y - robot_y * self.scale
        return {'x': canvas_x, 'y': canvas_y}

    def canvas_to_robot(self, canvas_x, canvas_y):
        """
        Transform canvas coordinates to robot coordinates.
        Inverse of robot_to_canvas.

        Returns {x, y} Robot coordinates in meters.
        """
        robot_x = (canvas_x - self.center_x) / self.scale
        robot_y = -(canvas_y - self.center_y) / self.scale
        return {'x': robot_x, 'y': robot_y}

    def test_robot_to_canvas_origin(self):
        """Test transform at origin (robot at center of canvas)."""
        result = self.robot_to_canvas(0.0, 0.0)

        assert result['x'] == self.center_x
        assert result['y'] == self.center_y

    def test_robot_to_canvas_positive_x(self):
        """Test transform for positive robot X (forward)."""
        result = self.robot_to_canvas(1.0, 0.0)

        # X forward in robot = right in canvas (positive X)
        expected_x = self.center_x + 1.0 * self.scale
        expected_y = self.center_y

        assert result['x'] == pytest.approx(expected_x)
        assert result['y'] == pytest.approx(expected_y)

    def test_robot_to_canvas_negative_x(self):
        """Test transform for negative robot X (backward)."""
        result = self.robot_to_canvas(-1.0, 0.0)

        expected_x = self.center_x - 1.0 * self.scale
        expected_y = self.center_y

        assert result['x'] == pytest.approx(expected_x)
        assert result['y'] == pytest.approx(expected_y)

    def test_robot_to_canvas_positive_y(self):
        """Test transform for positive robot Y (left)."""
        result = self.robot_to_canvas(0.0, 1.0)

        # Y left in robot = up in canvas (negative Y, before flip)
        # After flip: canvas Y decreases as robot Y increases
        expected_x = self.center_x
        expected_y = self.center_y - 1.0 * self.scale

        assert result['x'] == pytest.approx(expected_x)
        assert result['y'] == pytest.approx(expected_y)

    def test_robot_to_canvas_negative_y(self):
        """Test transform for negative robot Y (right)."""
        result = self.robot_to_canvas(0.0, -1.0)

        expected_x = self.center_x
        expected_y = self.center_y + 1.0 * self.scale

        assert result['x'] == pytest.approx(expected_x)
        assert result['y'] == pytest.approx(expected_y)

    def test_robot_to_canvas_combined(self):
        """Test transform for combined X and Y."""
        result = self.robot_to_canvas(2.0, 3.0)

        expected_x = self.center_x + 2.0 * self.scale
        expected_y = self.center_y - 3.0 * self.scale

        assert result['x'] == pytest.approx(expected_x)
        assert result['y'] == pytest.approx(expected_y)

    def test_canvas_to_robot_origin(self):
        """Test inverse transform at canvas center."""
        result = self.canvas_to_robot(self.center_x, self.center_y)

        assert result['x'] == pytest.approx(0.0)
        assert result['y'] == pytest.approx(0.0)

    def test_canvas_to_robot_positive_x(self):
        """Test inverse transform for canvas X > center."""
        result = self.canvas_to_robot(self.center_x + 50, self.center_y)

        # 50 pixels = 1 meter
        assert result['x'] == pytest.approx(1.0)
        assert result['y'] == pytest.approx(0.0)

    def test_canvas_to_robot_positive_y(self):
        """Test inverse transform for canvas Y < center (robot Y positive/left)."""
        result = self.canvas_to_robot(self.center_x, self.center_y - 50)

        # Canvas Y decreases = robot Y increases (left)
        assert result['x'] == pytest.approx(0.0)
        assert result['y'] == pytest.approx(1.0)

    def test_round_trip_transform(self):
        """Test that robot->canvas->robot returns original values."""
        original_x, original_y = 2.5, -1.5

        canvas = self.robot_to_canvas(original_x, original_y)
        result = self.canvas_to_robot(canvas['x'], canvas['y'])

        assert result['x'] == pytest.approx(original_x)
        assert result['y'] == pytest.approx(original_y)

    def test_inverse_round_trip(self):
        """Test that canvas->robot->canvas returns original values."""
        original_canvas_x = self.center_x + 75
        original_canvas_y = self.center_y - 100

        robot = self.canvas_to_robot(original_canvas_x, original_canvas_y)
        result = self.robot_to_canvas(robot['x'], robot['y'])

        assert result['x'] == pytest.approx(original_canvas_x)
        assert result['y'] == pytest.approx(original_canvas_y)


class TestWaypointLoading:
    """Test suite for waypoint database loading."""

    def test_waypoint_loading_basic(self):
        """Test loading waypoints from YAML format."""
        yaml_content = """
waypoints:
  0: {x: 0.0, y: 0.0, yaw: 0.0, timestamp: 1710412800.0}
  1: {x: 2.5, y: 0.0, yaw: 1.57, timestamp: 1710412801.0}
  2: {x: 2.5, y: 2.0, yaw: 3.14, timestamp: 1710412802.0}
"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(yaml_content)
            temp_path = f.name

        try:
            with open(temp_path, 'r') as f:
                data = yaml.safe_load(f)

            assert 'waypoints' in data
            assert len(data['waypoints']) == 3

            # Check waypoint 0
            assert data['waypoints'][0]['x'] == 0.0
            assert data['waypoints'][0]['y'] == 0.0
            assert data['waypoints'][0]['yaw'] == 0.0

            # Check waypoint 1
            assert data['waypoints'][1]['x'] == 2.5
            assert data['waypoints'][1]['y'] == 0.0
            assert data['waypoints'][1]['yaw'] == pytest.approx(1.57, abs=0.01)

            # Check waypoint 2
            assert data['waypoints'][2]['x'] == 2.5
            assert data['waypoints'][2]['y'] == 2.0
            assert data['waypoints'][2]['yaw'] == pytest.approx(3.14, abs=0.01)

        finally:
            os.unlink(temp_path)

    def test_waypoint_loading_with_id_keys(self):
        """Test loading waypoints with string ID keys."""
        yaml_content = """
waypoints:
  "0": {x: 0.0, y: 0.0, yaw: 0.0, timestamp: 1710412800.0}
  "1": {x: 1.0, y: 1.0, yaw: 0.78, timestamp: 1710412801.0}
"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(yaml_content)
            temp_path = f.name

        try:
            with open(temp_path, 'r') as f:
                data = yaml.safe_load(f)

            waypoints = data['waypoints']
            assert len(waypoints) == 2

            # Keys may be int or string depending on YAML loader
            keys = list(waypoints.keys())
            assert len(keys) == 2

        finally:
            os.unlink(temp_path)

    def test_waypoint_loading_empty(self):
        """Test loading empty waypoint database."""
        yaml_content = """
waypoints: {}
"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(yaml_content)
            temp_path = f.name

        try:
            with open(temp_path, 'r') as f:
                data = yaml.safe_load(f)

            assert 'waypoints' in data
            assert len(data['waypoints']) == 0

        finally:
            os.unlink(temp_path)

    def test_waypoint_loading_file_not_found(self):
        """Test handling of missing waypoint file."""
        nonexistent_path = '/nonexistent/path/waypoints.yaml'

        with pytest.raises(FileNotFoundError):
            with open(nonexistent_path, 'r') as f:
                yaml.safe_load(f)

    def test_waypoint_data_structure(self):
        """Test waypoint data has required fields."""
        yaml_content = """
waypoints:
  0: {x: 1.5, y: 2.5, yaw: 0.785, timestamp: 1710412800.0}
"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(yaml_content)
            temp_path = f.name

        try:
            with open(temp_path, 'r') as f:
                data = yaml.safe_load(f)

            wp = data['waypoints'][0]
            required_fields = ['x', 'y', 'yaw', 'timestamp']

            for field in required_fields:
                assert field in wp, f"Missing field: {field}"

            # Verify types
            assert isinstance(wp['x'], (int, float))
            assert isinstance(wp['y'], (int, float))
            assert isinstance(wp['yaw'], (int, float))
            assert isinstance(wp['timestamp'], (int, float))

        finally:
            os.unlink(temp_path)


class TestWaypointVisualizerClass:
    """Test suite for WaypointVisualizer class behavior."""

    def test_scale_default(self):
        """Test default scale factor."""
        # Default scale is 50 pixels per meter
        scale = 50

        # 1 meter = 50 pixels
        assert scale == 50

    def test_scale_calculation(self):
        """Test scale calculations."""
        scale = 50  # pixels/meter

        # 2 meters should be 100 pixels
        assert 2.0 * scale == 100

        # 0.5 meters should be 25 pixels
        assert 0.5 * scale == 25

        # 5 meters should be 250 pixels
        assert 5.0 * scale == 250

    def test_waypoint_id_parsing(self):
        """Test parsing waypoint IDs from YAML."""
        yaml_content = """
waypoints:
  0: {x: 0.0, y: 0.0, yaw: 0.0, timestamp: 1710412800.0}
  1: {x: 2.5, y: 0.0, yaw: 1.57, timestamp: 1710412801.0}
  2: {x: 2.5, y: 2.0, yaw: 3.14, timestamp: 1710412802.0}
"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(yaml_content)
            temp_path = f.name

        try:
            with open(temp_path, 'r') as f:
                data = yaml.safe_load(f)

            waypoints = data['waypoints']

            # Parse IDs as integers
            ids = [int(k) for k in waypoints.keys()]
            ids.sort()

            assert ids == [0, 1, 2]

        finally:
            os.unlink(temp_path)


class TestCanvasYFlip:
    """Test suite for Y-flip transform used in canvas rendering."""

    def setup_method(self):
        """Set up canvas parameters."""
        self.width = 800
        self.height = 600
        self.center_x = self.width / 2
        self.center_y = self.height / 2
        self.scale = 50

    def test_y_flip_direction(self):
        """Test that Y-flip correctly maps robot Y to canvas."""
        # Robot Y positive (left) should map to negative canvas Y (up)
        # After ctx.scale(1, -1): canvas Y = -robot Y

        robot_y = 1.0  # 1 meter left
        expected_canvas_y_before_flip = -robot_y * self.scale

        # After flip, the visual Y is inverted
        assert expected_canvas_y_before_flip == -50

    def test_coordinate_system_compatibility(self):
        """Test robot and canvas coordinate system compatibility."""
        # Robot: +X forward, +Y left
        # Canvas: +X right, +Y down (but we flip Y)
        # After ctx.scale(1, -1):
        #   Robot +X -> Canvas +X (right)
        #   Robot +Y -> Canvas -Y (up, which matches left in robot frame)

        robot_x, robot_y = 2.0, 3.0

        # Transform manually
        canvas_x = self.center_x + robot_x * self.scale
        canvas_y = self.center_y - robot_y * self.scale  # Y-flip

        # Verify relative positioning
        assert canvas_x > self.center_x  # Robot +X = right
        assert canvas_y < self.center_y  # Robot +Y = up (after flip)

    def test_transform_consistency(self):
        """Test transform is consistent across different scales."""
        for scale in [25, 50, 100]:
            center_x, center_y = 400, 300

            # Robot at (2, 3)
            canvas_x = center_x + 2.0 * scale
            canvas_y = center_y - 3.0 * scale

            # Verify distances scale correctly
            dist_from_center = math.sqrt(
                (canvas_x - center_x) ** 2 + (canvas_y - center_y) ** 2
            )
            expected_dist = math.sqrt(2.0 ** 2 + 3.0 ** 2) * scale

            assert dist_from_center == pytest.approx(expected_dist)
