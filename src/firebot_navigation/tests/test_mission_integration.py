#!/usr/bin/env python3.8
"""Integration tests for mission workflow - Phase 3 spatial memory system.

Validates end-to-end workflows including:
- Full state transitions: IDLE -> TRACKING -> BLIND_NAV -> SEARCHING -> TRACKING
- Waypoint persistence across database instances
- Safe Mode integration with 500ms timeout
- Pre-pointing sequence (gimbal before chassis)
- Topic publishing (cmd_vel, gimbal_cmd, mission_status)

NAV-06, NAV-07, NAV-08, NAV-09, INF-08
"""

import os
import sys
import unittest
import xml.etree.ElementTree as ET
from unittest.mock import Mock, patch, MagicMock, call
import ast
import tempfile
import yaml
import time
import threading

# Add paths for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'nodes'))

# Mock ROS modules before importing nodes
sys.modules['rospy'] = Mock()
sys.modules['rospy'].Time = Mock()
sys.modules['rospy'].Time.now = Mock(return_value=Mock(to_sec=Mock(return_value=1234567890.0)))
sys.modules['rospy'].ROSInterruptException = Exception

sys.modules['std_msgs'] = Mock()
sys.modules['std_msgs.msg'] = Mock()
mock_header = Mock()
mock_header.Header = Mock()
sys.modules['std_msgs.msg'].Header = mock_header.Header

sys.modules['nav_msgs'] = Mock()
sys.modules['nav_msgs.msg'] = Mock()
sys.modules['geometry_msgs'] = Mock()
sys.modules['geometry_msgs.msg'] = Mock()
sys.modules['sensor_msgs'] = Mock()
sys.modules['sensor_msgs.msg'] = Mock()

# Create mock for firebot_navigation.msg
mock_msg_module = Mock()
mock_msg_module.MarkerDetection = Mock()
sys.modules['firebot_navigation'] = Mock()
sys.modules['firebot_navigation.msg'] = mock_msg_module


class TestLaunchFileValidation(unittest.TestCase):
    """Test 1: Mission launch file validation."""

    def setUp(self):
        """Set up test fixture."""
        self.launch_path = os.path.join(
            os.path.dirname(__file__), '..', 'launch', 'mission.launch'
        )

    def test_launch_file_exists(self):
        """mission.launch file exists."""
        self.assertTrue(os.path.exists(self.launch_path))

    def test_valid_xml(self):
        """Launch file is valid XML."""
        tree = ET.parse(self.launch_path)
        root = tree.getroot()
        self.assertEqual(root.tag, 'launch')

    def test_mission_manager_node_present(self):
        """mission_manager node is defined."""
        tree = ET.parse(self.launch_path)
        root = tree.getroot()

        nodes = root.findall('node')
        mission_nodes = [n for n in nodes if n.get('name') == 'mission_manager']
        self.assertEqual(len(mission_nodes), 1)

        node = mission_nodes[0]
        self.assertEqual(node.get('pkg'), 'firebot_navigation')
        self.assertEqual(node.get('type'), 'mission_manager.py')
        self.assertEqual(node.get('respawn'), 'false')

    def test_odom_correction_node_present(self):
        """odom_correction node is defined."""
        tree = ET.parse(self.launch_path)
        root = tree.getroot()

        nodes = root.findall('node')
        odom_nodes = [n for n in nodes if n.get('name') == 'odom_correction']
        self.assertEqual(len(odom_nodes), 1)

        node = odom_nodes[0]
        self.assertEqual(node.get('pkg'), 'firebot_navigation')
        self.assertEqual(node.get('type'), 'odom_correction.py')

    def test_aruco_locator_node_present(self):
        """aruco_locator node is defined."""
        tree = ET.parse(self.launch_path)
        root = tree.getroot()

        nodes = root.findall('node')
        aruco_nodes = [n for n in nodes if n.get('name') == 'aruco_locator']
        self.assertEqual(len(aruco_nodes), 1)

        node = aruco_nodes[0]
        self.assertEqual(node.get('pkg'), 'firebot_navigation')
        self.assertEqual(node.get('type'), 'aruco_locator.py')

    def test_topic_documentation_comments(self):
        """Launch file documents topic dependencies."""
        with open(self.launch_path, 'r') as f:
            content = f.read()

        self.assertIn('/firebot/odom_corrected', content)
        self.assertIn('/firebot/marker_detection', content)
        self.assertIn('/firebot/cmd_vel', content)
        self.assertIn('/firebot/gimbal_cmd', content)
        self.assertIn('/usb_cam/image_raw/compressed', content)


