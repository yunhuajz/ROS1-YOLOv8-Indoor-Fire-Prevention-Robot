#!/usr/bin/env python3.8
"""Integration tests for firebot_navigation package.

Validates:
- Node module imports
- Message imports
- Launch file XML structure
- Node instantiation with mocked ROS
- Algorithm constraints (No-TF, hardcoded constants)
- Topic remapping
"""

import os
import sys
import unittest
import xml.etree.ElementTree as ET
from unittest.mock import Mock, patch, MagicMock
import ast

# Add paths for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'nodes'))

# Mock ROS modules before importing nodes
sys.modules['rospy'] = Mock()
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


class TestModuleImports(unittest.TestCase):
    """Test 1: Node module imports successfully."""

    def test_odom_correction_imports(self):
        """Test that odom_correction module can be imported."""
        from nodes import odom_correction
        self.assertTrue(hasattr(odom_correction, 'OdometryCorrectionNode'))
        self.assertTrue(hasattr(odom_correction, 'apply_corrections'))

    def test_aruco_locator_imports(self):
        """Test that aruco_locator module can be imported."""
        from nodes import aruco_locator
        self.assertTrue(hasattr(aruco_locator, 'ArucoLocatorNode'))

    def test_import_constants(self):
        """Test that constants are accessible."""
        from nodes.odom_correction import ODOM_SCALE, VELOCITY_DEADZONE
        self.assertEqual(ODOM_SCALE, 26.08)
        self.assertEqual(VELOCITY_DEADZONE, 0.001)


class TestMessageImports(unittest.TestCase):
    """Test 2: Message imports successfully."""

    def test_marker_detection_message_exists(self):
        """Test that MarkerDetection.msg file exists."""
        msg_path = os.path.join(
            os.path.dirname(__file__), '..', 'msg', 'MarkerDetection.msg'
        )
        self.assertTrue(os.path.exists(msg_path), f"MarkerDetection.msg not found at {msg_path}")

    def test_marker_detection_fields(self):
        """Test that MarkerDetection.msg has required fields."""
        msg_path = os.path.join(
            os.path.dirname(__file__), '..', 'msg', 'MarkerDetection.msg'
        )
        with open(msg_path, 'r') as f:
            content = f.read()

        self.assertIn('marker_id', content)
        self.assertIn('distance', content)
        self.assertIn('center_x', content)


class TestLaunchFileValidation(unittest.TestCase):
    """Test 3: Launch file XML validation."""

    def setUp(self):
        """Set up test fixture."""
        self.launch_path = os.path.join(
            os.path.dirname(__file__), '..', 'launch', 'navigation.launch'
        )

    def test_launch_file_exists(self):
        """Launch file exists."""
        self.assertTrue(os.path.exists(self.launch_path))

    def test_valid_xml(self):
        """Launch file is valid XML."""
        tree = ET.parse(self.launch_path)
        root = tree.getroot()
        self.assertEqual(root.tag, 'launch')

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

    def test_respawn_enabled(self):
        """Both nodes have respawn=true."""
        tree = ET.parse(self.launch_path)
        root = tree.getroot()

        for node in root.findall('node'):
            self.assertEqual(node.get('respawn'), 'true',
                           f"Node {node.get('name')} should have respawn=true")

    def test_output_screen(self):
        """Both nodes have output=screen."""
        tree = ET.parse(self.launch_path)
        root = tree.getroot()

        for node in root.findall('node'):
            self.assertEqual(node.get('output'), 'screen',
                           f"Node {node.get('name')} should have output=screen")


