#!/usr/bin/env python3.8
"""Unit tests for odometry correction node.

Tests NAV-04 (scale compensation) and NAV-05 (velocity deadzone).
"""
import os
import sys
import unittest
from unittest.mock import Mock, MagicMock, patch

# Add parent directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))


class TestOdometryCorrection(unittest.TestCase):
    """Test suite for odometry correction node."""

    def setUp(self):
        """Set up test fixtures."""
        self.odom_scale = 26.08
        self.velocity_deadzone = 0.001

    def _create_odometry_msg(self, x=0.0, y=0.0, vx=0.0, vy=0.0,
                             orient_x=0.0, orient_y=0.0, orient_z=0.0, orient_w=1.0):
        """Create a mock Odometry message."""
        msg = Mock()
        msg.pose.pose.position.x = x
        msg.pose.pose.position.y = y
        msg.pose.pose.position.z = 0.0
        msg.pose.pose.orientation.x = orient_x
        msg.pose.pose.orientation.y = orient_y
        msg.pose.pose.orientation.z = orient_z
        msg.pose.pose.orientation.w = orient_w
        msg.pose.covariance = [0.0] * 36
        msg.twist.twist.linear.x = vx
        msg.twist.twist.linear.y = vy
        msg.twist.twist.linear.z = 0.0
        msg.twist.twist.angular.x = 0.0
        msg.twist.twist.angular.y = 0.0
        msg.twist.twist.angular.z = 0.0
        msg.twist.covariance = [0.0] * 36
        return msg

    def test_position_scaling(self):
        """Test 1: Position scaling - input (1.0, 2.0) -> output (26.08, 52.16)."""
        from nodes.odom_correction import apply_corrections

        msg = self._create_odometry_msg(x=1.0, y=2.0)
        apply_corrections(msg, self.odom_scale, self.velocity_deadzone)

        self.assertAlmostEqual(msg.pose.pose.position.x, 26.08, places=5)
        self.assertAlmostEqual(msg.pose.pose.position.y, 52.16, places=5)

    def test_velocity_scaling(self):
        """Test 2: Velocity scaling - input (1.0, 2.0) -> output (26.08, 52.16)."""
        from nodes.odom_correction import apply_corrections

        msg = self._create_odometry_msg(vx=1.0, vy=2.0)
        apply_corrections(msg, self.odom_scale, self.velocity_deadzone)

        self.assertAlmostEqual(msg.twist.twist.linear.x, 26.08, places=5)
        self.assertAlmostEqual(msg.twist.twist.linear.y, 52.16, places=5)

    def test_velocity_deadzone_below_threshold(self):
        """Test 3: Velocity deadzone - scaled value below 0.001 -> output 0.0.

        Raw input 0.00003 * 26.08 = 0.00078 < 0.001 threshold -> zeroed.
        """
        from nodes.odom_correction import apply_corrections

        # 0.00003 * 26.08 = 0.0007824 < 0.001 -> should be zeroed
        msg = self._create_odometry_msg(vx=0.00003, vy=0.00003)
        apply_corrections(msg, self.odom_scale, self.velocity_deadzone)

        self.assertEqual(msg.twist.twist.linear.x, 0.0)
        self.assertEqual(msg.twist.twist.linear.y, 0.0)

    def test_velocity_deadzone_negative(self):
        """Test: Velocity deadzone applies to negative values.

        Raw input -0.00003 * 26.08 = -0.00078, abs() < 0.001 -> zeroed.
        """
        from nodes.odom_correction import apply_corrections

        # -0.00003 * 26.08 = -0.0007824, abs() < 0.001 -> should be zeroed
        msg = self._create_odometry_msg(vx=-0.00003, vy=-0.00003)
        apply_corrections(msg, self.odom_scale, self.velocity_deadzone)

        self.assertEqual(msg.twist.twist.linear.x, 0.0)
        self.assertEqual(msg.twist.twist.linear.y, 0.0)

    def test_velocity_pass_through(self):
        """Test 4: Velocity pass-through - input 0.01 -> output 0.2608 (after scaling)."""
        from nodes.odom_correction import apply_corrections

        msg = self._create_odometry_msg(vx=0.01, vy=0.01)
        apply_corrections(msg, self.odom_scale, self.velocity_deadzone)

        # 0.01 * 26.08 = 0.2608
        self.assertAlmostEqual(msg.twist.twist.linear.x, 0.2608, places=5)
        self.assertAlmostEqual(msg.twist.twist.linear.y, 0.2608, places=5)

    def test_orientation_unchanged(self):
        """Test 5: Orientation unchanged - quaternion passes through unmodified."""
        from nodes.odom_correction import apply_corrections

        msg = self._create_odometry_msg(
            x=1.0, y=2.0,
            orient_x=0.1, orient_y=0.2, orient_z=0.3, orient_w=0.4
        )
        apply_corrections(msg, self.odom_scale, self.velocity_deadzone)

        # Orientation should be unchanged
        self.assertEqual(msg.pose.pose.orientation.x, 0.1)
        self.assertEqual(msg.pose.pose.orientation.y, 0.2)
        self.assertEqual(msg.pose.pose.orientation.z, 0.3)
        self.assertEqual(msg.pose.pose.orientation.w, 0.4)

    def test_covariance_preserved(self):
        """Test 6: Covariance matrices preserved."""
        from nodes.odom_correction import apply_corrections

        msg = self._create_odometry_msg(x=1.0, y=2.0)
        msg.pose.covariance = [i * 0.1 for i in range(36)]
        msg.twist.covariance = [i * 0.2 for i in range(36)]

        apply_corrections(msg, self.odom_scale, self.velocity_deadzone)

        # Covariance should be unchanged
        self.assertEqual(msg.pose.covariance, [i * 0.1 for i in range(36)])
        self.assertEqual(msg.twist.covariance, [i * 0.2 for i in range(36)])

    def test_deadzone_boundary_exact(self):
        """Test: Deadzone boundary at exactly 0.001 -> should be set to 0.0.

        Raw input 0.00003834 * 26.08 = 0.0009999... < 0.001 -> zeroed.
        """
        from nodes.odom_correction import apply_corrections

        # Raw velocity that results in exactly 0.00099987 < 0.001 after scaling
        raw_v = 0.001 / self.odom_scale * 0.999  # Just under threshold
        msg = self._create_odometry_msg(vx=raw_v, vy=raw_v)
        apply_corrections(msg, self.odom_scale, self.velocity_deadzone)

        self.assertEqual(msg.twist.twist.linear.x, 0.0)
        self.assertEqual(msg.twist.twist.linear.y, 0.0)

    def test_deadzone_boundary_above(self):
        """Test: Deadzone boundary above 0.0011 -> should pass through."""
        from nodes.odom_correction import apply_corrections

        msg = self._create_odometry_msg(vx=0.0011, vy=0.0011)
        apply_corrections(msg, self.odom_scale, self.velocity_deadzone)

        # 0.0011 * 26.08 = 0.028688
        self.assertAlmostEqual(msg.twist.twist.linear.x, 0.028688, places=6)
        self.assertAlmostEqual(msg.twist.twist.linear.y, 0.028688, places=6)


class TestNoTfArchitecture(unittest.TestCase):
    """Test No-TF architecture constraints."""

    def test_no_tf2_ros_imports(self):
        """Test 7: No tf2_ros imports in source code."""
        import ast
        import os

        node_path = os.path.join(
            os.path.dirname(__file__), '..', 'nodes', 'odom_correction.py'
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
                    f"Forbidden import '{f}' found in odom_correction.py")


if __name__ == '__main__':
    unittest.main()
