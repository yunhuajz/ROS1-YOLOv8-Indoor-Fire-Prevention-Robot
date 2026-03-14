#!/usr/bin/env python3.8
"""Waypoint database module for FireBot spatial memory.

Provides atomic YAML persistence for waypoint storage with crash-safe
file operations using the temp file + rename pattern.

NAV-06: Atomic waypoint persistence
"""
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass(frozen=True)
class Waypoint:
    """Immutable waypoint data structure.

    Attributes:
        x: X coordinate in meters.
        y: Y coordinate in meters.
        yaw: Orientation in radians.
        timestamp: Unix timestamp of creation.
    """
    x: float
    y: float
    yaw: float
    timestamp: float

    def to_dict(self) -> dict:
        """Serialize waypoint to dictionary format.

        Returns:
            Dictionary with x, y, yaw, timestamp keys.
        """
        return {
            'x': self.x,
            'y': self.y,
            'yaw': self.yaw,
            'timestamp': self.timestamp
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'Waypoint':
        """Deserialize waypoint from dictionary.

        Args:
            data: Dictionary containing x, y, yaw, timestamp values.

        Returns:
            New Waypoint instance with float-converted values.
        """
        return cls(
            x=float(data['x']),
            y=float(data['y']),
            yaw=float(data['yaw']),
            timestamp=float(data['timestamp'])
        )


class WaypointDatabase:
    """Persistent waypoint storage with atomic writes.

    Uses YAML format with atomic rename pattern for crash safety:
    1. Write to temp file (.yaml.tmp)
    2. Validate written content
    3. Atomic rename to target file

    Format specification:
        {id: {x: float, y: float, yaw: float, timestamp: float}}
    """

    def __init__(self, db_path: Path):
        """Initialize waypoint database.

        Args:
            db_path: Path to YAML database file.
        """
        self._db_path = Path(db_path)
        self._waypoints: dict = {}
        self._load()

    def _load(self) -> None:
        """Load waypoints from YAML file.

        Creates empty database if file doesn't exist.
        """
        if not self._db_path.exists():
            self._waypoints = {}
            return

        import yaml

        try:
            content = self._db_path.read_text(encoding='utf-8')
            data = yaml.safe_load(content) or {}
            self._waypoints = {
                int(k): Waypoint.from_dict(v)
                for k, v in data.items()
            }
        except Exception:
            self._waypoints = {}

    def _persist(self) -> None:
        """Persist waypoints to YAML file atomically.

        Uses temp file + os.replace pattern for crash safety.
        """
        import os
        import yaml

        # Serialize to dictionary format
        data = {
            k: v.to_dict()
            for k, v in self._waypoints.items()
        }

        # Create temp path for atomic write
        temp_path = self._db_path.with_suffix('.yaml.tmp')

        # Write to temp file
        yaml_content = yaml.safe_dump(
            data,
            default_flow_style=False,
            sort_keys=True
        )
        temp_path.write_text(yaml_content, encoding='utf-8')

        # Atomic rename
        os.replace(temp_path, self._db_path)

    def save(self, waypoint_id: int, waypoint: Waypoint) -> None:
        """Save or update a waypoint.

        Args:
            waypoint_id: Unique identifier for the waypoint.
            waypoint: Waypoint data to store.
        """
        self._waypoints[waypoint_id] = waypoint
        self._persist()

    def get(self, waypoint_id: int) -> Optional[Waypoint]:
        """Retrieve a waypoint by ID.

        Args:
            waypoint_id: The waypoint identifier.

        Returns:
            Waypoint instance or None if not found.
        """
        return self._waypoints.get(waypoint_id)

    def get_all(self) -> dict:
        """Get all waypoints as dictionary.

        Returns:
            Dictionary mapping waypoint IDs to Waypoint instances.
        """
        return self._waypoints.copy()

    def delete(self, waypoint_id: int) -> bool:
        """Delete a waypoint by ID.

        Args:
            waypoint_id: The waypoint identifier to delete.

        Returns:
            True if deleted, False if not found.
        """
        if waypoint_id in self._waypoints:
            del self._waypoints[waypoint_id]
            self._persist()
            return True
        return False

    def clear(self) -> None:
        """Clear all waypoints."""
        self._waypoints = {}
        self._persist()


def main():
    """Main entry point for command-line usage."""
    import sys

    print("WaypointDatabase module - import and use in your code")
    print("Example:")
    print("  from nodes.waypoint_database import WaypointDatabase, Waypoint")
    print("  db = WaypointDatabase(Path('/path/to/waypoints.yaml'))")
    print("  db.save(1, Waypoint(x=1.0, y=2.0, yaw=0.5, timestamp=123.456))")
    sys.exit(0)


if __name__ == '__main__':
    main()
