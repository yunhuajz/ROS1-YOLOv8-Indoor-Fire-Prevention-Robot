#!/usr/bin/env python3.8
"""
FireBot Academic Report Generator - Standalone report generation script.

Generates Markdown reports with embedded JSON data blocks for academic analysis.
Provides statistical calculations including percentiles, drift rates, and mission summaries.

WEB-05: Academic report generator with machine-parseable JSON output
"""

import os
import sys
import json
import math
import statistics
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, asdict
from pathlib import Path


# =============================================================================
# Data Classes
# =============================================================================

@dataclass
class LatencyData:
    """Latency measurement data."""
    latencies_ms: List[float]
    timestamp: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            'latencies': self.latencies_ms,
            'count': len(self.latencies_ms),
            'timestamp': self.timestamp
        }


@dataclass
class DriftData:
    """Odometry drift measurement data."""
    positions: List[Tuple[float, float, float]]  # (x, y, timestamp)
    reference_positions: Optional[List[Tuple[float, float, float]]] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            'positions': self.positions,
            'position_count': len(self.positions),
            'has_reference': self.reference_positions is not None
        }


@dataclass
class MissionData:
    """Mission execution data."""
    state: str = "IDLE"
    progress: float = 0.0
    duration_seconds: float = 0.0
    waypoints_visited: int = 0
    total_waypoints: int = 0
    blind_distance_accumulated: float = 0.0
    searching_rotations: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class FireDetectionData:
    """Fire detection summary data."""
    total_detections: int = 0
    confirmed_fires: int = 0
    false_positives: int = 0
    avg_confidence: float = 0.0
    detection_events: List[Dict[str, Any]] = None

    def __post_init__(self):
        if self.detection_events is None:
            self.detection_events = []

    def to_dict(self) -> Dict[str, Any]:
        return {
            'total_detections': self.total_detections,
            'confirmed_fires': self.confirmed_fires,
            'false_positives': self.false_positives,
            'avg_confidence': self.avg_confidence,
            'detection_count': len(self.detection_events)
        }


# =============================================================================
# Statistical Functions
# =============================================================================

def calculate_percentiles(data: List[float], percentiles: List[float] = None) -> Dict[str, float]:
    """
    Calculate percentile statistics for a dataset.

    Args:
        data: List of numeric values
        percentiles: List of percentile values (0-100), default [50, 99]

    Returns:
        Dictionary with percentile values and basic statistics

    Example:
        >>> calculate_percentiles([1, 2, 3, 4, 5], [50, 90])
        {'p50': 3.0, 'p90': 5.0, 'mean': 3.0, 'min': 1.0, 'max': 5.0, 'std': 1.41}
    """
    if not data:
        return {'mean': 0.0, 'min': 0.0, 'max': 0.0, 'std': 0.0, 'count': 0}

    if percentiles is None:
        percentiles = [50, 99]

    sorted_data = sorted(data)
    n = len(sorted_data)

    result = {
        'mean': statistics.mean(data),
        'min': min(data),
        'max': max(data),
        'std': statistics.stdev(data) if n > 1 else 0.0,
        'count': n
    }

    for p in percentiles:
        # Use linear interpolation for percentile calculation
        idx = (p / 100.0) * (n - 1)
        lower = int(math.floor(idx))
        upper = int(math.ceil(idx))

        if lower == upper:
            value = sorted_data[lower]
        else:
            # Linear interpolation
            fraction = idx - lower
            value = sorted_data[lower] + fraction * (sorted_data[upper] - sorted_data[lower])

        result[f'p{int(p)}'] = value

    return result


