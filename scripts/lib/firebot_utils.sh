#!/bin/bash
# firebot_utils.sh - FireBot utility functions
# Source this file: source scripts/lib/firebot_utils.sh
#
# Exports: detect_ip, force_ip_or_detect, preflight_check, sync_time, export_ros_env

# Guard: source check
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    echo "ERROR: This script must be sourced, not executed directly" >&2
    exit 1
fi

# =============================================================================
# Robot Configuration
# =============================================================================

readonly ROBOT_IP="192.168.31.154"
readonly ROBOT_USER="pi"
readonly ROS_MASTER_PORT="11311"

# =============================================================================
# IP Detection Functions
# =============================================================================

# Detect local IP address
# Returns the first IP address from hostname -I
# Outputs: IP address to stdout
# Returns: 0 on success, 1 on failure
detect_ip() {
    local ip
    ip=$(hostname -I | awk '{print $1}')
    if [[ -z "$ip" ]]; then
        echo "ERROR: Could not detect IP address" >&2
        return 1
    fi
    echo "$ip"
}

# Force IP or auto-detect with priority: FORCE_IP > auto-detect > error
# Priority 1: Check FORCE_IP environment variable
# Priority 2: Call detect_ip()
# Priority 3: Error if neither works
# Outputs: IP address to stdout, status messages to stderr
# Returns: 0 on success, 1 on failure
force_ip_or_detect() {
    if [[ -n "${FORCE_IP:-}" ]]; then
        echo "Using FORCE_IP: $FORCE_IP" >&2
        echo "$FORCE_IP"
        return 0
    fi

    local ip
    if ! ip=$(detect_ip); then
        echo "ERROR: IP detection failed and FORCE_IP not set" >&2
        return 1
    fi
    echo "$ip"
}

# =============================================================================
# Connectivity Functions
# =============================================================================

# Check connectivity to ROS master using netcat
# Uses: nc -zv -w 5 <host> <port>
# 5 second timeout to prevent hanging
# Arguments:
#   $1: host (default: ROBOT_IP)
#   $2: port (default: ROS_MASTER_PORT)
#   $3: timeout seconds (default: 5)
# Outputs: Status messages
# Returns: 0 if reachable, 1 if not
preflight_check() {
    local host="${1:-$ROBOT_IP}"
    local port="${2:-$ROS_MASTER_PORT}"
    local timeout="${3:-5}"

    echo "Checking connectivity to ROS master at $host:$port..."

    if nc -zv -w "$timeout" "$host" "$port" 2>/dev/null; then
        echo "OK: ROS master reachable at $host:$port"
        return 0
    else
        echo "ERROR: Cannot connect to ROS master at $host:$port" >&2
        echo "Ensure robot is powered on and ROS is running" >&2
        return 1
    fi
}

# =============================================================================
# Time Synchronization
# =============================================================================

# Sync time with robot via SSH (non-blocking)
# Uses: ssh -o BatchMode=yes -o ConnectTimeout=5 <user>@<ip> "sudo date -s '$(date)'"
# Arguments:
#   $1: robot IP (default: ROBOT_IP)
#   $2: robot user (default: ROBOT_USER)
# Outputs: Status messages
# Returns: Always 0 (non-blocking per specification)
sync_time() {
    local robot_ip="${1:-$ROBOT_IP}"
    local robot_user="${2:-$ROBOT_USER}"

    echo "Syncing time with robot..."

    # -o BatchMode=yes prevents password prompt
    # -o ConnectTimeout=5 prevents hanging
    if ssh -o BatchMode=yes -o ConnectTimeout=5 \
       "${robot_user}@${robot_ip}" \
       "sudo date -s '$(date)'" 2>/dev/null; then
        echo "OK: Time synchronized"
    else
        echo "WARNING: Time sync failed (continuing anyway)" >&2
        echo "Check SSH key configuration if time sync is required" >&2
    fi
    # Always returns 0 - non-blocking per specification
    return 0
}

# =============================================================================
# ROS Environment
# =============================================================================

# Export ROS environment variables
# Sets ROS_MASTER_URI to robot and ROS_IP to local IP
# Arguments:
#   $1: master IP (default: ROBOT_IP)
# Outputs: Configuration summary
# Returns: 0 on success, 1 if IP detection fails
export_ros_env() {
    local master_ip="${1:-$ROBOT_IP}"
    local local_ip

    if ! local_ip=$(force_ip_or_detect); then
        return 1
    fi

    export ROS_MASTER_URI="http://${master_ip}:11311"
    export ROS_IP="${local_ip}"

    echo "ROS environment configured:"
    echo "  ROS_MASTER_URI=${ROS_MASTER_URI}"
    echo "  ROS_IP=${ROS_IP}"
}
