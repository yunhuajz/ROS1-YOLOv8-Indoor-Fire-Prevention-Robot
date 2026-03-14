// generated from rosidl_generator_cpp/resource/idl__builder.hpp.em
// with input from firebot_msgs:msg/FireResult.idl
// generated code does not contain a copyright notice

#ifndef FIREBOT_MSGS__MSG__DETAIL__FIRE_RESULT__BUILDER_HPP_
#define FIREBOT_MSGS__MSG__DETAIL__FIRE_RESULT__BUILDER_HPP_

#include <algorithm>
#include <utility>

#include "firebot_msgs/msg/detail/fire_result__struct.hpp"
#include "rosidl_runtime_cpp/message_initialization.hpp"


namespace firebot_msgs
{

namespace msg
{

namespace builder
{

class Init_FireResult_status
{
public:
  explicit Init_FireResult_status(::firebot_msgs::msg::FireResult & msg)
  : msg_(msg)
  {}
  ::firebot_msgs::msg::FireResult status(::firebot_msgs::msg::FireResult::_status_type arg)
  {
    msg_.status = std::move(arg);
    return std::move(msg_);
  }

private:
  ::firebot_msgs::msg::FireResult msg_;
};

class Init_FireResult_position
{
public:
  explicit Init_FireResult_position(::firebot_msgs::msg::FireResult & msg)
  : msg_(msg)
  {}
  Init_FireResult_status position(::firebot_msgs::msg::FireResult::_position_type arg)
  {
    msg_.position = std::move(arg);
    return Init_FireResult_status(msg_);
  }

private:
  ::firebot_msgs::msg::FireResult msg_;
};

class Init_FireResult_confidence
{
public:
  explicit Init_FireResult_confidence(::firebot_msgs::msg::FireResult & msg)
  : msg_(msg)
  {}
  Init_FireResult_position confidence(::firebot_msgs::msg::FireResult::_confidence_type arg)
  {
    msg_.confidence = std::move(arg);
    return Init_FireResult_position(msg_);
  }

private:
  ::firebot_msgs::msg::FireResult msg_;
};

class Init_FireResult_fire_detected
{
public:
  explicit Init_FireResult_fire_detected(::firebot_msgs::msg::FireResult & msg)
  : msg_(msg)
  {}
  Init_FireResult_confidence fire_detected(::firebot_msgs::msg::FireResult::_fire_detected_type arg)
  {
    msg_.fire_detected = std::move(arg);
    return Init_FireResult_confidence(msg_);
  }

private:
  ::firebot_msgs::msg::FireResult msg_;
};

class Init_FireResult_header
{
public:
  Init_FireResult_header()
  : msg_(::rosidl_runtime_cpp::MessageInitialization::SKIP)
  {}
  Init_FireResult_fire_detected header(::firebot_msgs::msg::FireResult::_header_type arg)
  {
    msg_.header = std::move(arg);
    return Init_FireResult_fire_detected(msg_);
  }

private:
  ::firebot_msgs::msg::FireResult msg_;
};

}  // namespace builder

}  // namespace msg

template<typename MessageType>
auto build();

template<>
inline
auto build<::firebot_msgs::msg::FireResult>()
{
  return firebot_msgs::msg::builder::Init_FireResult_header();
}

}  // namespace firebot_msgs

#endif  // FIREBOT_MSGS__MSG__DETAIL__FIRE_RESULT__BUILDER_HPP_
