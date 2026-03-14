#!/bin/bash
# firebot_commander.sh - Main FireBot launcher script
# Usage: ./firebot_commander.sh [--fast|-f]
#
# This script serves as the unified entry point for all FireBot operations.
# It orchestrates network configuration, pre-flight checks, time sync,
# ROS environment setup, and optional workspace compilation.

set -euo pipefail

# =============================================================================
# Configuration
# =============================================================================

# Safe Mode Status
# ----------------
# Safe Mode (INF-08) is deferred to Phase 3 implementation.
# See: docs/safe_mode_architecture.md
#
# Phase 1 provides infrastructure only. Safe Mode will be implemented
# in the mission_manager node with 500ms heartbeat timeout.

readonly SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
readonly VERSION="1.0.0"
readonly CATKIN_WS="${HOME}/catkin_ws"

# =============================================================================
# Usage and Help
# =============================================================================

show_help() {
    cat << EOF
FireBot Commander v${VERSION}

Usage: $(basename "$0") [OPTIONS]

Options:
    -f, --fast      Skip catkin_make compilation
    -h, --help      Show this help message

Environment:
    FORCE_IP        Override auto-detected IP address
    CATKIN_WS       Catkin workspace path (default: ~/catkin_ws)

Examples:
    $(basename "$0")              # Full startup with build
    $(basename "$0") --fast       # Fast startup, skip build
    FORCE_IP=192.168.1.100 $(basename "$0")  # Override IP
EOF
}

# =============================================================================
# Argument Parsing
# =============================================================================

FAST_MODE=false

while [[ $# -gt 0 ]]; do
    case "$1" in
        -f|--fast)
            FAST_MODE=true
            shift
            ;;
        -h|--help)
            show_help
            exit 0
            ;;
        --)
            shift
            break
            ;;
        -*)
            echo "Unknown option: $1" >&2
            show_help
            exit 1
            ;;
        *)
            echo "Unknown argument: $1" >&2
            show_help
            exit 1
            ;;
    esac
done

# =============================================================================
# Main Execution
# =============================================================================

echo "FireBot Commander v${VERSION}"
echo "=========================="

# Source utility library
echo ""
echo "Loading utilities..."
if [[ -f "${SCRIPT_DIR}/lib/firebot_utils.sh" ]]; then
    # shellcheck source=lib/firebot_utils.sh
    source "${SCRIPT_DIR}/lib/firebot_utils.sh"
    echo "OK: Utilities loaded"
else
    echo "ERROR: Cannot find firebot_utils.sh" >&2
    exit 1
fi

# Step 1: Detect IP address
echo ""
echo "Step 1: Network Configuration"
echo "-----------------------------"
LOCAL_IP=""
if ! LOCAL_IP=$(force_ip_or_detect); then
    echo "ERROR: Failed to determine local IP address" >&2
    echo "Set FORCE_IP environment variable to override" >&2
    exit 1
fi
echo "Local IP: ${LOCAL_IP}"

# Step 2: Pre-flight check
echo ""
echo "Step 2: Pre-flight Check"
echo "------------------------"
if ! preflight_check; then
    echo "ERROR: Pre-flight check failed" >&2
    exit 1
fi

# Step 3: Time synchronization (non-blocking)
echo ""
echo "Step 3: Time Synchronization"
echo "-----------------------------"
sync_time

# Step 4: Export ROS environment
echo ""
echo "Step 4: ROS Environment"
echo "-----------------------"
if ! export_ros_env; then
    echo "ERROR: Failed to export ROS environment" >&2
    exit 1
fi

# Step 5: Build workspace (unless --fast)
echo ""
if [[ "$FAST_MODE" == true ]]; then
    echo "Step 5: Build Workspace (SKIPPED --fast mode)"
    echo "----------------------------------------------"
    echo "Skipping catkin_make due to --fast flag"
else
    echo "Step 5: Build Workspace"
    echo "-----------------------"
    if [[ -d "$CATKIN_WS" ]]; then
        echo "Building catkin workspace at ${CATKIN_WS}..."
        if catkin_make -C "$CATKIN_WS" 2>&1; then
            echo "OK: Workspace built successfully"
            echo "Sourcing setup.bash..."
            # shellcheck source=/dev/null
            source "${CATKIN_WS}/devel/setup.bash"
            echo "OK: Workspace sourced"
        else
            echo "ERROR: catkin_make failed" >&2
            exit 1
        fi
    else
        echo "WARNING: Catkin workspace not found at ${CATKIN_WS}" >&2
        echo "Create workspace or set CATKIN_WS environment variable" >&2
    fi
fi

# Final status
echo ""
echo "=========================="
echo "FireBot Ready"
echo "=========================="
echo "ROS_MASTER_URI: ${ROS_MASTER_URI:-not set}"
echo "ROS_IP: ${ROS_IP:-not set}"
echo ""
echo "NOTE: Safe Mode (INF-08) deferred to Phase 3"
echo "      See docs/safe_mode_architecture.md"
echo ""
echo "You can now launch FireBot nodes."