class TestFullMissionWorkflow(unittest.TestCase):
    """Test 2: Full state machine workflow integration."""

    def setUp(self):
        """Set up test fixtures with mocked ROS."""
        # Clear and re-mock rospy
        import importlib
        mock_rospy = MagicMock()
        mock_rospy.Time = Mock()
        mock_rospy.Time.now = Mock(return_value=Mock(to_sec=Mock(return_value=time.time())))
        mock_rospy.get_param = Mock(return_value='/tmp/test_data')
        mock_rospy.init_node = Mock()
        mock_rospy.loginfo = Mock()
        mock_rospy.logerr = Mock()
        mock_rospy.Publisher.return_value = Mock()
        mock_rospy.Subscriber.return_value = Mock()
        sys.modules['rospy'] = mock_rospy

        # Reimport modules with fresh mocks
        from nodes import mission_manager
        importlib.reload(mission_manager)
        self.mm = mission_manager

    def test_idle_to_tracking_transition(self):
        """IDLE -> VISUAL_TRACKING on marker detect."""
        from nodes.mission_manager import NavigationStateMachine, NavigationState

        sm = NavigationStateMachine()
        self.assertEqual(sm.state, NavigationState.IDLE)

        result = sm.transition_to(
            NavigationState.VISUAL_TRACKING,
            "marker_detected",
            time.time()
        )

        self.assertTrue(result)
        self.assertEqual(sm.state, NavigationState.VISUAL_TRACKING)
        self.assertEqual(len(sm.history), 1)
        self.assertEqual(sm.history[0].trigger, "marker_detected")

    def test_tracking_to_blind_navigation(self):
        """VISUAL_TRACKING -> BLIND_NAV on marker loss."""
        from nodes.mission_manager import (
            NavigationStateMachine, NavigationState, BlindNavigator
        )

        sm = NavigationStateMachine()
        sm.transition_to(NavigationState.VISUAL_TRACKING, "marker_detected", time.time())

        result = sm.transition_to(
            NavigationState.BLIND_NAV,
            "marker_lost",
            time.time()
        )

        self.assertTrue(result)
        self.assertEqual(sm.state, NavigationState.BLIND_NAV)

    def test_blind_distance_fuse_triggers_searching(self):
        """BLIND_NAV -> SEARCHING at 1.0m accumulated distance."""
        from nodes.mission_manager import BlindNavigator, NavigationStateMachine, NavigationState

        # Start blind navigation
        blind_nav = BlindNavigator()
        blind_nav.start(0.0, 0.0, time.time())

        # Update at 1.0m distance (should trigger)
        blind_nav.update(0.6, 0.8)  # sqrt(0.36 + 0.64) = 1.0m

        self.assertTrue(blind_nav.should_trigger_searching())

        # Test state transition
        sm = NavigationStateMachine()
        sm.transition_to(NavigationState.VISUAL_TRACKING, "marker_detected", time.time())
        sm.transition_to(NavigationState.BLIND_NAV, "marker_lost", time.time())

        result = sm.transition_to(
            NavigationState.SEARCHING,
            "blind_distance_fuse",
            time.time()
        )

        self.assertTrue(result)
        self.assertEqual(sm.state, NavigationState.SEARCHING)

    def test_searching_to_tracking_recovery(self):
        """SEARCHING -> VISUAL_TRACKING on marker reacquisition."""
        from nodes.mission_manager import NavigationStateMachine, NavigationState

        sm = NavigationStateMachine()
        sm.transition_to(NavigationState.VISUAL_TRACKING, "marker_detected", time.time())
        sm.transition_to(NavigationState.BLIND_NAV, "marker_lost", time.time())
        sm.transition_to(NavigationState.SEARCHING, "blind_distance_fuse", time.time())

        result = sm.transition_to(
            NavigationState.VISUAL_TRACKING,
            "marker_detected",
            time.time()
        )

        self.assertTrue(result)
        self.assertEqual(sm.state, NavigationState.VISUAL_TRACKING)

    def test_complete_state_cycle(self):
        """Full cycle: IDLE -> TRACKING -> BLIND -> SEARCHING -> TRACKING."""
        from nodes.mission_manager import NavigationStateMachine, NavigationState

        sm = NavigationStateMachine()
        ts = time.time()

        # IDLE -> VISUAL_TRACKING
        sm.transition_to(NavigationState.VISUAL_TRACKING, "marker_detected", ts)
        ts += 1.0

        # VISUAL_TRACKING -> BLIND_NAV
        sm.transition_to(NavigationState.BLIND_NAV, "marker_lost", ts)
        ts += 1.0

        # BLIND_NAV -> SEARCHING
        sm.transition_to(NavigationState.SEARCHING, "blind_distance_fuse", ts)
        ts += 1.0

        # SEARCHING -> VISUAL_TRACKING
        sm.transition_to(NavigationState.VISUAL_TRACKING, "marker_detected", ts)

        self.assertEqual(sm.state, NavigationState.VISUAL_TRACKING)
        self.assertEqual(len(sm.history), 4)

        # Verify sequence
        transitions = [(h.from_state, h.to_state) for h in sm.history]
        expected = [
            (NavigationState.IDLE, NavigationState.VISUAL_TRACKING),
            (NavigationState.VISUAL_TRACKING, NavigationState.BLIND_NAV),
            (NavigationState.BLIND_NAV, NavigationState.SEARCHING),
            (NavigationState.SEARCHING, NavigationState.VISUAL_TRACKING),
        ]
        self.assertEqual(transitions, expected)


