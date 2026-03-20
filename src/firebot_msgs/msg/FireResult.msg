# Fire detection result message
# No image data included - bandwidth optimization

std_msgs/Header header  # Standard ROS header (timestamp, frame_id)
bool fire_detected      # True if fire detected in frame
float64 confidence      # Detection confidence 0.0-1.0
geometry_msgs/Point position  # 3D position estimate (x,y,z in meters)
string status           # State: "SEARCHING", "DETECTED", "CONFIRMED", "LOST"
float64 inference_latency  # Inference time in milliseconds (for academic dashboard)
float64 center_x        # Fire center X in image coordinates (pixels)
float64 center_y        # Fire center Y in image coordinates (pixels)
float64 bbox_width      # Bounding box width in pixels
float64 bbox_height     # Bounding box height in pixels
