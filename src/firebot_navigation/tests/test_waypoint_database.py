#!/usr/bin/env python3.8
"""Unit tests for waypoint database module.

Tests NAV-06: Atomic waypoint persistence with YAML storage.
"""
import os
import sys
import unittest
import tempfile
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))


class TestWaypoint(unittest.TestCase):
    """Test suite for Waypoint dataclass."""

    def test_waypoint_creation(self):
        """Test 1: Waypoint(1.0, 2.0, 0.5, 123.456) creates correct instance."""
        from nodes.waypoint_database import Waypoint

        wp = Waypoint(x=1.0, y=2.0, yaw=0.5, timestamp=123.456)

        self.assertEqual(wp.x, 1.0)
        self.assertEqual(wp.y, 2.0)
        self.assertEqual(wp.yaw, 0.5)
        self.assertEqual(wp.timestamp, 123.456)

    def test_waypoint_immutable(self):
        """Test 2: Frozen dataclass prevents field modification."""
        from nodes.waypoint_database import Waypoint

        wp = Waypoint(x=1.0, y=2.0, yaw=0.5, timestamp=123.456)

        # Attempting to modify should raise FrozenInstanceError
        with self.assertRaises((AttributeError, TypeError)):
            wp.x = 3.0

    def test_waypoint_serialization(self):
        """Test 3: to_dict returns {x, y, yaw, timestamp}."""
        from nodes.waypoint_database import Waypoint

        wp = Waypoint(x=1.0, y=2.0, yaw=0.5, timestamp=123.456)
        result = wp.to_dict()

        expected = {'x': 1.0, 'y': 2.0, 'yaw': 0.5, 'timestamp': 123.456}
        self.assertEqual(result, expected)

    def test_waypoint_deserialization(self):
        """Test 4: from_dict creates Waypoint from dict."""
        from nodes.waypoint_database import Waypoint

        data = {'x': 1.0, 'y': 2.0, 'yaw': 0.5, 'timestamp': 123.456}
        wp = Waypoint.from_dict(data)

        self.assertEqual(wp.x, 1.0)
        self.assertEqual(wp.y, 2.0)
        self.assertEqual(wp.yaw, 0.5)
        self.assertEqual(wp.timestamp, 123.456)

    def test_waypoint_deserialization_with_integers(self):
        """Test: from_dict converts integers to floats."""
        from nodes.waypoint_database import Waypoint

        data = {'x': 1, 'y': 2, 'yaw': 0, 'timestamp': 123}
        wp = Waypoint.from_dict(data)

        self.assertIsInstance(wp.x, float)
        self.assertIsInstance(wp.y, float)
        self.assertIsInstance(wp.yaw, float)
        self.assertIsInstance(wp.timestamp, float)


class TestWaypointDatabase(unittest.TestCase):
    """Test suite for WaypointDatabase class."""

    def setUp(self):
        """Set up test fixtures."""
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / 'waypoint_database.yaml'

    def tearDown(self):
        """Clean up test fixtures."""
        self.temp_dir.cleanup()

    def test_database_load_nonexistent(self):
        """Test 5: Returns empty dict when file missing."""
        from nodes.waypoint_database import WaypointDatabase

        db = WaypointDatabase(self.db_path)

        self.assertEqual(db.get_all(), {})

    def test_database_save_and_get(self):
        """Test 6: Roundtrip save/get preserves data."""
        from nodes.waypoint_database import WaypointDatabase, Waypoint

        db = WaypointDatabase(self.db_path)
        wp = Waypoint(x=1.0, y=2.0, yaw=0.5, timestamp=123.456)

        db.save(1, wp)
        result = db.get(1)

        self.assertIsNotNone(result)
        self.assertEqual(result.x, 1.0)
        self.assertEqual(result.y, 2.0)
        self.assertEqual(result.yaw, 0.5)
        self.assertEqual(result.timestamp, 123.456)

    def test_database_multiple_waypoints(self):
        """Test 7: Handles multiple IDs correctly."""
        from nodes.waypoint_database import WaypointDatabase, Waypoint

        db = WaypointDatabase(self.db_path)
        wp1 = Waypoint(x=1.0, y=2.0, yaw=0.5, timestamp=123.456)
        wp2 = Waypoint(x=3.0, y=4.0, yaw=1.5, timestamp=789.012)

        db.save(1, wp1)
        db.save(2, wp2)

        result1 = db.get(1)
        result2 = db.get(2)

        self.assertIsNotNone(result1)
        self.assertIsNotNone(result2)
        self.assertEqual(result1.x, 1.0)
        self.assertEqual(result2.x, 3.0)

    def test_database_update_existing(self):
        """Test 8: Updates overwrite previous values."""
        from nodes.waypoint_database import WaypointDatabase, Waypoint

        db = WaypointDatabase(self.db_path)
        wp1 = Waypoint(x=1.0, y=2.0, yaw=0.5, timestamp=123.456)
        wp2 = Waypoint(x=9.0, y=8.0, yaw=7.0, timestamp=654.321)

        db.save(1, wp1)
        db.save(1, wp2)
        result = db.get(1)

        self.assertEqual(result.x, 9.0)
        self.assertEqual(result.y, 8.0)

    def test_database_get_nonexistent(self):
        """Test: Returns None for non-existent waypoint."""
        from nodes.waypoint_database import WaypointDatabase

        db = WaypointDatabase(self.db_path)

        result = db.get(999)
        self.assertIsNone(result)


