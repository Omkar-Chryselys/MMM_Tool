"""
Utility functions for getting dataset information and validation.
"""

import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from analytics.data import get_channels, get_segments


def list_available_channels():
    """
    Print the list of available channels in the dataset.
    
    Use this to see what channels you can filter by in your queries.
    """
    channels = get_channels()
    print("Available Channels:")
    print("=" * 50)
    for i, channel in enumerate(channels, 1):
        print(f"  {i}. {channel}")
    print("=" * 50)
    return channels


def list_available_segments():
    """
    Print the list of available segments in the dataset.
    
    Use this to see what segments you can filter by in your queries.
    """
    segments = get_segments()
    print("Available Segments:")
    print("=" * 50)
    for i, segment in enumerate(segments, 1):
        print(f"  {i}. {segment}")
    print("=" * 50)
    return segments


def list_available_dimensions():
    """
    Print all available dimensions (channels and segments) in the dataset.
    """
    print("\n")
    channels = list_available_channels()
    print("\n")
    segments = list_available_segments()
    print("\n")
    return {
        "channels": channels,
        "segments": segments
    }


def validate_channel(channel_name: str) -> bool:
    """
    Check if a channel name is valid in the dataset.
    
    Args:
        channel_name: Name of the channel to validate
        
    Returns:
        True if channel exists, False otherwise
    """
    channels = get_channels()
    return channel_name in channels


def validate_segment(segment_name: str) -> bool:
    """
    Check if a segment name is valid in the dataset.
    
    Args:
        segment_name: Name of the segment to validate
        
    Returns:
        True if segment exists, False otherwise
    """
    segments = get_segments()
    return segment_name in segments


if __name__ == "__main__":
    # When run directly, show all available dimensions
    list_available_dimensions()
