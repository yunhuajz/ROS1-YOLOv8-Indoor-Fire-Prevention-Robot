#!/usr/bin/env python3.8
"""
FireBot Report Generator Node - ROS node for automated report generation.

Subscribes to mission status and triggers report generation on:
- Mission completion
- Manual service call (/firebot/generate_report)
- ROS shutdown (final report)

Publishes report paths to /firebot/report_generated topic.

WEB-05: Academic report generator ROS node
"""

import os
import sys
import threading
from typing import Dict, Any, Optional
from dataclasses import dataclass
from pathlib import Path

import rospy
from std_msgs.msg import String, Bool

# Import firebot message types
try:
    from firebot_navigation.msg import MissionState
except ImportError:
    rospy.logwarn("MissionState message not available")
    MissionState = None

try:
    from firebot_msgs.msg import FireResult
except ImportError:
    rospy.logwarn("FireResult message not available")
    FireResult = None

try:
    from nav_msgs.msg import Odometry
except ImportError:
    rospy.logwarn("Odometry message not available")
    Odometry = None

# Import report generator
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))
try:
    from generate_report import (
        AcademicReportGenerator,
        MissionData,
        FireDetectionData
    )
except ImportError:
    rospy.logerr("Failed to import generate_report module")
    raise


# =============================================================================
# Data Classes
# =============================================================================

@dataclass
class ReportState:
    """Current report generation state."""
    mission_active: bool = False
    mission_id: str = ""
    start_time: float = 0.0
    waypoints_visited: int = 0
    total_waypoints: int = 0
    searching_events: int = 0
    total_detections: int = 0
    confirmed_fires: int = 0


# =============================================================================
# Report Generator Node
# =============================================================================