class TestAtomicWrite(unittest.TestCase):
    """Test atomic write pattern."""

    def setUp(self):
        """Set up test fixtures."""
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / 'waypoint_database.yaml'

    def tearDown(self):
        """Clean up test fixtures."""
        self.temp_dir.cleanup()

    def test_atomic_write_pattern(self):
        """Test 9: Verifies temp file created then renamed."""
        from nodes.waypoint_database import WaypointDatabase, Waypoint
        import os

        db = WaypointDatabase(self.db_path)
        wp = Waypoint(x=1.0, y=2.0, yaw=0.5, timestamp=123.456)

        # Track os.replace calls
        replace_calls = []
        original_replace = os.replace

        def mock_replace(src, dst):
            replace_calls.append((src, dst))
            return original_replace(src, dst)

        # Monkey-patch os.replace
        os.replace = mock_replace

        try:
            db.save(1, wp)
        finally:
            os.replace = original_replace

        # Verify os.replace was called
        self.assertEqual(len(replace_calls), 1)
        src, dst = replace_calls[0]
        self.assertTrue(str(src).endswith('.tmp'))
        self.assertEqual(dst, self.db_path)

    def test_yaml_format(self):
        """Test 10: Output matches specification format."""
        from nodes.waypoint_database import WaypointDatabase, Waypoint

        db = WaypointDatabase(self.db_path)
        wp = Waypoint(x=1.0, y=2.0, yaw=0.5, timestamp=123.456)

        db.save(1, wp)

        # Read raw YAML content
        content = self.db_path.read_text()

        # Verify it's valid YAML with expected structure
        import yaml
        data = yaml.safe_load(content)

        self.assertIn(1, data)
        self.assertEqual(data[1]['x'], 1.0)
        self.assertEqual(data[1]['y'], 2.0)
        self.assertEqual(data[1]['yaw'], 0.5)
        self.assertEqual(data[1]['timestamp'], 123.456)


class TestNoTfArchitecture(unittest.TestCase):
    """Test No-TF architecture constraints."""

    def test_no_tf2_ros_imports(self):
        """Test: No tf2_ros imports in source code."""
        import ast

        node_path = os.path.join(
            os.path.dirname(__file__), '..', 'nodes', 'waypoint_database.py'
        )

        with open(node_path, 'r') as f:
            tree = ast.parse(f.read())

        imports = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append(alias.name)
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imports.append(node.module)

        # Check for forbidden imports
        forbidden = ['tf2_ros', 'TransformBroadcaster']
        for imp in imports:
            for f in forbidden:
                self.assertNotIn(f, imp,
                    f"Forbidden import '{f}' found in waypoint_database.py")


class TestShebang(unittest.TestCase):
    """Test Python 3.8 shebang requirement."""

    def test_python38_shebang(self):
        """Test: File has strict Python 3.8 shebang."""
        node_path = os.path.join(
            os.path.dirname(__file__), '..', 'nodes', 'waypoint_database.py'
        )

        with open(node_path, 'r') as f:
            first_line = f.readline().strip()

        self.assertEqual(first_line, '#!/usr/bin/env python3.8')


if __name__ == '__main__':
    unittest.main()
