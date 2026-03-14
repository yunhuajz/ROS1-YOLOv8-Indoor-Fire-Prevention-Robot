#!/usr/bin/env python3.8
"""Odometry correction node for FireBot Transbot chassis.

Applies 26.08x scale compensation to position and velocity values,
plus 0.001 m/s velocity deadzone filtering to eliminate jitter.

NAV-04: Scale compensation
NAV-05: Velocity deadzone
"""

# Locked decision constants
ODOM_SCALE = 26.08  # Linear compensation factor
VELOCITY_DEADZONE = 0.001  # m/s threshold for velocity filtering


def apply_deadzone(value: float, threshold: float) -> float:
    """Apply deadzone to a velocity value.

    Args:
        value: The velocity value to filter.
        threshold: The deadzone threshold.

    Returns:
        0.0 if abs(value) < threshold, otherwise the original value.
    """
    if abs(value) < threshold:
        return 0.0
    return value


def apply_corrections(msg, scale: float, deadzone: float) -> None:
    """Apply scale compensation and deadzone to odometry message.

    Modifies the message in-place (ROS message pattern).
    Position (x, y) and velocity (vx, vy) are both scaled.
    Deadzone is applied to both velocity components.
    All other fields (orientation, covariance) pass through unchanged.

    Args:
        msg: The Odometry message to correct.
        scale: The scale factor to apply.
        deadzone: The velocity deadzone threshold.
    """
    # Scale position (x and y) - NAV-04
    msg.pose.pose.position.x *= scale
    msg.pose.pose.position.y *= scale

    # Scale velocity (vx and vy) - NAV-04
    msg.twist.twist.linear.x *= scale
    msg.twist.twist.linear.y *= scale

    # Apply deadzone to BOTH vx and vy - NAV-05
    msg.twist.twist.linear.x = apply_deadzone(msg.twist.twist.linear.x, deadzone)
    msg.twist.twist.linear.y = apply_deadzone(msg.twist.twist.linear.y, deadzone)


class OdometryCorrectionNode:
    """ROS node for odometry correction.

    Subscribes to /odom, applies corrections, publishes to /firebot/odom_corrected.
    """

    def __init__(self):
        """Initialize the odometry correction node."""
        import rospy
        from nav_msgs.msg import Odometry

        rospy.init_node('odom_correction', anonymous=False)

        # Get parameters with defaults
        self.scale = rospy.get_param('~scale', ODOM_SCALE)
        self.deadzone = rospy.get_param('~deadzone', VELOCITY_DEADZONE)

        # Create publisher for corrected odometry
        self.pub = rospy.Publisher(
            '/firebot/odom_corrected',
            Odometry,
            queue_size=10
        )

        # Subscribe to raw odometry
        self.sub = rospy.Subscriber(
            '/odom',
            Odometry,
            self.odom_callback
        )

        rospy.loginfo(
            f"OdometryCorrectionNode initialized with scale={self.scale}, "
            f"deadzone={self.deadzone}"
        )

    def odom_callback(self, msg) -> None:
        """Process incoming odometry message.

        Args:
            msg: The raw Odometry message from /odom.
        """
        # Apply corrections
        apply_corrections(msg, self.scale, self.deadzone)

        # Publish corrected odometry
        self.pub.publish(msg)

    def run(self) -> None:
        """Run the node."""
        import rospy
        rospy.spin()


def main():
    """Main entry point."""
    try:
        node = OdometryCorrectionNode()
        node.run()
    except Exception as e:
        import sys
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