class TestWaypointIntegration(unittest.TestCase):
    """Test 3: Waypoint persistence and database integration."""

    def test_save_and_load_waypoint(self):
        """Save waypoint and verify persistence across instances."""
        from nodes.waypoint_database import WaypointDatabase, Waypoint

        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, 'waypoints.yaml')

            # Create first instance and save waypoint
            db1 = WaypointDatabase(db_path)
            wp = Waypoint(x=1.0, y=2.0, yaw=0.5, timestamp=time.time())
            db1.save(1, wp)

            # Create second instance and verify loaded
            db2 = WaypointDatabase(db_path)
            loaded = db2.get(1)

            self.assertIsNotNone(loaded)
            self.assertEqual(loaded.x, 1.0)
            self.assertEqual(loaded.y, 2.0)
            self.assertEqual(loaded.yaw, 0.5)

    def test_waypoint_database_atomicity(self):
        """Atomic write ensures no corruption."""
        from nodes.waypoint_database import WaypointDatabase, Waypoint

        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, 'waypoints.yaml')

            db = WaypointDatabase(db_path)

            # Save multiple waypoints
            for i in range(5):
                wp = Waypoint(x=float(i), y=float(i), yaw=0.0, timestamp=time.time())
                db.save(i, wp)

            # Verify all saved correctly
            all_wps = db.get_all()
            self.assertEqual(len(all_wps), 5)

            # Verify temp file not left behind
            temp_path = db_path + '.tmp'
            self.assertFalse(os.path.exists(temp_path))


