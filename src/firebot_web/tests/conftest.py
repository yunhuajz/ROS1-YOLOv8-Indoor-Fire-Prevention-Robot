"""
Shared fixtures for dashboard tests.

Mocks ROS dependencies to allow testing without a running ROS master.
"""

import pytest
import sys
import os
from unittest.mock import MagicMock, Mock

# Add src to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))


@pytest.fixture(scope='session', autouse=True)
def mock_ros_modules():
    """Mock ROS modules before any imports."""
    # Create mock rospy
    mock_rospy = MagicMock()
    mock_rospy.Time.now.return_value.to_sec.return_value = 1000.0
    mock_rospy.Subscriber = MagicMock()
    mock_rospy.init_node = MagicMock()
    mock_rospy.is_shutdown.return_value = True
    mock_rospy.signal_shutdown = MagicMock()
    mock_rospy.loginfo = print
    mock_rospy.logwarn = print
    mock_rospy.logerr = print
    mock_rospy.logwarn_throttle = lambda t, msg: None
    mock_rospy.Rate = MagicMock
    mock_rospy.ROSException = Exception

    # Create mock nav_msgs
    mock_nav_msgs = MagicMock()
    mock_odometry = MagicMock()
    mock_nav_msgs.Odometry = mock_odometry

    # Create mock geometry_msgs
    mock_geometry_msgs = MagicMock()

    # Create mock firebot_msgs
    mock_firebot_msgs = MagicMock()
    mock_fire_result = MagicMock()
    mock_firebot_msgs.FireResult = mock_fire_result

    # Create mock firebot_navigation
    mock_firebot_navigation = MagicMock()
    mock_mission_state = MagicMock()
    mock_firebot_navigation.MissionState = mock_mission_state

    # Install mocks
    sys.modules['rospy'] = mock_rospy
    sys.modules['nav_msgs'] = MagicMock()
    sys.modules['nav_msgs.msg'] = mock_nav_msgs
    sys.modules['geometry_msgs'] = MagicMock()
    sys.modules['geometry_msgs.msg'] = mock_geometry_msgs
    sys.modules['firebot_msgs'] = MagicMock()
    sys.modules['firebot_msgs.msg'] = mock_firebot_msgs
    sys.modules['firebot_navigation'] = MagicMock()
    sys.modules['firebot_navigation.msg'] = mock_firebot_navigation

    return mock_rospy


@pytest.fixture
def mock_flask_client(mock_ros_modules):
    """Create Flask test client with initialized state buffer."""
    # Import after mocking
    from firebot_web.nodes.web_dashboard import app, ThreadSafeStateBuffer

    # Initialize the global STATE_BUFFER
    import firebot_web.nodes.web_dashboard as web_module
    web_module.STATE_BUFFER = ThreadSafeStateBuffer(max_history=10)

    app.config['TESTING'] = True
    app.config['SERVER_NAME'] = 'localhost'

    with app.test_client() as client:
        yield client


@pytest.fixture
def state_buffer(mock_ros_modules):
    """Create fresh ThreadSafeStateBuffer."""
    from firebot_web.nodes.web_dashboard import ThreadSafeStateBuffer
    return ThreadSafeStateBuffer(max_history=10)