def calculate_drift_rate(positions: List[Tuple[float, float, float]],
                        reference_positions: Optional[List[Tuple[float, float, float]]] = None) -> Dict[str, float]:
    """
    Calculate odometry drift rate from position data.

    Analyzes the difference between estimated positions and reference positions
    (e.g., from ArUco markers) to compute drift rate in meters.

    Args:
        positions: List of (x, y, timestamp) tuples from odometry
        reference_positions: Optional list of (x, y, timestamp) reference positions

    Returns:
        Dictionary with drift analysis metrics

    Example:
        >>> positions = [(0, 0, 0), (1, 0, 1), (2, 0, 2)]
        >>> reference = [(0, 0, 0), (1.1, 0.05, 1), (2.2, 0.1, 2)]
        >>> calculate_drift_rate(positions, reference)
        {'drift_rate_m': 0.111, 'total_distance': 2.0, 'max_drift': 0.224}
    """
    if len(positions) < 2:
        return {
            'drift_rate_m': 0.0,
            'total_distance': 0.0,
            'max_drift': 0.0,
            'avg_drift': 0.0,
            'position_count': len(positions)
        }

    # Calculate total distance traveled
    total_distance = 0.0
    for i in range(1, len(positions)):
        dx = positions[i][0] - positions[i-1][0]
        dy = positions[i][1] - positions[i-1][1]
        total_distance += math.sqrt(dx*dx + dy*dy)

    drift_analysis = {
        'total_distance': total_distance,
        'position_count': len(positions)
    }

    if reference_positions and len(reference_positions) == len(positions):
        # Calculate drift at each point
        drifts = []
        for i in range(len(positions)):
            dx = positions[i][0] - reference_positions[i][0]
            dy = positions[i][1] - reference_positions[i][1]
            drift = math.sqrt(dx*dx + dy*dy)
            drifts.append(drift)

        if drifts:
            drift_analysis['max_drift'] = max(drifts)
            drift_analysis['avg_drift'] = statistics.mean(drifts)
            # Drift rate: average drift per meter traveled
            drift_analysis['drift_rate_m'] = drift_analysis['avg_drift'] / total_distance if total_distance > 0 else 0.0
        else:
            drift_analysis['max_drift'] = 0.0
            drift_analysis['avg_drift'] = 0.0
            drift_analysis['drift_rate_m'] = 0.0
    else:
        # No reference data - use position variance as drift indicator
        x_vals = [p[0] for p in positions]
        y_vals = [p[1] for p in positions]

        if len(x_vals) > 1:
            x_variance = statistics.variance(x_vals) if len(x_vals) > 1 else 0.0
            y_variance = statistics.variance(y_vals) if len(y_vals) > 1 else 0.0
            drift_analysis['position_variance'] = math.sqrt(x_variance + y_variance)
            drift_analysis['drift_rate_m'] = drift_analysis['position_variance'] / total_distance if total_distance > 0 else 0.0
        else:
            drift_analysis['position_variance'] = 0.0
            drift_analysis['drift_rate_m'] = 0.0

        drift_analysis['max_drift'] = 0.0
        drift_analysis['avg_drift'] = 0.0

    return drift_analysis


def calculate_patrol_stats(waypoints_visited: int, total_waypoints: int,
                          duration_seconds: float, searching_events: int = 0) -> Dict[str, Any]:
    """
    Calculate patrol completion statistics.

    Args:
        waypoints_visited: Number of waypoints successfully visited
        total_waypoints: Total number of waypoints in mission
        duration_seconds: Total mission duration
        searching_events: Number of searching recovery events

    Returns:
        Dictionary with patrol statistics
    """
    completion_rate = waypoints_visited / total_waypoints if total_waypoints > 0 else 0.0

    return {
        'waypoints_visited': waypoints_visited,
        'total_waypoints': total_waypoints,
        'completion_rate': completion_rate,
        'duration_seconds': duration_seconds,
        'duration_minutes': duration_seconds / 60.0,
        'avg_time_per_waypoint': duration_seconds / waypoints_visited if waypoints_visited > 0 else 0.0,
        'searching_events': searching_events
    }


# =============================================================================
# Report Generator
# =============================================================================

