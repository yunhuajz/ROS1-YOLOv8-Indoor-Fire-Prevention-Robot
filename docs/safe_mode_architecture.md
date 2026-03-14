# Safe Mode Architecture

**Status:** Deferred to Phase 3
**Requirement:** INF-08 - Safe Mode trigger on communication loss
**Threshold:** 500ms heartbeat timeout

## Overview

Safe Mode is a critical safety mechanism that immediately stops the robot when communication with the control system is lost. This prevents runaway behavior in case of network failure or system crash.

## Design Principles

1. **Fail-safe**: Loss of communication always results in stopped robot
2. **Fast response**: 500ms maximum delay between comm loss and stop
3. **Independent**: Safe Mode operates independently of main control logic
4. **Recoverable**: System can resume normal operation when comm restored

## Implementation (Phase 3: mission_manager)

The Safe Mode mechanism will be implemented in the `mission_manager` ROS node:

### Components

1. **Heartbeat Subscriber**
   - Topic: `/firebot/heartbeat`
   - Message: std_msgs/Header or custom Heartbeat.msg
   - Rate: 10 Hz (100ms interval)

2. **Watchdog Timer**
   - Timeout: 500ms (5 missed heartbeats)
   - Action: Trigger Safe Mode on expiry
   - Reset: Each valid heartbeat resets timer

3. **Emergency Stop Publisher**
   - Topic: `/cmd_vel`
   - Message: geometry_msgs/Twist
   - Safe Mode value: `{linear: {x: 0}, angular: {z: 0}}`
   - Rate: 10 Hz while in Safe Mode

4. **State Machine Integration**
   - Normal state: Forward commands to /cmd_vel
   - Safe Mode state: Override with zero velocity
   - Recovery: Return to Normal on heartbeat restore

### State Diagram

```
[NORMAL] --(500ms no heartbeat)--> [SAFE_MODE]
   ^                                     |
   |                                     |
(heartbeat restored)              (zero /cmd_vel)
   |                                     |
   +-------------------------------------+
```

### Algorithm

```python
last_heartbeat_time = now()
safe_mode_active = False

def on_heartbeat(msg):
    last_heartbeat_time = now()
    if safe_mode_active:
        exit_safe_mode()

def watchdog_timer():
    if (now() - last_heartbeat_time) > 500ms:
        if not safe_mode_active:
            enter_safe_mode()
    publish_cmd_vel()  # Zero if safe_mode_active
```

## Interface

### Input Topics
- `/firebot/heartbeat` - Heartbeat from control system
- `/firebot/cmd_vel_desired` - Desired velocity (bypassed in Safe Mode)

### Output Topics
- `/cmd_vel` - Actual velocity command (zero in Safe Mode)
- `/firebot/safe_mode` - Safe Mode status (bool)

### Parameters
- `safe_mode_timeout_ms`: 500 (configurable)
- `safe_mode_publish_rate`: 10 Hz

## Testing Requirements

1. **Timeout accuracy**: Verify 500ms threshold
2. **Recovery**: Ensure clean exit from Safe Mode
3. **No false triggers**: Heartbeat at 10 Hz should never trigger
4. **Edge cases**: Handle clock skew, network jitter

## Phase 3 Implementation Notes

- mission_manager node owns Safe Mode logic
- Safe Mode is independent of navigation state machine
- Compatible with No-TF architecture
- Does not require transform frames
