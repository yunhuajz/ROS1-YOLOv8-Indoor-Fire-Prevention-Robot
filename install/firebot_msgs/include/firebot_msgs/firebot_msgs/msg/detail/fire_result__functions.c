// generated from rosidl_generator_c/resource/idl__functions.c.em
// with input from firebot_msgs:msg/FireResult.idl
// generated code does not contain a copyright notice
#include "firebot_msgs/msg/detail/fire_result__functions.h"

#include <assert.h>
#include <stdbool.h>
#include <stdlib.h>
#include <string.h>

#include "rcutils/allocator.h"


// Include directives for member types
// Member `header`
#include "std_msgs/msg/detail/header__functions.h"
// Member `position`
#include "geometry_msgs/msg/detail/point__functions.h"
// Member `status`
#include "rosidl_runtime_c/string_functions.h"

bool
firebot_msgs__msg__FireResult__init(firebot_msgs__msg__FireResult * msg)
{
  if (!msg) {
    return false;
  }
  // header
  if (!std_msgs__msg__Header__init(&msg->header)) {
    firebot_msgs__msg__FireResult__fini(msg);
    return false;
  }
  // fire_detected
  // confidence
  // position
  if (!geometry_msgs__msg__Point__init(&msg->position)) {
    firebot_msgs__msg__FireResult__fini(msg);
    return false;
  }
  // status
  if (!rosidl_runtime_c__String__init(&msg->status)) {
    firebot_msgs__msg__FireResult__fini(msg);
    return false;
  }
  return true;
}

void
firebot_msgs__msg__FireResult__fini(firebot_msgs__msg__FireResult * msg)
{
  if (!msg) {
    return;
  }
  // header
  std_msgs__msg__Header__fini(&msg->header);
  // fire_detected
  // confidence
  // position
  geometry_msgs__msg__Point__fini(&msg->position);
  // status
  rosidl_runtime_c__String__fini(&msg->status);
}

bool
firebot_msgs__msg__FireResult__are_equal(const firebot_msgs__msg__FireResult * lhs, const firebot_msgs__msg__FireResult * rhs)
{
  if (!lhs || !rhs) {
    return false;
  }
  // header
  if (!std_msgs__msg__Header__are_equal(
      &(lhs->header), &(rhs->header)))
  {
    return false;
  }
  // fire_detected
  if (lhs->fire_detected != rhs->fire_detected) {
    return false;
  }
  // confidence
  if (lhs->confidence != rhs->confidence) {
    return false;
  }
  // position
  if (!geometry_msgs__msg__Point__are_equal(
      &(lhs->position), &(rhs->position)))
  {
    return false;
  }
  // status
  if (!rosidl_runtime_c__String__are_equal(
      &(lhs->status), &(rhs->status)))
  {
    return false;
  }
  return true;
}

bool
firebot_msgs__msg__FireResult__copy(
  const firebot_msgs__msg__FireResult * input,
  firebot_msgs__msg__FireResult * output)
{
  if (!input || !output) {
    return false;
  }
  // header
  if (!std_msgs__msg__Header__copy(
      &(input->header), &(output->header)))
  {
    return false;
  }
  // fire_detected
  output->fire_detected = input->fire_detected;
  // confidence
  output->confidence = input->confidence;
  // position
  if (!geometry_msgs__msg__Point__copy(
      &(input->position), &(output->position)))
  {
    return false;
  }
  // status
  if (!rosidl_runtime_c__String__copy(
      &(input->status), &(output->status)))
  {
    return false;
  }
  return true;
}

firebot_msgs__msg__FireResult *
firebot_msgs__msg__FireResult__create()
{
  rcutils_allocator_t allocator = rcutils_get_default_allocator();
  firebot_msgs__msg__FireResult * msg = (firebot_msgs__msg__FireResult *)allocator.allocate(sizeof(firebot_msgs__msg__FireResult), allocator.state);
  if (!msg) {
    return NULL;
  }
  memset(msg, 0, sizeof(firebot_msgs__msg__FireResult));
  bool success = firebot_msgs__msg__FireResult__init(msg);
  if (!success) {
    allocator.deallocate(msg, allocator.state);
    return NULL;
  }
  return msg;
}

void
firebot_msgs__msg__FireResult__destroy(firebot_msgs__msg__FireResult * msg)
{
  rcutils_allocator_t allocator = rcutils_get_default_allocator();
  if (msg) {
    firebot_msgs__msg__FireResult__fini(msg);
  }
  allocator.deallocate(msg, allocator.state);
}


