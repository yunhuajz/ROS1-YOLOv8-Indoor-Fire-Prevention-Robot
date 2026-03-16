"""
Unit tests for FireBot statistical calculations.

Tests mean, percentile, and drift rate calculations.
"""

import os
import sys
import math
import pytest

# Add scripts directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src', 'firebot_web', 'scripts'))

from generate_report import (
    calculate_percentiles,
    calculate_drift_rate,
    calculate_patrol_stats
)


class TestMeanCalculation:
    """Test mean calculation function."""

    def test_mean_simple_values(self):
        """Mean of [1, 2, 3] should be 2.0."""
        result = calculate_percentiles([1.0, 2.0, 3.0])
        assert result['mean'] == 2.0

    def test_mean_single_value(self):
        """Mean of single value should be that value."""
        result = calculate_percentiles([5.0])
        assert result['mean'] == 5.0

    def test_mean_empty_list(self):
        """Mean of empty list should be 0.0."""
        result = calculate_percentiles([])
        assert result['mean'] == 0.0

    def test_mean_negative_values(self):
        """Mean should handle negative values."""
        result = calculate_percentiles([-1.0, 0.0, 1.0])
        assert result['mean'] == 0.0

    def test_mean_decimal_values(self):
        """Mean should handle decimal values."""
        result = calculate_percentiles([1.5, 2.5, 3.5])
        assert result['mean'] == 2.5

    def test_mean_large_values(self):
        """Mean should handle large values."""
        result = calculate_percentiles([1000.0, 2000.0, 3000.0])
        assert result['mean'] == 2000.0


class TestPercentilesCalculation:
    """Test percentile calculations (p50, p99, etc.)."""

    def test_p50_odd_count(self):
        """p50 of [1, 2, 3, 4, 5] should be 3."""
        result = calculate_percentiles([1.0, 2.0, 3.0, 4.0, 5.0], [50])
        assert result['p50'] == 3.0

    def test_p50_even_count(self):
        """p50 of [1, 2, 3, 4] should be 2.5."""
        result = calculate_percentiles([1.0, 2.0, 3.0, 4.0], [50])
        assert result['p50'] == 2.5

    def test_p99_simple(self):
        """p99 should return near-max value."""
        data = list(range(100))  # 0 to 99
        result = calculate_percentiles(data, [99])
        # With linear interpolation: p99 index = 0.99 * 99 = 98.01
        # Value = 98 + 0.01 * (99 - 98) = 98.01
        assert result['p99'] == 98.01

    def test_p99_single_value(self):
        """p99 of single value should be that value."""
        result = calculate_percentiles([5.0], [99])
        assert result['p99'] == 5.0

    def test_p99_empty_list(self):
        """p99 of empty list should be 0.0."""
        result = calculate_percentiles([], [99])
        assert result.get('p99', 0.0) == 0.0

    def test_multiple_percentiles(self):
        """Should calculate multiple percentiles at once."""
        data = list(range(100))
        result = calculate_percentiles(data, [50, 90, 95, 99])
        assert 'p50' in result
        assert 'p90' in result
        assert 'p95' in result
        assert 'p99' in result

    def test_percentile_ordering(self):
        """Higher percentiles should return higher values."""
        data = list(range(100))
        result = calculate_percentiles(data, [50, 90, 99])
        assert result['p50'] < result['p90'] < result['p99']

    def test_p50_matches_median(self):
        """p50 should equal the median."""
        import statistics
        data = [12.5, 14.2, 13.8, 15.1, 12.9, 14.5, 13.2]
        result = calculate_percentiles(data, [50])
        expected_median = statistics.median(data)
        assert abs(result['p50'] - expected_median) < 0.01

    def test_min_max_included(self):
        """Results should include min and max."""
        result = calculate_percentiles([5.0, 10.0, 15.0])
        assert result['min'] == 5.0
        assert result['max'] == 15.0

    def test_std_dev_included(self):
        """Results should include standard deviation."""
        result = calculate_percentiles([1.0, 2.0, 3.0, 4.0, 5.0])
        assert 'std' in result
        assert result['std'] > 0

    def test_count_included(self):
        """Results should include count."""
        result = calculate_percentiles([1.0, 2.0, 3.0])
        assert result['count'] == 3


