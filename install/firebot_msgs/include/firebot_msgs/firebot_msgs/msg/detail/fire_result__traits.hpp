// generated from rosidl_generator_cpp/resource/idl__traits.hpp.em
// with input from firebot_msgs:msg/FireResult.idl
// generated code does not contain a copyright notice

#ifndef FIREBOT_MSGS__MSG__DETAIL__FIRE_RESULT__TRAITS_HPP_
#define FIREBOT_MSGS__MSG__DETAIL__FIRE_RESULT__TRAITS_HPP_

#include <stdint.h>

#include <sstream>
#include <string>
#include <type_traits>

#include "firebot_msgs/msg/detail/fire_result__struct.hpp"
#include "rosidl_runtime_cpp/traits.hpp"

// Include directives for member types
// Member 'header'
#include "std_msgs/msg/detail/header__traits.hpp"
// Member 'position'
#include "geometry_msgs/msg/detail/point__traits.hpp"

namespace firebot_msgs
{

namespace msg
{

inline void to_flow_style_yaml(
  const FireResult & msg,
  std::ostream & out)
{
  out << "{";
  // member: header
  {
    out << "header: ";
    to_flow_style_yaml(msg.header, out);
    out << ", ";
  }

  // member: fire_detected
  {
    out << "fire_detected: ";
    rosidl_generator_traits::value_to_yaml(msg.fire_detected, out);
    out << ", ";
  }

  // member: confidence
  {
    out << "confidence: ";
    rosidl_generator_traits::value_to_yaml(msg.confidence, out);
    out << ", ";
  }

  // member: position
  {
    out << "position: ";
    to_flow_style_yaml(msg.position, out);
    out << ", ";
  }

  // member: status
  {
    out << "status: ";
    rosidl_generator_traits::value_to_yaml(msg.status, out);
  }
  out << "}";
}  // NOLINT(readability/fn_size)

inline void to_block_style_yaml(
  const FireResult & msg,
  std::ostream & out, size_t indentation = 0)
{
  // member: header
  {
    if (indentation > 0) {
      out << std::string(indentation, ' ');
    }
    out << "header:\n";
    to_block_style_yaml(msg.header, out, indentation + 2);
  }

  // member: fire_detected
  {
    if (indentation > 0) {
      out << std::string(indentation, ' ');
    }
    out << "fire_detected: ";
    rosidl_generator_traits::value_to_yaml(msg.fire_detected, out);
    out << "\n";
  }

  // member: confidence
  {
    if (indentation > 0) {
      out << std::string(indentation, ' ');
    }
    out << "confidence: ";
    rosidl_generator_traits::value_to_yaml(msg.confidence, out);
    out << "\n";
  }

  // member: position
  {
    if (indentation > 0) {
      out << std::string(indentation, ' ');
    }
    out << "position:\n";
    to_block_style_yaml(msg.position, out, indentation + 2);
  }

  // member: status
  {
    if (indentation > 0) {
      out << std::string(indentation, ' ');
    }
    out << "status: ";
    rosidl_generator_traits::value_to_yaml(msg.status, out);
    out << "\n";
  }
}  // NOLINT(readability/fn_size)

inline std::string to_yaml(const FireResult & msg, bool use_flow_style = false)
{
  std::ostringstream out;
  if (use_flow_style) {
    to_flow_style_yaml(msg, out);
  } else {
    to_block_style_yaml(msg, out);
  }
  return out.str();
}

}  // namespace msg

}  // namespace firebot_msgs

namespace rosidl_generator_traits
{

[[deprecated("use firebot_msgs::msg::to_block_style_yaml() instead")]]
inline void to_yaml(
  const firebot_msgs::msg::FireResult & msg,
  std::ostream & out, size_t indentation = 0)
{
  firebot_msgs::msg::to_block_style_yaml(msg, out, indentation);
}

[[deprecated("use firebot_msgs::msg::to_yaml() instead")]]
inline std::string to_yaml(const firebot_msgs::msg::FireResult & msg)
{
  return firebot_msgs::msg::to_yaml(msg);
}

template<>
inline const char * data_type<firebot_msgs::msg::FireResult>()
{
  return "firebot_msgs::msg::FireResult";
}

template<>
inline const char * name<firebot_msgs::msg::FireResult>()
{
  return "firebot_msgs/msg/FireResult";
}

template<>
struct has_fixed_size<firebot_msgs::msg::FireResult>
  : std::integral_constant<bool, false> {};

template<>
struct has_bounded_size<firebot_msgs::msg::FireResult>
  : std::integral_constant<bool, false> {};

template<>
struct is_message<firebot_msgs::msg::FireResult>
  : std::true_type {};

}  // namespace rosidl_generator_traits

#endif  // FIREBOT_MSGS__MSG__DETAIL__FIRE_RESULT__TRAITS_HPP_
