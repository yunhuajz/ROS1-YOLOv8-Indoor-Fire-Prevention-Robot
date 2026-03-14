// generated from rosidl_typesupport_introspection_c/resource/idl__type_support.c.em
// with input from firebot_msgs:msg/FireResult.idl
// generated code does not contain a copyright notice

#include <stddef.h>
#include "firebot_msgs/msg/detail/fire_result__rosidl_typesupport_introspection_c.h"
#include "firebot_msgs/msg/rosidl_typesupport_introspection_c__visibility_control.h"
#include "rosidl_typesupport_introspection_c/field_types.h"
#include "rosidl_typesupport_introspection_c/identifier.h"
#include "rosidl_typesupport_introspection_c/message_introspection.h"
#include "firebot_msgs/msg/detail/fire_result__functions.h"
#include "firebot_msgs/msg/detail/fire_result__struct.h"


// Include directives for member types
// Member `header`
#include "std_msgs/msg/header.h"
// Member `header`
#include "std_msgs/msg/detail/header__rosidl_typesupport_introspection_c.h"
// Member `position`
#include "geometry_msgs/msg/point.h"
// Member `position`
#include "geometry_msgs/msg/detail/point__rosidl_typesupport_introspection_c.h"
// Member `status`
#include "rosidl_runtime_c/string_functions.h"

#ifdef __cplusplus
extern "C"
{
#endif

void firebot_msgs__msg__FireResult__rosidl_typesupport_introspection_c__FireResult_init_function(
  void * message_memory, enum rosidl_runtime_c__message_initialization _init)
{
  // TODO(karsten1987): initializers are not yet implemented for typesupport c
  // see https://github.com/ros2/ros2/issues/397
  (void) _init;
  firebot_msgs__msg__FireResult__init(message_memory);
}

void firebot_msgs__msg__FireResult__rosidl_typesupport_introspection_c__FireResult_fini_function(void * message_memory)
{
  firebot_msgs__msg__FireResult__fini(message_memory);
}

static rosidl_typesupport_introspection_c__MessageMember firebot_msgs__msg__FireResult__rosidl_typesupport_introspection_c__FireResult_message_member_array[5] = {
  {
    "header",  // name
    rosidl_typesupport_introspection_c__ROS_TYPE_MESSAGE,  // type
    0,  // upper bound of string
    NULL,  // members of sub message (initialized later)
    false,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(firebot_msgs__msg__FireResult, header),  // bytes offset in struct
    NULL,  // default value
    NULL,  // size() function pointer
    NULL,  // get_const(index) function pointer
    NULL,  // get(index) function pointer
    NULL,  // fetch(index, &value) function pointer
    NULL,  // assign(index, value) function pointer
    NULL  // resize(index) function pointer
  },
  {
    "fire_detected",  // name
    rosidl_typesupport_introspection_c__ROS_TYPE_BOOLEAN,  // type
    0,  // upper bound of string
    NULL,  // members of sub message
    false,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(firebot_msgs__msg__FireResult, fire_detected),  // bytes offset in struct
    NULL,  // default value
    NULL,  // size() function pointer
    NULL,  // get_const(index) function pointer
    NULL,  // get(index) function pointer
    NULL,  // fetch(index, &value) function pointer
    NULL,  // assign(index, value) function pointer
    NULL  // resize(index) function pointer
  },
  {
    "confidence",  // name
    rosidl_typesupport_introspection_c__ROS_TYPE_DOUBLE,  // type
    0,  // upper bound of string
    NULL,  // members of sub message
    false,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(firebot_msgs__msg__FireResult, confidence),  // bytes offset in struct
    NULL,  // default value
    NULL,  // size() function pointer
    NULL,  // get_const(index) function pointer
    NULL,  // get(index) function pointer
    NULL,  // fetch(index, &value) function pointer
    NULL,  // assign(index, value) function pointer
    NULL  // resize(index) function pointer
  },
  {
    "position",  // name
    rosidl_typesupport_introspection_c__ROS_TYPE_MESSAGE,  // type
    0,  // upper bound of string
    NULL,  // members of sub message (initialized later)
    false,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(firebot_msgs__msg__FireResult, position),  // bytes offset in struct
    NULL,  // default value
    NULL,  // size() function pointer
    NULL,  // get_const(index) function pointer
    NULL,  // get(index) function pointer
    NULL,  // fetch(index, &value) function pointer
    NULL,  // assign(index, value) function pointer
    NULL  // resize(index) function pointer
  },
  {
    "status",  // name
    rosidl_typesupport_introspection_c__ROS_TYPE_STRING,  // type
    0,  // upper bound of string
    NULL,  // members of sub message
    false,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(firebot_msgs__msg__FireResult, status),  // bytes offset in struct
    NULL,  // default value
    NULL,  // size() function pointer
    NULL,  // get_const(index) function pointer
    NULL,  // get(index) function pointer
    NULL,  // fetch(index, &value) function pointer
    NULL,  // assign(index, value) function pointer
    NULL  // resize(index) function pointer
  }
};

static const rosidl_typesupport_introspection_c__MessageMembers firebot_msgs__msg__FireResult__rosidl_typesupport_introspection_c__FireResult_message_members = {
  "firebot_msgs__msg",  // message namespace
  "FireResult",  // message name
  5,  // number of fields
  sizeof(firebot_msgs__msg__FireResult),
  firebot_msgs__msg__FireResult__rosidl_typesupport_introspection_c__FireResult_message_member_array,  // message members
  firebot_msgs__msg__FireResult__rosidl_typesupport_introspection_c__FireResult_init_function,  // function to initialize message memory (memory has to be allocated)
  firebot_msgs__msg__FireResult__rosidl_typesupport_introspection_c__FireResult_fini_function  // function to terminate message instance (will not free memory)
};

// this is not const since it must be initialized on first access
// since C does not allow non-integral compile-time constants
static rosidl_message_type_support_t firebot_msgs__msg__FireResult__rosidl_typesupport_introspection_c__FireResult_message_type_support_handle = {
  0,
  &firebot_msgs__msg__FireResult__rosidl_typesupport_introspection_c__FireResult_message_members,
  get_message_typesupport_handle_function,
};

ROSIDL_TYPESUPPORT_INTROSPECTION_C_EXPORT_firebot_msgs
const rosidl_message_type_support_t *
ROSIDL_TYPESUPPORT_INTERFACE__MESSAGE_SYMBOL_NAME(rosidl_typesupport_introspection_c, firebot_msgs, msg, FireResult)() {
  firebot_msgs__msg__FireResult__rosidl_typesupport_introspection_c__FireResult_message_member_array[0].members_ =
    ROSIDL_TYPESUPPORT_INTERFACE__MESSAGE_SYMBOL_NAME(rosidl_typesupport_introspection_c, std_msgs, msg, Header)();
  firebot_msgs__msg__FireResult__rosidl_typesupport_introspection_c__FireResult_message_member_array[3].members_ =
    ROSIDL_TYPESUPPORT_INTERFACE__MESSAGE_SYMBOL_NAME(rosidl_typesupport_introspection_c, geometry_msgs, msg, Point)();
  if (!firebot_msgs__msg__FireResult__rosidl_typesupport_introspection_c__FireResult_message_type_support_handle.typesupport_identifier) {
    firebot_msgs__msg__FireResult__rosidl_typesupport_introspection_c__FireResult_message_type_support_handle.typesupport_identifier =
      rosidl_typesupport_introspection_c__identifier;
  }
  return &firebot_msgs__msg__FireResult__rosidl_typesupport_introspection_c__FireResult_message_type_support_handle;
}
#ifdef __cplusplus
}
#endif