class TestDriftRateCalculation:
    """Test drift rate calculation function."""

    def test_drift_rate_empty_positions(self):
        """Drift rate for empty positions should be 0."""
        result = calculate_drift_rate([])
        assert result['drift_rate_m'] == 0.0
        assert result['total_distance'] == 0.0

    def test_drift_rate_single_position(self):
        """Drift rate for single position should be 0."""
        result = calculate_drift_rate([(0.0, 0.0, 0.0)])
        assert result['drift_rate_m'] == 0.0
        assert result['total_distance'] == 0.0

    def test_drift_rate_linear_path(self):
        """Drift rate for straight line path."""
        positions = [
            (0.0, 0.0, 0.0),
            (1.0, 0.0, 1.0),
            (2.0, 0.0, 2.0)
        ]
        result = calculate_drift_rate(positions)
        assert result['total_distance'] == 2.0

    def test_drift_rate_with_reference(self):
        """Drift rate with reference positions."""
        positions = [
            (0.0, 0.0, 0.0),
            (1.0, 0.0, 1.0),
            (2.0, 0.0, 2.0)
        ]
        reference = [
            (0.0, 0.0, 0.0),
            (1.1, 0.05, 1.0),  # Slight drift
            (2.2, 0.1, 2.0)
        ]
        result = calculate_drift_rate(positions, reference)
        assert result['total_distance'] == 2.0
        assert result['max_drift'] > 0.0
        assert result['avg_drift'] > 0.0
        assert result['drift_rate_m'] > 0.0

    def test_drift_rate_no_drift(self):
        """Drift rate should be 0 when positions match reference."""
        positions = [
            (0.0, 0.0, 0.0),
            (1.0, 0.0, 1.0),
            (2.0, 0.0, 2.0)
        ]
        result = calculate_drift_rate(positions, positions.copy())
        assert result['drift_rate_m'] == 0.0
        assert result['max_drift'] == 0.0
        assert result['avg_drift'] == 0.0

    def test_drift_rate_diagonal_path(self):
        """Drift rate for diagonal path."""
        positions = [
            (0.0, 0.0, 0.0),
            (1.0, 1.0, 1.0),
            (2.0, 2.0, 2.0)
        ]
        result = calculate_drift_rate(positions)
        # Each segment is sqrt(2)
        expected_distance = 2 * math.sqrt(2)
        assert abs(result['total_distance'] - expected_distance) < 0.001

    def test_drift_rate_mismatched_reference(self):
        """Should handle mismatched reference position count."""
        positions = [
            (0.0, 0.0, 0.0),
            (1.0, 0.0, 1.0),
            (2.0, 0.0, 2.0)
        ]
        reference = [
            (0.0, 0.0, 0.0),
            (1.1, 0.0, 1.0)
        ]
        result = calculate_drift_rate(positions, reference)
        # Should fallback to variance-based calculation
        assert 'position_variance' in result

    def test_drift_rate_returns_position_count(self):
        """Result should include position count."""
        positions = [
            (0.0, 0.0, 0.0),
            (1.0, 0.0, 1.0),
            (2.0, 0.0, 2.0)
        ]
        result = calculate_drift_rate(positions)
        assert result['position_count'] == 3


class TestPatrolStatsCalculation:
    """Test patrol statistics calculation."""

    def test_completion_rate_full(self):
        """Completion rate should be 1.0 for all waypoints visited."""
        result = calculate_patrol_stats(4, 4, 120.0)
        assert result['completion_rate'] == 1.0

    def test_completion_rate_partial(self):
        """Completion rate should be 0.5 for half waypoints."""
        result = calculate_patrol_stats(2, 4, 60.0)
        assert result['completion_rate'] == 0.5

    def test_completion_rate_zero(self):
        """Completion rate should be 0 for no waypoints visited."""
        result = calculate_patrol_stats(0, 4, 0.0)
        assert result['completion_rate'] == 0.0

    def test_completion_rate_zero_total(self):
        """Completion rate should be 0 when total waypoints is 0."""
        result = calculate_patrol_stats(0, 0, 0.0)
        assert result['completion_rate'] == 0.0

    def test_duration_converted_to_minutes(self):
        """Duration should be converted to minutes."""
        result = calculate_patrol_stats(4, 4, 120.0)
        assert result['duration_minutes'] == 2.0

    def test_avg_time_per_waypoint(self):
        """Average time per waypoint should be calculated."""
        result = calculate_patrol_stats(4, 4, 120.0)
        assert result['avg_time_per_waypoint'] == 30.0

    def test_avg_time_zero_waypoints(self):
        """Average time should be 0 when no waypoints visited."""
        result = calculate_patrol_stats(0, 4, 0.0)
        assert result['avg_time_per_waypoint'] == 0.0

    def test_searching_events_tracked(self):
        """Searching events should be tracked."""
        result = calculate_patrol_stats(4, 4, 120.0, searching_events=3)
        assert result['searching_events'] == 3

    def test_searching_events_default(self):
        """Searching events should default to 0."""
        result = calculate_patrol_stats(4, 4, 120.0)
        assert result['searching_events'] == 0


class TestStatisticalEdgeCases:
    """Test edge cases for statistical functions."""

    def test_percentiles_all_same_value(self):
        """Percentiles of identical values should all be that value."""
        data = [5.0, 5.0, 5.0, 5.0]
        result = calculate_percentiles(data, [50, 90, 99])
        assert result['p50'] == 5.0
        assert result['p90'] == 5.0
        assert result['p99'] == 5.0
        assert result['std'] == 0.0

    def test_percentiles_two_values(self):
        """Percentiles should work with two values."""
        data = [0.0, 10.0]
        result = calculate_percentiles(data, [50])
        assert result['p50'] == 5.0

    def test_drift_rate_negative_coordinates(self):
        """Drift rate should handle negative coordinates."""
        positions = [
            (-1.0, -1.0, 0.0),
            (0.0, 0.0, 1.0),
            (1.0, 1.0, 2.0)
        ]
        result = calculate_drift_rate(positions)
        assert result['total_distance'] > 0

    def test_std_dev_single_value(self):
        """Standard deviation of single value should be 0."""
        result = calculate_percentiles([5.0])
        assert result['std'] == 0.0

    def test_std_dev_two_values(self):
        """Standard deviation should be calculated for two values."""
        result = calculate_percentiles([0.0, 10.0])
        assert result['std'] > 0


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
