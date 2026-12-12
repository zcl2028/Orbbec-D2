cmake_minimum_required(VERSION 3.16)
project(orbbec_d2_camera)

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(rcl_interfaces REQUIRED)
find_package(sensor_msgs REQUIRED)

# Keep the dedicated OpenNI driver private to this executable.
set(D2_SDK "${CMAKE_CURRENT_SOURCE_DIR}/../../vendor/d2" CACHE PATH "D2 runtime directory")
foreach(item include/d2sdk.h lib/libd2sdk.so lib/libOpenNI2.so lib/OpenNI.ini
             lib/OpenNI2/Drivers/liborbbec.so lib/OpenNI2/Drivers/orbbec.ini)
  if(NOT EXISTS "${D2_SDK}/${item}")
    message(FATAL_ERROR "Missing ${D2_SDK}/${item}. Set -DD2_SDK to a built D2 runtime.")
  endif()
endforeach()

add_executable(d2_node src/d2_node.cpp)
target_compile_features(d2_node PRIVATE cxx_std_17)
target_compile_options(d2_node PRIVATE -Wall -Wextra -Wpedantic)
ament_target_dependencies(d2_node rclcpp rcl_interfaces sensor_msgs)
target_include_directories(d2_node PRIVATE "${D2_SDK}/include")
# Load OpenNI as a direct dependency so the node's private RPATH wins even
# when a different ROS driver supplies libOpenNI2.so in LD_LIBRARY_PATH.
add_library(d2_openni SHARED IMPORTED)
set_target_properties(d2_openni PROPERTIES IMPORTED_LOCATION "${D2_SDK}/lib/libOpenNI2.so"
                                           IMPORTED_NO_SONAME TRUE)
target_link_libraries(d2_node "${D2_SDK}/lib/libd2sdk.so" -Wl,--no-as-needed d2_openni -Wl,--as-needed)
target_link_options(d2_node PRIVATE -Wl,--disable-new-dtags)
set_target_properties(d2_node PROPERTIES INSTALL_RPATH "$ORIGIN/sdk")

install(TARGETS d2_node DESTINATION lib/${PROJECT_NAME})
install(DIRECTORY "${D2_SDK}/lib/" DESTINATION lib/${PROJECT_NAME}/sdk)
install(PROGRAMS scripts/d2_viewer scripts/d2_check DESTINATION lib/${PROJECT_NAME})
install(DIRECTORY launch DESTINATION share/${PROJECT_NAME} PATTERN "__pycache__" EXCLUDE)
install(FILES LICENSE DESTINATION share/${PROJECT_NAME})
ament_package()
