// generated from rosidl_typesupport_fastrtps_cpp/resource/idl__rosidl_typesupport_fastrtps_cpp.hpp.em
// with input from firebot_msgs:msg/FireResult.idl
// generated code does not contain a copyright notice

#ifndef FIREBOT_MSGS__MSG__DETAIL__FIRE_RESULT__ROSIDL_TYPESUPPORT_FASTRTPS_CPP_HPP_
#define FIREBOT_MSGS__MSG__DETAIL__FIRE_RESULT__ROSIDL_TYPESUPPORT_FASTRTPS_CPP_HPP_

#include "rosidl_runtime_c/message_type_support_struct.h"
#include "rosidl_typesupport_interface/macros.h"
#include "firebot_msgs/msg/rosidl_typesupport_fastrtps_cpp__visibility_control.h"
#include "firebot_msgs/msg/detail/fire_result__struct.hpp"

#ifndef _WIN32
# pragma GCC diagnostic push
# pragma GCC diagnostic ignored "-Wunused-parameter"
# ifdef __clang__
#  pragma clang diagnostic ignored "-Wdeprecated-register"
#  pragma clang diagnostic ignored "-Wreturn-type-c-linkage"
# endif
#endif
#ifndef _WIN32
# pragma GCC diagnostic pop
#endif

#include "fastcdr/Cdr.h"

namespace firebot_msgs
{

namespace msg
{

namespace typesupport_fastrtps_cpp
{

bool
ROSIDL_TYPESUPPORT_FASTRTPS_CPP_PUBLIC_firebot_msgs
cdr_serialize(
  const firebot_msgs::msg::FireResult & ros_message,
  eprosima::fastcdr::Cdr & cdr);

bool
ROSIDL_TYPESUPPORT_FASTRTPS_CPP_PUBLIC_firebot_msgs
cdr_deserialize(
  eprosima::fastcdr::Cdr & cdr,
  firebot_msgs::msg::FireResult & ros_message);

size_t
ROSIDL_TYPESUPPORT_FASTRTPS_CPP_PUBLIC_firebot_msgs
get_serialized_size(
  const firebot_msgs::msg::FireResult & ros_message,
  size_t current_alignment);

size_t
ROSIDL_TYPESUPPORT_FASTRTPS_CPP_PUBLIC_firebot_msgs
max_serialized_size_FireResult(
  bool & full_bounded,
  bool & is_plain,
  size_t current_alignment);

}  // namespace typesupport_fastrtps_cpp

}  // namespace msg

}  // namespace firebot_msgs

#ifdef __cplusplus
extern "C"
{
#endif

ROSIDL_TYPESUPPORT_FASTRTPS_CPP_PUBLIC_firebot_msgs
const rosidl_message_type_support_t *
  ROSIDL_TYPESUPPORT_INTERFACE__MESSAGE_SYMBOL_NAME(rosidl_typesupport_fastrtps_cpp, firebot_msgs, msg, FireResult)();

#ifdef __cplusplus
}
#endif

#endif  // FIREBOT_MSGS__MSG__DETAIL__FIRE_RESULT__ROSIDL_TYPESUPPORT_FASTRTPS_CPP_HPP_
