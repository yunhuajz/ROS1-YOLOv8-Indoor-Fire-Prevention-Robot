# FireBot navigation nodes package
"""FireBot navigation nodes package.

This package provides ROS nodes for navigation:
- odom_correction: Scales odometry by 26.08x with 0.001 m/s deadzone
- aruco_locator: ArUco marker detection with monocular distance estimation
"""

# Node exports
from . import odom_correction
from . import aruco_locator

__all__ = ['odom_correction', 'aruco_locator']
