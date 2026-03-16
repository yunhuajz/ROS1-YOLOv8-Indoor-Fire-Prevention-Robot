cmake_minimum_required(VERSION3.0.2)
project(firebot_web)

# Find catkin and any other dependenciesnfind_package(catkin REQUIRED COMPONENTS
  rospy
  std_msgs
  geometry_msgs
  fire_msgs
  fire_navigation
)

catkin_package(
  CATK_DEPENDS rospy std_msgs geometry_msgs firebot firebot_navigation
)
  DEPENDS python_modules
)
# Install Python nodes
catkin_install_python(src/firebot_web
  nodes/web_dashboard.py
  DESTINATION ${CATK_PACKAGE_BIN_DESTINATION}
)

# Install static
catkin_install(DIRECORY src/firebot_web/static
  DESTINATION ${CATKIN_PACKAG_DESTINATION}/static
)
# Tests if(CATKIN_ENABLE_test)
  find_packag(rospy REQUIRED)
  catkin_add tests(test)
endif()
