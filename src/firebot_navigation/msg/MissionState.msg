# MissionState.msg
# Current navigation mission state for monitoring and diagnostics
#
# Published by: mission_manager.py
# Topic: /firebot/mission_status

std_msgs/Header header          # Standard ROS header (timestamp, frame_id)

# Current navigation state
# Valid values: IDLE, VISUAL_TRACKING, BLIND_NAV, SEARCHING, EMERGENCY_STOP
string state

# Navigation progress (0.0 to 1.0 for current navigation task)
# - VISUAL_TRACKING: distance to marker / target distance
# - BLIND_NAV: accumulated_distance / MAX_BLIND_DISTANCE (1.0m)
# - SEARCHING: accumulated_rotation / 360 degrees
float64 progress

# Current target waypoint ID (-1 if no active waypoint)
int32 current_waypoint

# Accumulated blind navigation distance (meters, 0.0 if not in BLIND_NAV)
float64 blind_distance

# Whether marker is currently detected (for diagnostics)
bool marker_visible

# Last known marker distance (meters, -1.0 if never detected)
float64 marker_distance