bool
firebot_msgs__msg__FireResult__Sequence__init(firebot_msgs__msg__FireResult__Sequence * array, size_t size)
{
  if (!array) {
    return false;
  }
  rcutils_allocator_t allocator = rcutils_get_default_allocator();
  firebot_msgs__msg__FireResult * data = NULL;

  if (size) {
    data = (firebot_msgs__msg__FireResult *)allocator.zero_allocate(size, sizeof(firebot_msgs__msg__FireResult), allocator.state);
    if (!data) {
      return false;
    }
    // initialize all array elements
    size_t i;
    for (i = 0; i < size; ++i) {
      bool success = firebot_msgs__msg__FireResult__init(&data[i]);
      if (!success) {
        break;
      }
    }
    if (i < size) {
      // if initialization failed finalize the already initialized array elements
      for (; i > 0; --i) {
        firebot_msgs__msg__FireResult__fini(&data[i - 1]);
      }
      allocator.deallocate(data, allocator.state);
      return false;
    }
  }
  array->data = data;
  array->size = size;
  array->capacity = size;
  return true;
}

void
firebot_msgs__msg__FireResult__Sequence__fini(firebot_msgs__msg__FireResult__Sequence * array)
{
  if (!array) {
    return;
  }
  rcutils_allocator_t allocator = rcutils_get_default_allocator();

  if (array->data) {
    // ensure that data and capacity values are consistent
    assert(array->capacity > 0);
    // finalize all array elements
    for (size_t i = 0; i < array->capacity; ++i) {
      firebot_msgs__msg__FireResult__fini(&array->data[i]);
    }
    allocator.deallocate(array->data, allocator.state);
    array->data = NULL;
    array->size = 0;
    array->capacity = 0;
  } else {
    // ensure that data, size, and capacity values are consistent
    assert(0 == array->size);
    assert(0 == array->capacity);
  }
}

firebot_msgs__msg__FireResult__Sequence *
firebot_msgs__msg__FireResult__Sequence__create(size_t size)
{
  rcutils_allocator_t allocator = rcutils_get_default_allocator();
  firebot_msgs__msg__FireResult__Sequence * array = (firebot_msgs__msg__FireResult__Sequence *)allocator.allocate(sizeof(firebot_msgs__msg__FireResult__Sequence), allocator.state);
  if (!array) {
    return NULL;
  }
  bool success = firebot_msgs__msg__FireResult__Sequence__init(array, size);
  if (!success) {
    allocator.deallocate(array, allocator.state);
    return NULL;
  }
  return array;
}

void
firebot_msgs__msg__FireResult__Sequence__destroy(firebot_msgs__msg__FireResult__Sequence * array)
{
  rcutils_allocator_t allocator = rcutils_get_default_allocator();
  if (array) {
    firebot_msgs__msg__FireResult__Sequence__fini(array);
  }
  allocator.deallocate(array, allocator.state);
}

bool
firebot_msgs__msg__FireResult__Sequence__are_equal(const firebot_msgs__msg__FireResult__Sequence * lhs, const firebot_msgs__msg__FireResult__Sequence * rhs)
{
  if (!lhs || !rhs) {
    return false;
  }
  if (lhs->size != rhs->size) {
    return false;
  }
  for (size_t i = 0; i < lhs->size; ++i) {
    if (!firebot_msgs__msg__FireResult__are_equal(&(lhs->data[i]), &(rhs->data[i]))) {
      return false;
    }
  }
  return true;
}

bool
firebot_msgs__msg__FireResult__Sequence__copy(
  const firebot_msgs__msg__FireResult__Sequence * input,
  firebot_msgs__msg__FireResult__Sequence * output)
{
  if (!input || !output) {
    return false;
  }
  if (output->capacity < input->size) {
    const size_t allocation_size =
      input->size * sizeof(firebot_msgs__msg__FireResult);
    rcutils_allocator_t allocator = rcutils_get_default_allocator();
    firebot_msgs__msg__FireResult * data =
      (firebot_msgs__msg__FireResult *)allocator.reallocate(
      output->data, allocation_size, allocator.state);
    if (!data) {
      return false;
    }
    // If reallocation succeeded, memory may or may not have been moved
    // to fulfill the allocation request, invalidating output->data.
    output->data = data;
    for (size_t i = output->capacity; i < input->size; ++i) {
      if (!firebot_msgs__msg__FireResult__init(&output->data[i])) {
        // If initialization of any new item fails, roll back
        // all previously initialized items. Existing items
        // in output are to be left unmodified.
        for (; i-- > output->capacity; ) {
          firebot_msgs__msg__FireResult__fini(&output->data[i]);
        }
        return false;
      }
    }
    output->capacity = input->size;
  }
  output->size = input->size;
  for (size_t i = 0; i < input->size; ++i) {
    if (!firebot_msgs__msg__FireResult__copy(
        &(input->data[i]), &(output->data[i])))
    {
      return false;
    }
  }
  return true;
}
