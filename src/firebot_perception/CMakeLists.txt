cmake_minimum_required(VERSION 3.0.2)
project(firebot_perception)

find_package(catkin REQUIRED)

catkin_package()

catkin_install_python(PROGRAMS nodes/fire_detector.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION}
)