class ReportGeneratorNode:
    """
    ROS node for automated academic report generation.

    Subscribes to:
    - /firebot/mission_status (MissionState) - Mission state updates
    - /firebot/detection_result (FireResult) - Fire detection events
    - /firebot/odom_corrected (Odometry) - Position updates for drift analysis

    Services:
    - /firebot/generate_report (trigger_report) - Manual report generation

    Publishes:
    - /firebot/report_generated (String) - Path to generated report
    """

    def __init__(self, output_dir: str = "reports"):
        """
        Initialize the report generator node.

        Args:
            output_dir: Directory to save generated reports
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Report generator instance
        self.generator = AcademicReportGenerator(output_dir=str(self.output_dir))

        # State tracking
        self.state = ReportState()
        self._lock = threading.Lock()

        # Mission state tracking
        self.current_mission_state: Optional[str] = None
        self.mission_start_time: float = 0.0

        # Publishers
        self.report_pub = None

        rospy.loginfo("ReportGeneratorNode initialized")

    def _mission_callback(self, msg):
        """
        Handle mission state updates.

        Triggers report generation when mission ends (state transitions to IDLE from active).
        """
        try:
            with self._lock:
                previous_state = self.current_mission_state
                self.current_mission_state = msg.state

                # Detect mission start
                if previous_state == "IDLE" and msg.state != "IDLE":
                    self.state.mission_active = True
                    self.mission_start_time = rospy.Time.now().to_sec()
                    self.state.start_time = self.mission_start_time
                    rospy.loginfo(f"Mission started: {msg.state}")

                    # Reset generator for new mission
                    self.generator = AcademicReportGenerator(output_dir=str(self.output_dir))
                    self.state.waypoints_visited = 0
                    self.state.total_waypoints = 0
                    self.state.searching_events = 0
                    self.state.total_detections = 0
                    self.state.confirmed_fires = 0

                # Track waypoints (approximate from current_waypoint field)
                if hasattr(msg, 'current_waypoint') and msg.current_waypoint >= 0:
                    self.state.waypoints_visited = max(self.state.waypoints_visited, msg.current_waypoint + 1)

                # Track searching events
                if msg.state == "SEARCHING" and previous_state != "SEARCHING":
                    self.state.searching_events += 1

                # Detect mission end
                if previous_state is not None and previous_state != "IDLE" and msg.state == "IDLE":
                    self._generate_mission_report()
                    self.state.mission_active = False

                # Update mission data in generator
                duration = rospy.Time.now().to_sec() - self.mission_start_time if self.state.mission_active else 0.0
                self.generator.set_mission_data(MissionData(
                    state=msg.state,
                    progress=msg.progress if hasattr(msg, 'progress') else 0.0,
                    duration_seconds=duration,
                    waypoints_visited=self.state.waypoints_visited,
                    total_waypoints=self.state.total_waypoints,
                    blind_distance_accumulated=msg.blind_distance if hasattr(msg, 'blind_distance') else 0.0,
                    searching_rotations=self.state.searching_events
                ))

        except Exception as e:
            rospy.logwarn(f"Mission callback error: {e}")

    def _fire_callback(self, msg):
        """Handle fire detection updates."""
        try:
            with self._lock:
                if msg.fire_detected:
                    self.state.total_detections += 1
                    if msg.status == "CONFIRMED":
                        self.state.confirmed_fires += 1

                    # Add latency measurement
                    self.generator.add_latency_measurement(msg.inference_latency)

                    # Update fire detection data
                    self.generator.set_fire_detection_data(FireDetectionData(
                        total_detections=self.state.total_detections,
                        confirmed_fires=self.state.confirmed_fires,
                        false_positives=0,  # Calculated at end
                        avg_confidence=msg.confidence,
                        detection_events=[
                            {
                                'timestamp': rospy.Time.now().to_sec() - self.mission_start_time if self.state.mission_active else 0.0,
                                'confidence': msg.confidence,
                                'status': msg.status,
                                'position': {
                                    'x': msg.position.x,
                                    'y': msg.position.y
                                } if hasattr(msg, 'position') else {}
                            }
                        ]
                    ))

        except Exception as e:
            rospy.logwarn(f"Fire callback error: {e}")

    def _odom_callback(self, msg):
        """Handle odometry updates for drift analysis."""
        try:
            if self.state.mission_active:
                x = msg.pose.pose.position.x
                y = msg.pose.pose.position.y
                timestamp = msg.header.stamp.to_sec()
                self.generator.add_position(x, y, timestamp)
        except Exception as e:
            rospy.logwarn(f"Odometry callback error: {e}")

    def _generate_mission_report(self):
        """Generate and publish report for completed mission."""
        try:
            rospy.loginfo("Generating mission report...")

            # Generate report
            report_path = self.generator.save(mission_id=self._generate_mission_id())

            # Publish report path
            if self.report_pub:
                self.report_pub.publish(String(data=report_path))

            rospy.loginfo(f"Report generated: {report_path}")

        except Exception as e:
            rospy.logerr(f"Failed to generate report: {e}")

    def _generate_mission_id(self) -> str:
        """Generate a unique mission ID."""
        from datetime import datetime
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"mission_{timestamp}"

    def generate_report_service(self, req=None):
        """
        Service handler for manual report generation.

        Can be triggered via rosservice call /firebot/generate_report
        """
        try:
            rospy.loginfo("Manual report generation requested")
            report_path = self.generator.save(mission_id=self._generate_mission_id())

            if self.report_pub:
                self.report_pub.publish(String(data=report_path))

            rospy.loginfo(f"Manual report generated: {report_path}")
            return {'success': True, 'report_path': report_path}

        except Exception as e:
            rospy.logerr(f"Failed to generate manual report: {e}")
            return {'success': False, 'error': str(e)}

    def run(self):
        """Run the ROS node."""
        rospy.init_node('report_generator', anonymous=True)

        # Create publishers
        self.report_pub = rospy.Publisher(
            '/firebot/report_generated',
            String,
            queue_size=10
        )

        # Create subscribers
        if MissionState is not None:
            rospy.Subscriber(
                '/firebot/mission_status',
                MissionState,
                self._mission_callback
            )
            rospy.loginfo("Subscribed to /firebot/mission_status")
        else:
            rospy.logwarn("MissionState not available, mission status tracking disabled")

        if FireResult is not None:
            rospy.Subscriber(
                '/firebot/detection_result',
                FireResult,
                self._fire_callback
            )
            rospy.loginfo("Subscribed to /firebot/detection_result")
        else:
            rospy.logwarn("FireResult not available, fire detection tracking disabled")

        if Odometry is not None:
            rospy.Subscriber(
                '/firebot/odom_corrected',
                Odometry,
                self._odom_callback
            )
            rospy.loginfo("Subscribed to /firebot/odom_corrected")
        else:
            rospy.logwarn("Odometry not available, drift tracking disabled")

        # Create service (if supported)
        try:
            from std_srvs.srv import Trigger
            rospy.Service('/firebot/generate_report', Trigger, self._handle_trigger_service)
            rospy.loginfo("Service /firebot/generate_report available")
        except ImportError:
            rospy.logwarn("std_srvs.srv.Trigger not available, manual service disabled")

        rospy.loginfo("ReportGeneratorNode running")

        # Keep node alive
        rospy.spin()

    def _handle_trigger_service(self, req):
        """Handle Trigger service requests."""
        result = self.generate_report_service()
        from std_srvs.srv import TriggerResponse
        return TriggerResponse(
            success=result.get('success', False),
            message=result.get('report_path', result.get('error', 'Unknown'))
        )

    def shutdown(self):
        """Generate final report on shutdown if mission was active."""
        if self.state.mission_active:
            rospy.loginfo("Generating final report before shutdown...")
            self._generate_mission_report()


# =============================================================================
# Main Entry Point
# =============================================================================

def main():
    """Main entry point."""
    node = ReportGeneratorNode(output_dir="reports")

    # Register shutdown handler
    import signal
    def signal_handler(signum, frame):
        rospy.loginfo("Shutdown signal received")
        node.shutdown()
        rospy.signal_shutdown("Report generator shutdown")
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    try:
        node.run()
    except rospy.ROSInterruptException:
        pass
    except Exception as e:
        rospy.logerr(f"Report generator error: {e}")
        raise


if __name__ == '__main__':
    main()
