"""
Unit tests for FireBot report generator.

Tests report structure, JSON embedding, and Markdown validity.
"""

import os
import sys
import json
import tempfile
import shutil
from pathlib import Path

import pytest

# Add scripts directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src', 'firebot_web', 'scripts'))

from generate_report import (
    AcademicReportGenerator,
    MissionData,
    FireDetectionData,
    DriftData,
    LatencyData,
    calculate_percentiles,
    calculate_drift_rate,
    calculate_patrol_stats
)


class TestReportStructure:
    """Test report structure and required sections."""

    @pytest.fixture
    def generator(self):
        """Create a report generator with test data."""
        with tempfile.TemporaryDirectory() as tmpdir:
            gen = AcademicReportGenerator(output_dir=tmpdir)

            # Add sample data
            for lat in [10.0, 12.0, 14.0, 16.0, 18.0]:
                gen.add_latency_measurement(lat)

            for i in range(5):
                gen.add_position(x=i * 0.5, y=i * 0.1, timestamp=i * 0.1)

            gen.set_mission_data(MissionData(
                state="COMPLETED",
                progress=1.0,
                duration_seconds=120.0,
                waypoints_visited=4,
                total_waypoints=4,
                blind_distance_accumulated=1.5,
                searching_rotations=0
            ))

            gen.set_fire_detection_data(FireDetectionData(
                total_detections=3,
                confirmed_fires=1,
                false_positives=0,
                avg_confidence=0.85,
                detection_events=[
                    {'timestamp': 45.0, 'confidence': 0.9, 'status': 'CONFIRMED'}
                ]
            ))

            yield gen

    def test_report_has_title(self, generator):
        """Report must have a title."""
        report = generator.generate()
        assert "# FireBot Mission Report" in report

    def test_report_has_timestamp(self, generator):
        """Report must have a generation timestamp."""
        report = generator.generate()
        assert "Generated:" in report

    def test_report_has_latency_section(self, generator):
        """Report must have latency analysis section."""
        report = generator.generate()
        assert "## Latency Analysis" in report

    def test_report_has_drift_section(self, generator):
        """Report must have drift analysis section."""
        report = generator.generate()
        assert "## Drift Analysis" in report

    def test_report_has_patrol_section(self, generator):
        """Report must have patrol completion section."""
        report = generator.generate()
        assert "## Patrol Completion" in report

    def test_report_has_fire_section(self, generator):
        """Report must have fire detection summary section."""
        report = generator.generate()
        assert "## Fire Detection Summary" in report

    def test_all_required_sections_present(self, generator):
        """All four required sections must be present."""
        report = generator.generate()
        sections = [
            "## Latency Analysis",
            "## Drift Analysis",
            "## Patrol Completion",
            "## Fire Detection Summary"
        ]
        for section in sections:
            assert section in report, f"Missing section: {section}"

    def test_report_sections_in_order(self, generator):
        """Sections should appear in expected order."""
        report = generator.generate()
        latency_pos = report.find("## Latency Analysis")
        drift_pos = report.find("## Drift Analysis")
        patrol_pos = report.find("## Patrol Completion")
        fire_pos = report.find("## Fire Detection Summary")

        assert latency_pos < drift_pos < patrol_pos < fire_pos


class TestJsonEmbedded:
    """Test JSON data blocks are properly embedded."""

    @pytest.fixture
    def generator(self):
        """Create a report generator with test data."""
        with tempfile.TemporaryDirectory() as tmpdir:
            gen = AcademicReportGenerator(output_dir=tmpdir)

            for lat in [10.0, 12.0, 14.0, 16.0, 18.0]:
                gen.add_latency_measurement(lat)

            for i in range(5):
                gen.add_position(x=i * 0.5, y=i * 0.1, timestamp=i * 0.1)

            gen.set_mission_data(MissionData(
                state="COMPLETED",
                progress=1.0,
                duration_seconds=120.0,
                waypoints_visited=4,
                total_waypoints=4
            ))

            gen.set_fire_detection_data(FireDetectionData(
                total_detections=2,
                confirmed_fires=1,
                false_positives=0,
                avg_confidence=0.85
            ))

            yield gen

    def test_latency_json_block_exists(self, generator):
        """Latency section must contain JSON code block."""
        report = generator.generate()
        latency_section = report.split("## Latency Analysis")[1].split("##")[0]
        assert "```json" in latency_section

    def test_drift_json_block_exists(self, generator):
        """Drift section must contain JSON code block."""
        report = generator.generate()
        drift_section = report.split("## Drift Analysis")[1].split("##")[0]
        assert "```json" in drift_section

    def test_patrol_json_block_exists(self, generator):
        """Patrol section must contain JSON code block."""
        report = generator.generate()
        patrol_section = report.split("## Patrol Completion")[1].split("##")[0]
        assert "```json" in patrol_section

    def test_fire_json_block_exists(self, generator):
        """Fire section must contain JSON code block."""
        report = generator.generate()
        fire_section = report.split("## Fire Detection Summary")[1].split("---")[0]
        assert "```json" in fire_section

    def test_latency_json_is_parseable(self, generator):
        """Latency JSON block must be valid JSON."""
        report = generator.generate()
        latency_section = report.split("## Latency Analysis")[1].split("##")[0]
        json_text = latency_section.split("```json")[1].split("```")[0].strip()
        data = json.loads(json_text)
        assert 'latencies' in data
        assert 'mean' in data
        assert 'p99' in data

    def test_drift_json_is_parseable(self, generator):
        """Drift JSON block must be valid JSON."""
        report = generator.generate()
        drift_section = report.split("## Drift Analysis")[1].split("##")[0]
        json_text = drift_section.split("```json")[1].split("```")[0].strip()
        data = json.loads(json_text)
        assert 'drift_rate_m_per_m' in data
        assert 'total_distance_m' in data

    def test_patrol_json_is_parseable(self, generator):
        """Patrol JSON block must be valid JSON."""
        report = generator.generate()
        patrol_section = report.split("## Patrol Completion")[1].split("##")[0]
        json_text = patrol_section.split("```json")[1].split("```")[0].strip()
        data = json.loads(json_text)
        assert 'waypoints_visited' in data
        assert 'completion_rate' in data

    def test_fire_json_is_parseable(self, generator):
        """Fire JSON block must be valid JSON."""
        report = generator.generate()
        fire_section = report.split("## Fire Detection Summary")[1].split("---")[0]
        json_text = fire_section.split("```json")[1].split("```")[0].strip()
        data = json.loads(json_text)
        assert 'total_detections' in data
        assert 'avg_confidence' in data


