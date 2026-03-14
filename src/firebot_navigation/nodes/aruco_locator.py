#!/usr/bin/env python3.8
"""ArUco marker detection node with monocular distance estimation.

Detects ArUco markers from compressed camera images and estimates
distance using the pinhole camera model with hardcoded parameters.

Publishes MarkerDetection messages for each detected marker.
"""

import numpy as np
import cv2
import rospy
from sensor_msgs.msg import CompressedImage
from firebot_navigation.msg import MarkerDetection


class ArucoLocatorNode:
    """ROS node for ArUco marker detection and distance estimation."""

    # Constants - LOCKED VALUES per system architecture
    ARUCO_DICT = cv2.aruco.DICT_4X4_50
    MARKER_SIZE = 0.081  # meters
    FX = 455.74  # focal length in pixels

    def __init__(self):
        """Initialize the ArUco locator node."""
        rospy.init_node('aruco_locator', anonymous=True)

        # Initialize ArUco detector with modern OpenCV 4.7+ API
        self.aruco_dict = cv2.aruco.getPredefinedDictionary(self.ARUCO_DICT)
        self.aruco_params = cv2.aruco.DetectorParameters()
        self.aruco_params.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
        self.aruco_detector = cv2.aruco.ArucoDetector(self.aruco_dict, self.aruco_params)

        # Publisher for marker detections
        self.detection_pub = rospy.Publisher(
            '/firebot/marker_detection',
            MarkerDetection,
            queue_size=10
        )

        # Subscriber for compressed camera images
        self.image_sub = rospy.Subscriber(
            '/usb_cam/image_raw/compressed',
            CompressedImage,
            self.image_callback
        )

        rospy.loginfo("ArUco locator node initialized")
        rospy.loginfo("Subscribing to: /usb_cam/image_raw/compressed")
        rospy.loginfo("Publishing to: /firebot/marker_detection")

    def calculate_distance(self, corner):
        """Calculate distance from camera to marker using hardcoded formula.

        Args:
            corner: Array of 4 corner points (shape: (4, 2))

        Returns:
            float: Estimated distance in meters
        """
        # Calculate perceived width in pixels (horizontal edge)
        width_pixels = np.linalg.norm(corner[0] - corner[1])

        # HARD CODED formula as per system requirements: (0.081 * 455.74) / pixel_width
        distance = (0.081 * 455.74) / width_pixels

        return distance

    def calculate_center(self, corner):
        """Calculate center x coordinate of marker in pixel space.

        Args:
            corner: Array of 4 corner points (shape: (4, 2))

        Returns:
            float: Center x coordinate (0-640 for typical USB camera)
        """
        # Average of all corner x coordinates
        center_x = np.mean(corner[:, 0])
        return center_x

    def image_callback(self, msg):
        """Process compressed image and detect ArUco markers.

        Args:
            msg: CompressedImage message
        """
        try:
            # Decode compressed image using REQUIRED method
            np_arr = np.frombuffer(msg.data, np.uint8)
            cv_image = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

            if cv_image is None:
                rospy.logwarn("Failed to decode compressed image")
                return

            # Detect markers using modern ArucoDetector API
            corners, ids, _ = self.aruco_detector.detectMarkers(cv_image)

            # If no markers detected, ids will be None
            if ids is None:
                return

            # Process each detected marker
            for i, marker_id in enumerate(ids):
                corner = corners[i][0]  # Shape: (4, 2)

                # Calculate distance and center
                distance = self.calculate_distance(corner)
                center_x = self.calculate_center(corner)

                # Create and publish detection message
                detection = MarkerDetection()
                detection.header = msg.header
                detection.header.frame_id = "camera"
                detection.marker_id = int(marker_id[0])
                detection.distance = distance
                detection.center_x = center_x

                self.detection_pub.publish(detection)

                rospy.logdebug(
                    f"Detected marker {detection.marker_id}: "
                    f"distance={distance:.3f}m, center_x={center_x:.1f}px"
                )

        except Exception as e:
            rospy.logerr(f"Error processing image: {e}")

    def run(self):
        """Run the node."""
        rospy.spin()


def main():
    """Main entry point."""
    try:
        node = ArucoLocatorNode()
        node.run()
    except rospy.ROSInterruptException:
        pass


if __name__ == '__main__':
    main()
