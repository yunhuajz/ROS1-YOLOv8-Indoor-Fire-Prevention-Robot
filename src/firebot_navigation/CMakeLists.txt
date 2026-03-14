cmake_minimum_required(VERSION 3.0.2)
project(firebot_navigation)

find_package(catkin REQUIRED COMPONENTS
  rospy
  nav_msgs
  geometry_msgs
  sensor_msgs
  std_msgs
  message_generation
)

catkin_python_setup()

add_message_files(
  FILES
    MarkerDetection.msg
    MissionState.msg
)

generate_messages(
  DEPENDENCIES
    std_msgs
)

catkin_package(
  CATKIN_DEPENDS rospy nav_msgs geometry_msgs sensor_msgs std_msgs message_runtime
)

# Install Python nodes
catkin_install_python(
  PROGRAMS
    nodes/odom_correction.py
    nodes/aruco_locator.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION}
)

# Install test files
if(CATKIN_ENABLE_TESTING)
  catkin_add_nosetests(tests)
endif()
