cmake_minimum_required(VERSION 3.0.2)
project(firebot_web)

# Find catkin and dependencies
find_package(catkin REQUIRED COMPONENTS
  rospy
  std_msgs
  geometry_msgs
  nav_msgs
  firebot_msgs
  firebot_navigation
)

catkin_package(
  CATKIN_DEPENDS
    rospy
    std_msgs
    geometry_msgs
    nav_msgs
    firebot_msgs
    firebot_navigation
)

# Install Python nodes
catkin_install_python(
  PROGRAMS
    nodes/web_dashboard.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION}
)

# Install static files
install(DIRECTORY static/
  DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION}/static
)

# Tests
if(CATKIN_ENABLE_TESTING)
  find_package(rospy REQUIRED)
  catkin_add_nosetests(tests)
endif()