class TestNodeInstantiation(unittest.TestCase):
    """Test 4: Node class instantiation with mocked rospy."""

    def test_odom_correction_node_instantiation(self):
        """OdometryCorrectionNode can be instantiated with mocked rospy."""
        # Clear and re-mock rospy as a module with proper attributes
        import importlib
        mock_rospy_module = MagicMock()
        mock_rospy_module.Publisher.return_value = Mock()
        mock_rospy_module.Subscriber.return_value = Mock()
        mock_rospy_module.get_param.side_effect = lambda key, default: default
        sys.modules['rospy'] = mock_rospy_module

        # Reload module to get fresh imports
        from nodes import odom_correction
        importlib.reload(odom_correction)

        node = odom_correction.OdometryCorrectionNode()

        # Verify publisher was created with correct topic
        mock_rospy_module.Publisher.assert_called_once()
        call_args = mock_rospy_module.Publisher.call_args
        self.assertEqual(call_args[0][0], '/firebot/odom_corrected')

    def test_aruco_locator_node_instantiation(self):
        """ArucoLocatorNode can be instantiated with mocked rospy."""
        import aruco_locator

        with patch('aruco_locator.rospy') as mock_rospy:
            mock_rospy.Publisher.return_value = Mock()
            mock_rospy.Subscriber.return_value = Mock()

            node = aruco_locator.ArucoLocatorNode()

            # Verify publisher was created with correct topic
            mock_rospy.Publisher.assert_called_once()
            call_args = mock_rospy.Publisher.call_args
            self.assertEqual(call_args[0][0], '/firebot/marker_detection')


class TestTopicRemapping(unittest.TestCase):
    """Test 5: Topic remapping verification."""

    def test_odom_correction_topics(self):
        """odom_correction subscribes to /odom and publishes to /firebot/odom_corrected."""
        # Clear and re-mock rospy as a module with proper attributes
        import importlib
        mock_rospy_module = MagicMock()
        mock_publisher = Mock()
        mock_subscriber = Mock()
        mock_rospy_module.Publisher.return_value = mock_publisher
        mock_rospy_module.Subscriber.return_value = mock_subscriber
        mock_rospy_module.get_param.side_effect = lambda key, default: default
        sys.modules['rospy'] = mock_rospy_module

        # Reload module to get fresh imports
        from nodes import odom_correction
        importlib.reload(odom_correction)

        node = odom_correction.OdometryCorrectionNode()

        # Check subscription topic
        sub_call = mock_rospy_module.Subscriber.call_args
        self.assertEqual(sub_call[0][0], '/odom')

        # Check publication topic
        pub_call = mock_rospy_module.Publisher.call_args
        self.assertEqual(pub_call[0][0], '/firebot/odom_corrected')

    def test_aruco_locator_topics(self):
        """aruco_locator subscribes to compressed image and publishes marker detections."""
        import aruco_locator

        with patch('aruco_locator.rospy') as mock_rospy:
            mock_publisher = Mock()
            mock_subscriber = Mock()
            mock_rospy.Publisher.return_value = mock_publisher
            mock_rospy.Subscriber.return_value = mock_subscriber

            node = aruco_locator.ArucoLocatorNode()

            # Check subscription topic
            sub_call = mock_rospy.Subscriber.call_args
            self.assertEqual(sub_call[0][0], '/usb_cam/image_raw/compressed')

            # Check publication topic
            pub_call = mock_rospy.Publisher.call_args
            self.assertEqual(pub_call[0][0], '/firebot/marker_detection')