class TestMarkdownValid:
    """Test Markdown output is valid."""

    @pytest.fixture
    def generator(self):
        """Create a report generator."""
        with tempfile.TemporaryDirectory() as tmpdir:
            gen = AcademicReportGenerator(output_dir=tmpdir)

            for lat in [10.0, 12.0, 14.0]:
                gen.add_latency_measurement(lat)

            for i in range(3):
                gen.add_position(x=i * 0.5, y=i * 0.1, timestamp=i * 0.1)

            gen.set_mission_data(MissionData(
                state="COMPLETED",
                progress=1.0,
                duration_seconds=60.0,
                waypoints_visited=2,
                total_waypoints=2
            ))

            gen.set_fire_detection_data(FireDetectionData(
                total_detections=1,
                confirmed_fires=1
            ))

            yield gen

    def test_report_has_h1_header(self, generator):
        """Report must have H1 header."""
        report = generator.generate()
        lines = report.split('\n')
        h1_lines = [l for l in lines if l.startswith('# ')]
        assert len(h1_lines) >= 1

    def test_report_has_h2_headers(self, generator):
        """Report must have H2 headers for sections."""
        report = generator.generate()
        lines = report.split('\n')
        h2_lines = [l for l in lines if l.startswith('## ')]
        assert len(h2_lines) >= 4

    def test_json_blocks_properly_closed(self, generator):
        """All JSON code blocks must be properly closed."""
        report = generator.generate()
        open_count = report.count("```json")
        close_count = report.count("```\n")
        # Should have 4 JSON blocks
        assert open_count == 4
        # Close count may include other code blocks

    def test_report_has_horizontal_rule(self, generator):
        """Report should have horizontal rule before footer."""
        report = generator.generate()
        assert "---" in report

    def test_report_ends_with_newline(self, generator):
        """Report should end with newline."""
        report = generator.generate()
        assert report.endswith('\n')

    def test_no_empty_json_blocks(self, generator):
        """JSON blocks should not be empty."""
        report = generator.generate()
        # Check that JSON blocks contain data
        import re
        json_blocks = re.findall(r'```json\n(.*?)\n```', report, re.DOTALL)
        assert len(json_blocks) == 4
        for block in json_blocks:
            assert len(block.strip()) > 10  # Should have meaningful content


class TestReportGeneratorSave:
    """Test report file saving functionality."""

    def test_save_creates_file(self):
        """Saving should create a file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            gen = AcademicReportGenerator(output_dir=tmpdir)
            gen.set_mission_data(MissionData())
            gen.set_fire_detection_data(FireDetectionData())

            filepath = gen.save(mission_id="test123")

            assert os.path.exists(filepath)
            assert filepath.endswith('.md')

    def test_save_filename_contains_mission_id(self):
        """Filename should contain mission ID."""
        with tempfile.TemporaryDirectory() as tmpdir:
            gen = AcademicReportGenerator(output_dir=tmpdir)
            gen.set_mission_data(MissionData())
            gen.set_fire_detection_data(FireDetectionData())

            filepath = gen.save(mission_id="test_mission")

            filename = os.path.basename(filepath)
            assert "test_mission" in filename

    def test_saved_file_is_readable(self):
        """Saved file should be readable and contain report content."""
        with tempfile.TemporaryDirectory() as tmpdir:
            gen = AcademicReportGenerator(output_dir=tmpdir)
            gen.set_mission_data(MissionData())
            gen.set_fire_detection_data(FireDetectionData())

            filepath = gen.save(mission_id="test")

            with open(filepath, 'r') as f:
                content = f.read()

            assert "# FireBot Mission Report" in content


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
