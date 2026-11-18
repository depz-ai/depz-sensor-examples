cmake_minimum_required(VERSION 3.16)
project(depz_sensor_examples NONE)

find_package(ament_cmake REQUIRED)

# The examples are single Python files: installed as they are, started with
# `ros2 run depz_sensor_examples <file>`.
install(PROGRAMS
  sr04_ruler_ros2.py
  tof_depth_map_ros2.py
  imu_level_ros2.py
  DESTINATION lib/${PROJECT_NAME})
install(DIRECTORY launch DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  # `colcon test`: the ROS style checks of package.xml (flake8, pep257,
  # xmllint, lint_cmake) on the files above.
  find_package(ament_lint_auto REQUIRED)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
