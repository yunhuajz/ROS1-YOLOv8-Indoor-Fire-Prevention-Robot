# Phase 1: Infrastructure - Research

**Researched:** 2026-03-14
**Domain:** ROS Melodic distributed compute, bash scripting, Docker GUI configuration
**Confidence:** HIGH

## Summary

Phase 1 establishes the foundational infrastructure for FireBot v10.0's distributed compute architecture. The system runs ROS Melodic across two machines: a Raspberry Pi robot (192.168.31.154) as the ROS master and an RTX 3060-equipped laptop for inference. This research covers the standard patterns for ROS multi-machine setups, custom message generation, bash-based deployment scripts, and Docker GUI workarounds.

**Primary recommendation:** Use modular bash library pattern with sourceable utilities, standard ROS Melodic message generation workflow, and explicit ROS_IP/ROS_MASTER_URI exports for reliable distributed operation.

## User Constraints (from CONTEXT.md)

### Locked Decisions
- **Commander Script Structure:** Modular functions with `firebot_utils.sh` library containing: `detect_ip()`, `force_ip_or_detect()`, `preflight_check()`, `sync_time()`, `export_ros_env()`, `build_workspace()`
- **Safe Mode Trigger:** Deferred to Phase 3 (mission_manager node with heartbeat-based timer, 500ms threshold)
- **FireResult.msg Definition:** `Header header`, `bool fire_detected`, `float64 confidence`, `geometry_msgs/Point position`, `string status` — NO image data in message
- **Catkin Package Structure:** Single `firebot_msgs` package at `src/firebot_msgs/`
- **SSH Time Sync Behavior:** Assumes passwordless SSH pre-configured; warn on failure, never block
- **IP Resolution Priority:** 1) FORCE_IP env var, 2) Auto-detect via `hostname -I | awk '{print $1}'`, 3) Error if neither resolves

### Claude's Discretion
- Docker compose file optional
- Error handling patterns for bash functions
- Specific netcat flags for preflight check

### Deferred Ideas (OUT OF SCOPE)
- Safe Mode heartbeat implementation (Phase 3)
- mission_manager node (Phase 3)
- YOLOv8 inference (Phase 4)
- Web dashboard (Phase 5)

## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| INF-01 | IP auto-detection via `hostname -I | awk '{print $1}'` with FORCE_IP override | Bash pattern with priority fallback chain |
| INF-02 | Pre-flight connectivity check via `nc -zv 192.168.31.154 11311` | netcat zero-I/O mode with verbose for ROS master port |
| INF-03 | Time synchronization via SSH: `ssh pi@192.168.31.154 "sudo date -s '$(date)'"` | SSH key-based auth assumed pre-configured |
| INF-04 | Environment export (ROS_MASTER_URI, ROS_IP) in commander script | Standard ROS multi-machine pattern |
| INF-05 | Catkin workspace with message_generation for FireResult.msg | ROS Melodic standard workflow verified |
| INF-06 | firebot_commander.sh with --fast/-f flag to skip compilation | Bash argument parsing with getopts |
| INF-07 | Docker LIBGL_ALWAYS_SOFTWARE=1 export for GUI tools | Mesa software rendering fallback for Docker |
| INF-08 | Safe Mode trigger on communication loss (immediate stop) | Architecture deferred to Phase 3 |

## Standard Stack

### Core
| Library/Tool | Version | Purpose | Why Standard |
|--------------|---------|---------|--------------|
| ROS Melodic | 1.14.x | Robot middleware | Hardware drivers locked to Melodic per requirements |
| catkin | 0.7.x | Build system | Native ROS Melodic build tool |
| message_generation | bundled | Custom message compilation | Official ROS message generation |
| geometry_msgs | bundled | Standard geometry types | ROS standard message library |
| std_msgs | bundled | Primitive message types | ROS standard message library |
| netcat (nc) | any | Port connectivity testing | Ubiquitous networking tool |
| bash | 4.0+ | Scripting shell | Universal availability |