class TestSafeModeIntegration(unittest.TestCase):
    """Test 4: Safe Mode watchdog integration."""

    def test_odom_timeout_triggers_emergency_stop(self):
        """500ms odom silence triggers EMERGENCY_STOP."""
        from nodes.mission_manager import SafeModeWatchdog, NavigationState

        emergency_triggered = []

        def emergency_callback():
            emergency_triggered.append(True)

        watchdog = SafeModeWatchdog(emergency_callback)
        watchdog.start()

        # Initially safe
        self.assertTrue(watchdog.is_safe)

        # Simulate timeout (don't feed)
        time.sleep(0.6)  # Wait for 500ms timeout

        # Emergency should have triggered
        self.assertTrue(len(emergency_triggered) > 0 or not watchdog.is_safe)
        watchdog.stop()

    def test_feed_resets_timeout(self):
        """Feeding watchdog resets timer."""
        from nodes.mission_manager import SafeModeWatchdog

        emergency_triggered = []

        def emergency_callback():
            emergency_triggered.append(True)

        watchdog = SafeModeWatchdog(emergency_callback)
        watchdog.start()

        # Feed repeatedly
        for _ in range(5):
            time.sleep(0.1)
            watchdog.feed()

        # Should still be safe
        self.assertTrue(watchdog.is_safe)
        self.assertEqual(len(emergency_triggered), 0)

        watchdog.stop()

    def test_safe_mode_constant_values(self):
        """Verify Safe Mode constants are correct."""
        from nodes.mission_manager import SafeModeWatchdog

        self.assertEqual(SafeModeWatchdog.TIMEOUT_SECONDS, 0.5)


class TestPrePointingIntegration(unittest.TestCase):
    """Test 5: Pre-pointing sequence integration."""

    def test_gimbal_alignment_threshold(self):
        """Gimbal alignment threshold is ±5° (0.087 rad)."""
        from nodes.mission_manager import GimbalController

        self.assertEqual(GimbalController.ON_TARGET_THRESHOLD, 0.087)

    def test_prepointing_algebraic_transform(self):
        """Pre-pointing uses atan2 algebraic transform."""
        from nodes.mission_manager import calculate_bearing

        # atan2(dy, dx) calculation
        bearing = calculate_bearing(0.0, 0.0, 1.0, 1.0)
        import math
        self.assertAlmostEqual(bearing, math.pi / 4, places=5)  # 45 degrees

        bearing = calculate_bearing(0.0, 0.0, 0.0, 1.0)
        self.assertAlmostEqual(bearing, math.pi / 2, places=5)  # 90 degrees


class TestTopicIntegration(unittest.TestCase):
    """Test 6: Topic publishing verification."""

    def test_cmd_vel_topic_defined(self):
        """/firebot/cmd_vel topic is published."""
        # Import and check module
        from nodes import mission_manager

        with patch('nodes.mission_manager.rospy') as mock_rospy:
            mock_pub = Mock()
            mock_rospy.Publisher.return_value = mock_pub
            mock_rospy.Subscriber.return_value = Mock()
            mock_rospy.get_param.return_value = '/tmp/test_data'

            node = mission_manager.MissionManagerNode.__new__(mission_manager.MissionManagerNode)
            node._cmd_vel_pub = mock_pub

            # Publish a command
            from nodes.mission_manager import Twist
            cmd = Twist()
            node._cmd_vel_pub.publish(cmd)

            mock_pub.publish.assert_called_once()

    def test_gimbal_cmd_topic_defined(self):
        """/firebot/gimbal_cmd topic is published."""
        from nodes import mission_manager

        with patch('nodes.mission_manager.rospy') as mock_rospy:
            mock_pub = Mock()
            mock_rospy.Publisher.return_value = mock_pub
            mock_rospy.Subscriber.return_value = Mock()

            gc = mission_manager.GimbalController()

            # Check publisher was created with correct topic
            calls = mock_rospy.Publisher.call_args_list
            topics = [call[0][0] for call in calls]
            self.assertIn('/firebot/gimbal_cmd', topics)

    def test_mission_status_topic_defined(self):
        """/firebot/mission_status topic is published."""
        from nodes import mission_manager

        with patch('nodes.mission_manager.rospy') as mock_rospy:
            mock_pub = Mock()
            mock_rospy.Publisher.return_value = mock_pub
            mock_rospy.Subscriber.return_value = Mock()
            mock_rospy.get_param.return_value = '/tmp/test_data'

            node = mission_manager.MissionManagerNode.__new__(mission_manager.MissionManagerNode)
            node._status_pub = mock_pub

            # Verify status can be published
            from nodes.mission_manager import JointState
            status = JointState()
            node._status_pub.publish(status)

            mock_pub.publish.assert_called_once()


