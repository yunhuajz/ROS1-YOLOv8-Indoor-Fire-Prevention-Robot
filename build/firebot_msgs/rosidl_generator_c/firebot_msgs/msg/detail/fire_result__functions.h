// generated from rosidl_generator_c/resource/idl__functions.h.em
// with input from firebot_msgs:msg/FireResult.idl
// generated code does not contain a copyright notice

#ifndef FIREBOT_MSGS__MSG__DETAIL__FIRE_RESULT__FUNCTIONS_H_
#define FIREBOT_MSGS__MSG__DETAIL__FIRE_RESULT__FUNCTIONS_H_

#ifdef __cplusplus
extern "C"
{
#endif

#include <stdbool.h>
#include <stdlib.h>

#include "rosidl_runtime_c/visibility_control.h"
#include "firebot_msgs/msg/rosidl_generator_c__visibility_control.h"

#include "firebot_msgs/msg/detail/fire_result__struct.h"

/// Initialize msg/FireResult message.
/**
 * If the init function is called twice for the same message without
 * calling fini inbetween previously allocated memory will be leaked.
 * \param[in,out] msg The previously allocated message pointer.
 * Fields without a default value will not be initialized by this function.
 * You might want to call memset(msg, 0, sizeof(
 * firebot_msgs__msg__FireResult
 * )) before or use
 * firebot_msgs__msg__FireResult__create()
 * to allocate and initialize the message.
 * \return true if initialization was successful, otherwise false
 */
ROSIDL_GENERATOR_C_PUBLIC_firebot_msgs
bool
firebot_msgs__msg__FireResult__init(firebot_msgs__msg__FireResult * msg);

/// Finalize msg/FireResult message.
/**
 * \param[in,out] msg The allocated message pointer.
 */
ROSIDL_GENERATOR_C_PUBLIC_firebot_msgs
void
firebot_msgs__msg__FireResult__fini(firebot_msgs__msg__FireResult * msg);

/// Create msg/FireResult message.
/**
 * It allocates the memory for the message, sets the memory to zero, and
 * calls
 * firebot_msgs__msg__FireResult__init().
 * \return The pointer to the initialized message if successful,
 * otherwise NULL
 */
ROSIDL_GENERATOR_C_PUBLIC_firebot_msgs
firebot_msgs__msg__FireResult *
firebot_msgs__msg__FireResult__create();

/// Destroy msg/FireResult message.
/**
 * It calls
 * firebot_msgs__msg__FireResult__fini()
 * and frees the memory of the message.
 * \param[in,out] msg The allocated message pointer.
 */
ROSIDL_GENERATOR_C_PUBLIC_firebot_msgs
void
firebot_msgs__msg__FireResult__destroy(firebot_msgs__msg__FireResult * msg);

/// Check for msg/FireResult message equality.
/**
 * \param[in] lhs The message on the left hand size of the equality operator.
 * \param[in] rhs The message on the right hand size of the equality operator.
 * \return true if messages are equal, otherwise false.
 */
ROSIDL_GENERATOR_C_PUBLIC_firebot_msgs
bool
firebot_msgs__msg__FireResult__are_equal(const firebot_msgs__msg__FireResult * lhs, const firebot_msgs__msg__FireResult * rhs);

/// Copy a msg/FireResult message.
/**
 * This functions performs a deep copy, as opposed to the shallow copy that
 * plain assignment yields.
 *
 * \param[in] input The source message pointer.
 * \param[out] output The target message pointer, which must
 *   have been initialized before calling this function.
 * \return true if successful, or false if either pointer is null
 *   or memory allocation fails.
 */
ROSIDL_GENERATOR_C_PUBLIC_firebot_msgs
bool
firebot_msgs__msg__FireResult__copy(
  const firebot_msgs__msg__FireResult * input,
  firebot_msgs__msg__FireResult * output);

/// Initialize array of msg/FireResult messages.
/**
 * It allocates the memory for the number of elements and calls
 * firebot_msgs__msg__FireResult__init()
 * for each element of the array.
 * \param[in,out] array The allocated array pointer.
 * \param[in] size The size / capacity of the array.
 * \return true if initialization was successful, otherwise false
 * If the array pointer is valid and the size is zero it is guaranteed
 # to return true.
 */
ROSIDL_GENERATOR_C_PUBLIC_firebot_msgs
bool
firebot_msgs__msg__FireResult__Sequence__init(firebot_msgs__msg__FireResult__Sequence * array, size_t size);

/// Finalize array of msg/FireResult messages.
/**
 * It calls
 * firebot_msgs__msg__FireResult__fini()
 * for each element of the array and frees the memory for the number of
 * elements.
 * \param[in,out] array The initialized array pointer.
 */
ROSIDL_GENERATOR_C_PUBLIC_firebot_msgs
void
firebot_msgs__msg__FireResult__Sequence__fini(firebot_msgs__msg__FireResult__Sequence * array);

/// Create array of msg/FireResult messages.
/**
 * It allocates the memory for the array and calls
 * firebot_msgs__msg__FireResult__Sequence__init().
 * \param[in] size The size / capacity of the array.
 * \return The pointer to the initialized array if successful, otherwise NULL
 */
ROSIDL_GENERATOR_C_PUBLIC_firebot_msgs
firebot_msgs__msg__FireResult__Sequence *
firebot_msgs__msg__FireResult__Sequence__create(size_t size);

/// Destroy array of msg/FireResult messages.
/**
 * It calls
 * firebot_msgs__msg__FireResult__Sequence__fini()
 * on the array,
 * and frees the memory of the array.
 * \param[in,out] array The initialized array pointer.
 */
ROSIDL_GENERATOR_C_PUBLIC_firebot_msgs
void
firebot_msgs__msg__FireResult__Sequence__destroy(firebot_msgs__msg__FireResult__Sequence * array);

/// Check for msg/FireResult message array equality.
/**
 * \param[in] lhs The message array on the left hand size of the equality operator.
 * \param[in] rhs The message array on the right hand size of the equality operator.
 * \return true if message arrays are equal in size and content, otherwise false.
 */
ROSIDL_GENERATOR_C_PUBLIC_firebot_msgs
bool
firebot_msgs__msg__FireResult__Sequence__are_equal(const firebot_msgs__msg__FireResult__Sequence * lhs, const firebot_msgs__msg__FireResult__Sequence * rhs);

/// Copy an array of msg/FireResult messages.
/**
 * This functions performs a deep copy, as opposed to the shallow copy that
 * plain assignment yields.
 *
 * \param[in] input The source array pointer.
 * \param[out] output The target array pointer, which must
 *   have been initialized before calling this function.
 * \return true if successful, or false if either pointer
 *   is null or memory allocation fails.
 */
ROSIDL_GENERATOR_C_PUBLIC_firebot_msgs
bool
firebot_msgs__msg__FireResult__Sequence__copy(
  const firebot_msgs__msg__FireResult__Sequence * input,
  firebot_msgs__msg__FireResult__Sequence * output);

#ifdef __cplusplus
}
#endif

#endif  // FIREBOT_MSGS__MSG__DETAIL__FIRE_RESULT__FUNCTIONS_H_