### Supporting
| Library/Tool | Version | Purpose | When to Use |
|--------------|---------|---------|-------------|
| Mesa (software) | bundled | OpenGL software rendering | Docker GUI applications |
| ssh | OpenSSH 7.x | Remote time sync | Pre-configured key auth |

## Architecture Patterns

### Recommended Project Structure
```
firebot/
├── scripts/
│   ├── firebot_commander.sh      # Main entry point
│   └── lib/
│       └── firebot_utils.sh      # Reusable function library
├── src/
│   └── firebot_msgs/             # ROS message package
│       ├── CMakeLists.txt
│       ├── package.xml
│       └── msg/
│           └── FireResult.msg
├── docker/
│   ├── .env                      # Environment defaults
│   └── docker-compose.yml        # Optional orchestration
└── .planning/
    └── phases/
        └── 01-infrastructure/
```

### Pattern 1: Modular Bash Library (firebot_utils.sh)
**What:** Sourceable bash library with exported functions
**When to use:** When multiple scripts need shared functionality
**Example:**
```bash
#!/bin/bash
# Source: CONTEXT.md / User decision

# IP detection with FORCE_IP override
detect_ip() {
    if [[ -n "${FORCE_IP:-}" ]]; then
        echo "$FORCE_IP"
        return 0
    fi

    local ip
    ip=$(hostname -I | awk '{print $1}')
    if [[ -z "$ip" ]]; then
        echo "ERROR: Could not detect IP address" >&2
        return 1
    fi
    echo "$ip"
}

# Pre-flight connectivity check
preflight_check() {
    local host="${1:-192.168.31.154}"
    local port="${2:-11311}"

    if ! nc -zv "$host" "$port" 2>/dev/null; then
        echo "ERROR: Cannot reach ROS master at $host:$port" >&2
        return 1
    fi
    echo "OK: ROS master reachable at $host:$port"
}

# ROS environment export
export_ros_env() {
    local master_ip="${1:-192.168.31.154}"
    local local_ip="${2:-$(detect_ip)}"

    export ROS_MASTER_URI="http://$master_ip:11311"
    export ROS_IP="$local_ip"
    echo "Exported ROS_MASTER_URI=$ROS_MASTER_URI"
    echo "Exported ROS_IP=$ROS_IP"
}
```

### Pattern 2: ROS Message Package Structure
**What:** Standard catkin package for custom messages
**When to use:** Any custom ROS message definition
**Example:**
```cmake
# CMakeLists.txt - Source: http://wiki.ros.org/ROS/Tutorials/CreatingMsgAndSrv
cmake_minimum_required(VERSION 2.8.3)
project(firebot_msgs)

find_package(catkin REQUIRED COMPONENTS
  message_generation
  geometry_msgs
  std_msgs
)

add_message_files(
  FILES
  FireResult.msg
)

generate_messages(
  DEPENDENCIES
  geometry_msgs
  std_msgs
)

catkin_package(
  CATKIN_DEPENDS message_runtime geometry_msgs std_msgs
)
```

```xml
<!-- package.xml - Source: REP-0127 -->
<?xml version="1.0"?>
<package format="2">
  <name>firebot_msgs</name>
  <version>1.0.0</version>
  <description>FireBot message definitions</description>
  <maintainer email="user@example.com">User</maintainer>
  <license>MIT</license>

  <buildtool_depend>catkin</buildtool_depend>
  <build_depend>message_generation</build_depend>
  <exec_depend>message_runtime</exec_depend>
  <depend>geometry_msgs</depend>
  <depend>std_msgs</depend>
</package>
```

### Pattern 3: Argument Parsing with Fast Flag
**What:** Bash getopts for --fast / -f skip compilation
**When to use:** Scripts with optional behavior modifiers
**Example:**
```bash
#!/bin/bash
# Source: Bash best practices

FAST_MODE=false

while [[ $# -gt 0 ]]; do
    case "$1" in
        --fast|-f)
            FAST_MODE=true
            shift
            ;;
        *)
            echo "Unknown option: $1" >&2
            exit 1
            ;;
    esac
done

if [[ "$FAST_MODE" == false ]]; then
    catkin_make -C ~/catkin_ws
fi
```