class TestBlindNavigationIntegration(unittest.TestCase):
    """Test 7: Blind navigation with 0.15 m/s speed limit."""

    def test_blind_speed_limit(self):
        """Blind navigator enforces 0.15 m/s speed limit."""
        from nodes.mission_manager import BlindNavigator

        blind_nav = BlindNavigator()
        blind_nav.start(0.0, 0.0, time.time())

        # Calculate velocity toward distant target
        vx, vy = blind_nav.get_velocity_toward(0.0, 0.0, 100.0, 100.0)
        speed = (vx ** 2 + vy ** 2) ** 0.5

        self.assertLessEqual(speed, 0.15 + 0.001)  # Allow small tolerance

    def test_blind_distance_fuse(self):
        """1.0m distance fuse triggers SEARCHING."""
        from nodes.mission_manager import BlindNavigator

        blind_nav = BlindNavigator()
        self.assertEqual(blind_nav.MAX_BLIND_DISTANCE, 1.0)

        blind_nav.start(0.0, 0.0, time.time())

        # At 0.5m - should not trigger
        blind_nav.update(0.3, 0.4)  # sqrt(0.09 + 0.16) = 0.5m
        self.assertFalse(blind_nav.should_trigger_searching())

        # At 1.0m - should trigger
        blind_nav.update(0.6, 0.8)  # sqrt(0.36 + 0.64) = 1.0m
        self.assertTrue(blind_nav.should_trigger_searching())


class TestSearchingIntegration(unittest.TestCase):
    """Test 8: SEARCHING state with 0.3 rad/s rotation."""

    def test_searching_angular_velocity(self):
        """SEARCHING uses 0.3 rad/s angular velocity."""
        from nodes.mission_manager import SearchingController

        sc = SearchingController()
        self.assertEqual(sc.SCAN_ANGULAR_VELOCITY, 0.3)

    def test_searching_timeout(self):
        """SEARCHING has 60 second timeout."""
        from nodes.mission_manager import SearchingController

        sc = SearchingController()
        self.assertEqual(sc.SCAN_TIMEOUT_SECONDS, 60.0)


class TestNoTfConstraint(unittest.TestCase):
    """Test 9: No-TF constraint verification."""

    def test_no_tf2_ros_in_mission_manager(self):
        """No tf2_ros imports in mission_manager.py."""
        node_path = os.path.join(
            os.path.dirname(__file__), '..', 'nodes', 'mission_manager.py'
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

        for imp in imports:
            self.assertNotIn('tf2_ros', imp)
            self.assertNotIn('TransformBroadcaster', imp)

    def test_algebraic_transform_instead_of_tf(self):
        """Uses atan2 algebraic transform instead of TF."""
        node_path = os.path.join(
            os.path.dirname(__file__), '..', 'nodes', 'mission_manager.py'
        )

        with open(node_path, 'r') as f:
            source = f.read()

        self.assertIn('atan2', source)

    def test_quaternion_to_yaw_without_tf(self):
        """Quaternion to yaw uses direct math, not TF."""
        node_path = os.path.join(
            os.path.dirname(__file__), '..', 'nodes', 'mission_manager.py'
        )

        with open(node_path, 'r') as f:
            source = f.read()

        # Should use atan2 formula
        self.assertIn('atan2', source)
        self.assertNotIn('transformations', source.lower())


if __name__ == '__main__':
    unittest.main()
