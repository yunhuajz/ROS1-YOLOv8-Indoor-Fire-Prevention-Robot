# ArUco marker detection result
# Published when markers are detected in camera frame

std_msgs/Header header  # Standard ROS header (timestamp, frame_id)
int32 marker_id         # ArUco marker ID (0-49 for DICT_4X4_50)
float64 distance        # Estimated distance from camera to marker (meters)
float64 center_x        # Horizontal pixel coordinate of marker center (0-640)
