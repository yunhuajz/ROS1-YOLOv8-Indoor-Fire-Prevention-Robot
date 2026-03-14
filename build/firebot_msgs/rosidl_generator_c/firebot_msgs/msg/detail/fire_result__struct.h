// generated from rosidl_generator_c/resource/idl__struct.h.em
// with input from firebot_msgs:msg/FireResult.idl
// generated code does not contain a copyright notice

#ifndef FIREBOT_MSGS__MSG__DETAIL__FIRE_RESULT__STRUCT_H_
#define FIREBOT_MSGS__MSG__DETAIL__FIRE_RESULT__STRUCT_H_

#ifdef __cplusplus
extern "C"
{
#endif

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>


// Constants defined in the message

// Include directives for member types
// Member 'header'
#include "std_msgs/msg/detail/header__struct.h"
// Member 'position'
#include "geometry_msgs/msg/detail/point__struct.h"
// Member 'status'
#include "rosidl_runtime_c/string.h"

/// Struct defined in msg/FireResult in the package firebot_msgs.
/**
  * Fire detection result message
  * No image data included - bandwidth optimization
 */
typedef struct firebot_msgs__msg__FireResult
{
  /// Standard ROS header (timestamp, frame_id)
  std_msgs__msg__Header header;
  /// True if fire detected in frame
  bool fire_detected;
  /// Detection confidence 0.0-1.0
  double confidence;
  /// 3D position estimate (x,y,z in meters)
  geometry_msgs__msg__Point position;
  /// State: "SEARCHING", "DETECTED", "CONFIRMED", "LOST"
  rosidl_runtime_c__String status;
} firebot_msgs__msg__FireResult;

// Struct for a sequence of firebot_msgs__msg__FireResult.
typedef struct firebot_msgs__msg__FireResult__Sequence
{
  firebot_msgs__msg__FireResult * data;
  /// The number of valid items in data
  size_t size;
  /// The number of allocated items in data
  size_t capacity;
} firebot_msgs__msg__FireResult__Sequence;

#ifdef __cplusplus
}
#endif

#endif  // FIREBOT_MSGS__MSG__DETAIL__FIRE_RESULT__STRUCT_H_