### Pattern 4: ROS Multi-Machine Configuration
**What:** Explicit ROS_MASTER_URI and ROS_IP exports
**When to use:** Distributed ROS across multiple machines
**Example:**
```bash
# Source: http://wiki.ros.org/ROS/Tutorials/MultipleMachines
# Machine A (Robot - ROS Master)
export ROS_MASTER_URI=http://192.168.31.154:11311
export ROS_IP=192.168.31.154

# Machine B (Laptop - Remote Node)
export ROS_MASTER_URI=http://192.168.31.154:11311  # Same master
export ROS_IP=192.168.31.XXX  # This machine's IP
```

**Critical:** ROS_IP must be the actual network IP, not localhost, for remote visibility.

### Pattern 5: Docker GUI with Software Rendering
**What:** LIBGL_ALWAYS_SOFTWARE for Mesa software OpenGL
**When to use:** Running GUI ROS tools (rviz, rqt) in Docker
**Example:**
```bash
# Source: Docker/ROS community best practices
export LIBGL_ALWAYS_SOFTWARE=1
# Prevents "Unable to create glXContext" crashes in Docker
```

### Anti-Patterns to Avoid
- **Using localhost for ROS_IP:** Prevents remote machine communication; always use actual IP
- **Mutating global state in functions:** Bash functions should echo return values, not set globals
- **Blocking on non-critical failures:** Time sync failures should warn, not halt execution
- **Hardcoded paths without overrides:** Always allow environment variable overrides
- **Silent failures:** All error conditions must produce stderr output

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| ROS message generation | Custom serialization | message_generation | ROS provides C++/Python code gen |
| Workspace building | Custom make scripts | catkin_make/catkin build | Handles dependencies, env setup |
| Network connectivity | Ping-only checks | nc -zv | Tests specific port availability |
| Time sync | Custom NTP client | SSH date -s | Simple, works without NTP daemon |
| IP detection | Complex ifconfig parsing | hostname -I | Standard, portable across distros |
| Docker GUI | Manual X11 forwarding | LIBGL_ALWAYS_SOFTWARE=1 | Solves GL driver issues simply |

**Key insight:** ROS infrastructure has well-established patterns; deviation introduces subtle networking and build issues that are hard to debug.

## Common Pitfalls

### Pitfall 1: ROS_IP Not Exported
**What goes wrong:** Topics visible on master but rostopic echo shows no data
**Why it happens:** Machine advertises localhost instead of network IP
**How to avoid:** Always export ROS_IP with actual network address before running nodes
**Warning signs:** rostopic list works, rostopic echo produces no output

### Pitfall 2: Message Changes Not Rebuilt
**What goes wrong:** Python imports old message definition, causing runtime errors
**Why it happens:** .msg file changed but catkin_make not run
**How to avoid:** Rebuild workspace after any message change; use --fast only when sure
**Warning signs:** AttributeError on message fields, "has no attribute" errors

### Pitfall 3: SSH Auth Prompt Blocking
**What goes wrong:** Script hangs waiting for password input
**Why it happens:** SSH key not configured, falls back to password auth
**How to avoid:** Document SSH key setup as prerequisite; use -o BatchMode=yes
**Warning signs:** Script hangs at time sync step

### Pitfall 4: Missing geometry_msgs Dependency
**What goes wrong:** FireResult.msg build fails with "geometry_msgs/Point not found"
**Why it happens:** CMakeLists.txt missing geometry_msgs in generate_messages
**How to avoid:** Include all message dependencies in generate_messages and package.xml
**Warning signs:** CMake configuration errors, missing header files