class TestNoTfConstraint(unittest.TestCase):
    """Test 6: No-TF constraint - no tf2_ros or TransformBroadcaster imports."""

    def test_no_tf2_ros_in_odom_correction(self):
        """No tf2_ros imports in odom_correction.py."""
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

        for imp in imports:
            self.assertNotIn('tf2_ros', imp)
            self.assertNotIn('TransformBroadcaster', imp)

    def test_no_tf2_ros_in_aruco_locator(self):
        """No tf2_ros imports in aruco_locator.py."""
        node_path = os.path.join(
            os.path.dirname(__file__), '..', 'nodes', 'aruco_locator.py'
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


class TestConstantsValidation(unittest.TestCase):
    """Test 7: Constants validation - verify hardcoded values."""

    def test_odom_scale_constant(self):
        """ODOM_SCALE = 26.08 is defined in odom_correction.py."""
        from nodes import odom_correction
        self.assertEqual(odom_correction.ODOM_SCALE, 26.08)

    def test_velocity_deadzone_constant(self):
        """VELOCITY_DEADZONE = 0.001 is defined in odom_correction.py."""
        from nodes import odom_correction
        self.assertEqual(odom_correction.VELOCITY_DEADZONE, 0.001)

    def test_velocity_scaling_in_code(self):
        """Both vx and vy are scaled by 26.08 in odom_correction.py."""
        node_path = os.path.join(
            os.path.dirname(__file__), '..', 'nodes', 'odom_correction.py'
        )

        with open(node_path, 'r') as f:
            source = f.read()

        # Check for velocity scaling of both x and y
        self.assertIn('twist.twist.linear.x *= scale', source)
        self.assertIn('twist.twist.linear.y *= scale', source)

    def test_position_scaling_in_code(self):
        """Both x and y positions are scaled by 26.08 in odom_correction.py."""
        node_path = os.path.join(
            os.path.dirname(__file__), '..', 'nodes', 'odom_correction.py'
        )

        with open(node_path, 'r') as f:
            source = f.read()

        # Check for position scaling of both x and y
        self.assertIn('pose.pose.position.x *= scale', source)
        self.assertIn('pose.pose.position.y *= scale', source)

    def test_aruco_constants(self):
        """ArUco constants are correctly defined."""
        import aruco_locator

        self.assertEqual(aruco_locator.ArucoLocatorNode.MARKER_SIZE, 0.081)
        self.assertEqual(aruco_locator.ArucoLocatorNode.FX, 455.74)

    def test_cv2_imdecode_usage(self):
        """cv2.imdecode is used in aruco_locator.py."""
        node_path = os.path.join(
            os.path.dirname(__file__), '..', 'nodes', 'aruco_locator.py'
        )

        with open(node_path, 'r') as f:
            source = f.read()

        self.assertIn('cv2.imdecode', source)
        self.assertIn('np.frombuffer', source)
        self.assertIn('IMREAD_COLOR', source)

    def test_hardcoded_distance_formula(self):
        """Distance formula (0.081 * 455.74) is hardcoded in aruco_locator.py."""
        node_path = os.path.join(
            os.path.dirname(__file__), '..', 'nodes', 'aruco_locator.py'
        )

        with open(node_path, 'r') as f:
            source = f.read()

        self.assertIn('0.081 * 455.74', source)


class TestPackageConfiguration(unittest.TestCase):
    """Test 8: Package configuration for installation."""

    def test_cmake_install_python(self):
        """CMakeLists.txt has catkin_install_python."""
        cmake_path = os.path.join(
            os.path.dirname(__file__), '..', 'CMakeLists.txt'
        )

        with open(cmake_path, 'r') as f:
            content = f.read()

        self.assertIn('catkin_install_python', content)
        self.assertIn('odom_correction.py', content)
        self.assertIn('aruco_locator.py', content)

    def test_setup_py_scripts(self):
        """setup.py includes both node scripts."""
        setup_path = os.path.join(
            os.path.dirname(__file__), '..', 'setup.py'
        )

        with open(setup_path, 'r') as f:
            content = f.read()

        self.assertIn('odom_correction.py', content)
        self.assertIn('aruco_locator.py', content)


class TestNodesInit(unittest.TestCase):
    """Test 9: nodes/__init__.py exports."""

    def test_nodes_init_exists(self):
        """nodes/__init__.py exists."""
        init_path = os.path.join(
            os.path.dirname(__file__), '..', 'nodes', '__init__.py'
        )
        self.assertTrue(os.path.exists(init_path))


if __name__ == '__main__':
    unittest.main()
