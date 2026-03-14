// generated from rosidl_generator_cpp/resource/idl__struct.hpp.em
// with input from firebot_msgs:msg/FireResult.idl
// generated code does not contain a copyright notice

#ifndef FIREBOT_MSGS__MSG__DETAIL__FIRE_RESULT__STRUCT_HPP_
#define FIREBOT_MSGS__MSG__DETAIL__FIRE_RESULT__STRUCT_HPP_

#include <algorithm>
#include <array>
#include <cstdint>
#include <memory>
#include <string>
#include <vector>

#include "rosidl_runtime_cpp/bounded_vector.hpp"
#include "rosidl_runtime_cpp/message_initialization.hpp"


// Include directives for member types
// Member 'header'
#include "std_msgs/msg/detail/header__struct.hpp"
// Member 'position'
#include "geometry_msgs/msg/detail/point__struct.hpp"

#ifndef _WIN32
# define DEPRECATED__firebot_msgs__msg__FireResult __attribute__((deprecated))
#else
# define DEPRECATED__firebot_msgs__msg__FireResult __declspec(deprecated)
#endif

namespace firebot_msgs
{

namespace msg
{

// message struct
template<class ContainerAllocator>
struct FireResult_
{
  using Type = FireResult_<ContainerAllocator>;

  explicit FireResult_(rosidl_runtime_cpp::MessageInitialization _init = rosidl_runtime_cpp::MessageInitialization::ALL)
  : header(_init),
    position(_init)
  {
    if (rosidl_runtime_cpp::MessageInitialization::ALL == _init ||
      rosidl_runtime_cpp::MessageInitialization::ZERO == _init)
    {
      this->fire_detected = false;
      this->confidence = 0.0;
      this->status = "";
    }
  }

  explicit FireResult_(const ContainerAllocator & _alloc, rosidl_runtime_cpp::MessageInitialization _init = rosidl_runtime_cpp::MessageInitialization::ALL)
  : header(_alloc, _init),
    position(_alloc, _init),
    status(_alloc)
  {
    if (rosidl_runtime_cpp::MessageInitialization::ALL == _init ||
      rosidl_runtime_cpp::MessageInitialization::ZERO == _init)
    {
      this->fire_detected = false;
      this->confidence = 0.0;
      this->status = "";
    }
  }

  // field types and members
  using _header_type =
    std_msgs::msg::Header_<ContainerAllocator>;
  _header_type header;
  using _fire_detected_type =
    bool;
  _fire_detected_type fire_detected;
  using _confidence_type =
    double;
  _confidence_type confidence;
  using _position_type =
    geometry_msgs::msg::Point_<ContainerAllocator>;
  _position_type position;
  using _status_type =
    std::basic_string<char, std::char_traits<char>, typename std::allocator_traits<ContainerAllocator>::template rebind_alloc<char>>;
  _status_type status;

  // setters for named parameter idiom
  Type & set__header(
    const std_msgs::msg::Header_<ContainerAllocator> & _arg)
  {
    this->header = _arg;
    return *this;
  }
  Type & set__fire_detected(
    const bool & _arg)
  {
    this->fire_detected = _arg;
    return *this;
  }
  Type & set__confidence(
    const double & _arg)
  {
    this->confidence = _arg;
    return *this;
  }
  Type & set__position(
    const geometry_msgs::msg::Point_<ContainerAllocator> & _arg)
  {
    this->position = _arg;
    return *this;
  }
  Type & set__status(
    const std::basic_string<char, std::char_traits<char>, typename std::allocator_traits<ContainerAllocator>::template rebind_alloc<char>> & _arg)
  {
    this->status = _arg;
    return *this;
  }

  // constant declarations

  // pointer types
  using RawPtr =
    firebot_msgs::msg::FireResult_<ContainerAllocator> *;
  using ConstRawPtr =
    const firebot_msgs::msg::FireResult_<ContainerAllocator> *;
  using SharedPtr =
    std::shared_ptr<firebot_msgs::msg::FireResult_<ContainerAllocator>>;
  using ConstSharedPtr =
    std::shared_ptr<firebot_msgs::msg::FireResult_<ContainerAllocator> const>;

  template<typename Deleter = std::default_delete<
      firebot_msgs::msg::FireResult_<ContainerAllocator>>>
  using UniquePtrWithDeleter =
    std::unique_ptr<firebot_msgs::msg::FireResult_<ContainerAllocator>, Deleter>;

  using UniquePtr = UniquePtrWithDeleter<>;

  template<typename Deleter = std::default_delete<
      firebot_msgs::msg::FireResult_<ContainerAllocator>>>
  using ConstUniquePtrWithDeleter =
    std::unique_ptr<firebot_msgs::msg::FireResult_<ContainerAllocator> const, Deleter>;
  using ConstUniquePtr = ConstUniquePtrWithDeleter<>;

  using WeakPtr =
    std::weak_ptr<firebot_msgs::msg::FireResult_<ContainerAllocator>>;
  using ConstWeakPtr =
    std::weak_ptr<firebot_msgs::msg::FireResult_<ContainerAllocator> const>;

  // pointer types similar to ROS 1, use SharedPtr / ConstSharedPtr instead
  // NOTE: Can't use 'using' here because GNU C++ can't parse attributes properly
  typedef DEPRECATED__firebot_msgs__msg__FireResult
    std::shared_ptr<firebot_msgs::msg::FireResult_<ContainerAllocator>>
    Ptr;
  typedef DEPRECATED__firebot_msgs__msg__FireResult
    std::shared_ptr<firebot_msgs::msg::FireResult_<ContainerAllocator> const>
    ConstPtr;

  // comparison operators
  bool operator==(const FireResult_ & other) const
  {
    if (this->header != other.header) {
      return false;
    }
    if (this->fire_detected != other.fire_detected) {
      return false;
    }
    if (this->confidence != other.confidence) {
      return false;
    }
    if (this->position != other.position) {
      return false;
    }
    if (this->status != other.status) {
      return false;
    }
    return true;
  }
  bool operator!=(const FireResult_ & other) const
  {
    return !this->operator==(other);
  }
};  // struct FireResult_

// alias to use template instance with default allocator
using FireResult =
  firebot_msgs::msg::FireResult_<std::allocator<void>>;

// constant definitions

}  // namespace msg

}  // namespace firebot_msgs

#endif  // FIREBOT_MSGS__MSG__DETAIL__FIRE_RESULT__STRUCT_HPP_