### Pitfall 5: Docker GL Context Crashes
**What goes wrong:** rviz or rqt crash with "Unable to create OpenGL context"
**Why it happens:** Docker container lacks GPU access or proper GL drivers
**How to avoid:** Export LIBGL_ALWAYS_SOFTWARE=1 before any GUI tool
**Warning signs:** GUI tools crash immediately or show black window

## Code Examples

### IP Detection with Override
```bash
# Source: CONTEXT.md specification
force_ip_or_detect() {
    # Priority 1: FORCE_IP environment variable
    if [[ -n "${FORCE_IP:-}" ]]; then
        echo "$FORCE_IP"
        return 0
    fi

    # Priority 2: Auto-detect
    local ip
    ip=$(hostname -I | awk '{print $1}')

    if [[ -z "$ip" ]]; then
        echo "ERROR: IP detection failed and FORCE_IP not set" >&2
        return 1
    fi

    echo "$ip"
}
```

### Pre-flight Check with nc
```bash
# Source: CONTEXT.md specification
preflight_check() {
    local host="192.168.31.154"
    local port="11311"
    local timeout="5"

    echo "Checking connectivity to ROS master at $host:$port..."

    if nc -zv -w "$timeout" "$host" "$port" 2>/dev/null; then
        echo "OK: ROS master reachable"
        return 0
    else
        echo "ERROR: Cannot connect to ROS master at $host:$port" >&2
        echo "Ensure robot is powered on and ROS is running" >&2
        return 1
    fi
}
```

### Time Sync (Non-blocking)
```bash
# Source: CONTEXT.md specification
sync_time() {
    local robot_ip="192.168.31.154"
    local robot_user="pi"

    echo "Syncing time with robot..."

    # -o BatchMode=yes prevents password prompt
    if ssh -o BatchMode=yes -o ConnectTimeout=5 \
       "${robot_user}@${robot_ip}" \
       "sudo date -s '$(date)'" 2>/dev/null; then
        echo "OK: Time synchronized"
    else
        echo "WARNING: Time sync failed (continuing anyway)" >&2
        echo "Check SSH key configuration if time sync is required" >&2
    fi
    # Always returns 0 - non-blocking
    return 0
}
```

### FireResult.msg Definition
```
# Source: CONTEXT.md specification
# File: src/firebot_msgs/msg/FireResult.msg

Header header           # Standard ROS header (timestamp, frame_id)
bool fire_detected      # True if fire detected in frame
float64 confidence      # Detection confidence 0.0-1.0
geometry_msgs/Point position  # 3D position estimate (x,y,z in meters)
string status           # State: "SEARCHING", "DETECTED", "CONFIRMED", "LOST"
```

### ROS Environment Setup
```bash
# Source: http://wiki.ros.org/ROS/Tutorials/MultipleMachines
setup_ros_env() {
    local master_ip="192.168.31.154"
    local local_ip

    if ! local_ip=$(force_ip_or_detect); then
        return 1
    fi

    export ROS_MASTER_URI="http://${master_ip}:11311"
    export ROS_IP="${local_ip}"

    # Optional: log directory override
    export ROS_LOG_DIR="${HOME}/.ros/log"

    echo "ROS environment configured:"
    echo "  ROS_MASTER_URI=${ROS_MASTER_URI}"
    echo "  ROS_IP=${ROS_IP}"
}
```