class AcademicReportGenerator:
    """
    Generates academic reports in Markdown format with embedded JSON data blocks.

    Provides machine-parseable JSON data embedded within human-readable Markdown,
    suitable for academic thesis toolchains and automated analysis.

    Report sections:
    - Latency Analysis (inference latency histogram)
    - Drift Analysis (odometry accuracy)
    - Patrol Completion (mission statistics)
    - Fire Detection Summary (detection events)
    """

    def __init__(self, output_dir: str = "reports"):
        """
        Initialize the report generator.

        Args:
            output_dir: Directory to save generated reports
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Data collectors
        self.latency_data = LatencyData(latencies_ms=[])
        self.drift_data = DriftData(positions=[])
        self.mission_data = MissionData()
        self.fire_data = FireDetectionData()

        # Generation timestamp
        self.generated_at = datetime.now().isoformat()

    def add_latency_measurement(self, latency_ms: float):
        """Add an inference latency measurement."""
        self.latency_data.latencies_ms.append(latency_ms)

    def add_position(self, x: float, y: float, timestamp: float):
        """Add an odometry position sample."""
        self.drift_data.positions.append((x, y, timestamp))

    def add_reference_position(self, x: float, y: float, timestamp: float):
        """Add a reference position (e.g., from ArUco marker)."""
        if self.drift_data.reference_positions is None:
            self.drift_data.reference_positions = []
        self.drift_data.reference_positions.append((x, y, timestamp))

    def set_mission_data(self, mission_data: MissionData):
        """Set mission execution data."""
        self.mission_data = mission_data

    def set_fire_detection_data(self, fire_data: FireDetectionData):
        """Set fire detection summary data."""
        self.fire_data = fire_data

    def _generate_latency_section(self) -> str:
        """Generate the latency analysis section."""
        if not self.latency_data.latencies_ms:
            json_data = {
                'latencies': [],
                'mean': 0.0,
                'p50': 0.0,
                'p99': 0.0,
                'min': 0.0,
                'max': 0.0,
                'std': 0.0,
                'count': 0
            }
        else:
            stats = calculate_percentiles(self.latency_data.latencies_ms, [50, 90, 95, 99])
            json_data = {
                'latencies': self.latency_data.latencies_ms[-100:],  # Last 100 samples
                'mean': stats['mean'],
                'p50': stats.get('p50', 0.0),
                'p90': stats.get('p90', 0.0),
                'p95': stats.get('p95', 0.0),
                'p99': stats.get('p99', 0.0),
                'min': stats['min'],
                'max': stats['max'],
                'std': stats['std'],
                'count': stats['count']
            }

        section = "## Latency Analysis\n\n"
        section += "Inference latency measurements from YOLOv8 fire detection.\n\n"
        section += "```json\n"
        section += json.dumps(json_data, indent=2)
        section += "\n```\n\n"

        return section

    def _generate_drift_section(self) -> str:
        """Generate the drift analysis section."""
        drift_stats = calculate_drift_rate(
            self.drift_data.positions,
            self.drift_data.reference_positions
        )

        json_data = {
            'drift_rate_m_per_m': round(drift_stats['drift_rate_m'], 6),
            'total_distance_m': round(drift_stats['total_distance'], 3),
            'max_drift_m': round(drift_stats.get('max_drift', 0.0), 3),
            'avg_drift_m': round(drift_stats.get('avg_drift', 0.0), 3),
            'position_samples': drift_stats['position_count'],
            'has_reference_data': self.drift_data.reference_positions is not None
        }

        section = "## Drift Analysis\n\n"
        section += "Odometry accuracy analysis comparing estimated vs. reference positions.\n\n"
        section += "```json\n"
        section += json.dumps(json_data, indent=2)
        section += "\n```\n\n"

        return section

    def _generate_patrol_section(self) -> str:
        """Generate the patrol completion section."""
        patrol_stats = calculate_patrol_stats(
            self.mission_data.waypoints_visited,
            self.mission_data.total_waypoints,
            self.mission_data.duration_seconds,
            self.mission_data.searching_rotations
        )

        json_data = {
            'waypoints_visited': patrol_stats['waypoints_visited'],
            'total_waypoints': patrol_stats['total_waypoints'],
            'completion_rate': round(patrol_stats['completion_rate'], 3),
            'duration_seconds': round(patrol_stats['duration_seconds'], 2),
            'duration_minutes': round(patrol_stats['duration_minutes'], 2),
            'avg_time_per_waypoint_seconds': round(patrol_stats['avg_time_per_waypoint'], 2),
            'searching_recovery_events': patrol_stats['searching_events'],
            'final_state': self.mission_data.state
        }

        section = "## Patrol Completion\n\n"
        section += "Mission execution statistics for patrol route completion.\n\n"
        section += "```json\n"
        section += json.dumps(json_data, indent=2)
        section += "\n```\n\n"

        return section

    def _generate_fire_section(self) -> str:
        """Generate the fire detection summary section."""
        json_data = {
            'total_detections': self.fire_data.total_detections,
            'confirmed_fires': self.fire_data.confirmed_fires,
            'false_positives': self.fire_data.false_positives,
            'avg_confidence': round(self.fire_data.avg_confidence, 3),
            'detection_events': self.fire_data.detection_events[-20:]  # Last 20 events
        }

        section = "## Fire Detection Summary\n\n"
        section += "Fire detection events and confidence analysis.\n\n"
        section += "```json\n"
        section += json.dumps(json_data, indent=2)
        section += "\n```\n\n"

        return section

    def generate(self, mission_id: str = "") -> str:
        """
        Generate the complete Markdown report.

        Args:
            mission_id: Optional mission identifier

        Returns:
            Complete Markdown report as string
        """
        self.generated_at = datetime.now().isoformat()

        # Build report
        report = "# FireBot Mission Report\n\n"
        report += f"**Generated:** {self.generated_at}\n\n"
        if mission_id:
            report += f"**Mission ID:** {mission_id}\n\n"

        # Add all sections
        report += self._generate_latency_section()
        report += self._generate_drift_section()
        report += self._generate_patrol_section()
        report += self._generate_fire_section()

        # Add footer
        report += "---\n\n"
        report += "*Generated by FireBot Academic Report Generator*\n"

        return report

    def save(self, mission_id: str = "") -> str:
        """
        Generate and save the report to file.

        Args:
            mission_id: Optional mission identifier

        Returns:
            Path to the saved report file
        """
        report = self.generate(mission_id)

        # Generate timestamped filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        if mission_id:
            filename = f"firebot_report_{mission_id}_{timestamp}.md"
        else:
            filename = f"firebot_report_{timestamp}.md"

        filepath = self.output_dir / filename

        with open(filepath, 'w') as f:
            f.write(report)

        return str(filepath)


# =============================================================================
# CLI Interface
# =============================================================================

def create_sample_report():
    """Create a sample report with test data for demonstration."""
    generator = AcademicReportGenerator(output_dir="reports")

    # Sample latency data (simulating YOLOv8 inference times)
    sample_latencies = [12.5, 14.2, 13.8, 15.1, 12.9, 14.5, 13.2, 16.0, 14.8, 13.5,
                       15.3, 14.1, 13.7, 15.8, 14.2, 13.9, 15.5, 14.6, 13.3, 14.9]
    for lat in sample_latencies:
        generator.add_latency_measurement(lat)

    # Sample position data (simulating odometry trajectory)
    for i in range(20):
        generator.add_position(x=i * 0.5, y=math.sin(i * 0.3) * 0.2, timestamp=i * 0.1)

    # Sample reference positions (simulating ArUco corrections)
    for i in range(20):
        generator.add_reference_position(
            x=i * 0.5 + 0.02,  # Slight offset
            y=math.sin(i * 0.3) * 0.2 + 0.01,
            timestamp=i * 0.1
        )

    # Set mission data
    generator.set_mission_data(MissionData(
        state="COMPLETED",
        progress=1.0,
        duration_seconds=145.3,
        waypoints_visited=4,
        total_waypoints=4,
        blind_distance_accumulated=2.3,
        searching_rotations=1
    ))

    # Set fire detection data
    generator.set_fire_detection_data(FireDetectionData(
        total_detections=5,
        confirmed_fires=1,
        false_positives=0,
        avg_confidence=0.78,
        detection_events=[
            {'timestamp': 45.2, 'confidence': 0.85, 'status': 'CONFIRMED'},
            {'timestamp': 67.3, 'confidence': 0.62, 'status': 'DETECTED'},
            {'timestamp': 68.1, 'confidence': 0.71, 'status': 'DETECTED'}
        ]
    ))

    return generator.save(mission_id="sample")


def main():
    """Main entry point for CLI usage."""
    import argparse

    parser = argparse.ArgumentParser(
        description='Generate FireBot academic mission reports'
    )
    parser.add_argument(
        '--sample', action='store_true',
        help='Generate a sample report with test data'
    )
    parser.add_argument(
        '--output-dir', default='reports',
        help='Output directory for reports (default: reports)'
    )
    parser.add_argument(
        '--mission-id', default='',
        help='Optional mission identifier'
    )

    args = parser.parse_args()

    if args.sample:
        filepath = create_sample_report()
        print(f"Sample report generated: {filepath}")
        return 0

    # Default: create empty report
    generator = AcademicReportGenerator(output_dir=args.output_dir)
    filepath = generator.save(mission_id=args.mission_id)
    print(f"Report generated: {filepath}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