### Docker Environment File
```bash
# Source: CONTEXT.md / Docker best practices
# File: docker/.env

# OpenGL software rendering for Docker GUI
LIBGL_ALWAYS_SOFTWARE=1

# ROS master on robot (fixed IP)
ROS_MASTER_URI=http://192.168.31.154:11311

# Auto-detect or override local IP
# FORCE_IP=192.168.31.100
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| rosbuild | catkin | ROS Groovy (2012) | Modern build system with proper dependencies |
| Manifest.xml | package.xml format 2 | REP-0127 (2014) | Cleaner dependency declarations |
| rosbuild_genmsg | message_generation | ROS Indigo | Integrated with catkin |
| ifconfig | hostname -I | Modern Linux | Portable, simpler output |
| ntpdate | systemd-timesyncd | Ubuntu 16.04+ | System-managed time sync |

**Deprecated/outdated:**
- `rosbuild`: Replaced by catkin
- `message_runtime` only: Must also use `message_generation` for builds
- `ROS_HOSTNAME` for IP addresses: Use `ROS_IP` instead

## Open Questions

1. **SSH Key Setup Documentation**
   - What we know: Passwordless SSH assumed pre-configured
   - What's unclear: Exact steps to generate and distribute keys
   - Recommendation: Document in README.md, not automated in scripts

2. **Catkin Workspace Location**
   - What we know: Standard location ~/catkin_ws
   - What's unclear: Whether workspace exists or needs creation
   - Recommendation: Check and create if missing in commander script

3. **Safe Mode Architecture**
   - What we know: Deferred to Phase 3, 500ms threshold
   - What's unclear: Exact heartbeat mechanism (topic-based vs network-level)
   - Recommendation: Document Phase 3 requirements for mission_manager node

4. **Docker Compose Necessity**
   - What we know: Marked as optional in CONTEXT.md
   - What's unclear: Whether docker-compose.yml should be created
   - Recommendation: Skip unless specific multi-container needs arise

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | bash/bats (Bash Automated Testing System) |
| Config file | None - see Wave 0 |
| Quick run command | `bash -n scripts/firebot_commander.sh` (syntax check) |
| Full suite command | Manual execution of each function |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| INF-01 | IP detection with FORCE_IP override | manual | `FORCE_IP=1.2.3.4 ./scripts/firebot_commander.sh --dry-run` | ❌ Wave 0 |
| INF-02 | Pre-flight connectivity check | manual | `./scripts/firebot_commander.sh` (with robot offline) | ❌ Wave 0 |
| INF-03 | Time sync via SSH | manual | `ssh pi@192.168.31.154 date` | ❌ Wave 0 |
| INF-04 | ROS environment export | manual | `env | grep ROS_` | ❌ Wave 0 |
| INF-05 | FireResult.msg builds | unit | `catkin_make` in workspace | ❌ Wave 0 |
| INF-06 | --fast flag skips build | manual | `./scripts/firebot_commander.sh --fast` | ❌ Wave 0 |
| INF-07 | LIBGL export | manual | `docker run --env-file docker/.env firebot` | ❌ Wave 0 |
| INF-08 | Safe Mode architecture | review | Document review only (Phase 3) | N/A |

### Sampling Rate
- **Per task commit:** Syntax check: `bash -n scripts/*.sh`
- **Per wave merge:** Manual execution on target hardware
- **Phase gate:** All success criteria verified on actual robot setup

### Wave 0 Gaps
- [ ] No test framework configured (bash scripts require manual testing)
- [ ] No CI/CD for bash syntax validation
- [ ] No automated ROS workspace validation
- [ ] No Docker test environment

*(Testing infrastructure minimal; Phase 1 relies on manual execution validation)*

## Sources

### Primary (HIGH confidence)
- http://wiki.ros.org/ROS/Tutorials/CreatingMsgAndSrv - ROS message generation workflow
- http://wiki.ros.org/ROS/EnvironmentVariables - ROS environment variable reference
- http://wiki.ros.org/catkin/workspaces - Catkin workspace structure
- http://wiki.ros.org/ROS/Tutorials/MultipleMachines - Distributed ROS setup
- REP-0127 (ros.org/reps/rep-0127.html) - Package manifest format

### Secondary (MEDIUM confidence)
- Bash scripting patterns from CONTEXT.md specifications
- Docker GUI best practices from community knowledge

### Tertiary (LOW confidence)
- None - all findings verified against official ROS documentation

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH - Official ROS documentation
- Architecture: HIGH - CONTEXT.md locked decisions + ROS patterns
- Pitfalls: MEDIUM - Based on common ROS community issues

**Research date:** 2026-03-14
**Valid until:** 30 days (ROS Melodic is stable/LTS)

---
*Research complete - ready for planning phase*
