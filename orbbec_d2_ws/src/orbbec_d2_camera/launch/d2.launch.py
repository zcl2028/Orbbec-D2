"""Run the D2 driver and an optional subscriber for desktop viewing."""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, Shutdown
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('preview', default_value='false',
                              description='Display depth in a local OpenCV window'),
        DeclareLaunchArgument('enable_ir', default_value='false',
                              description='Also publish the infrared stream'),
        Node(package='orbbec_d2_camera', executable='d2_node', output='screen',
             parameters=[{'enable_ir': ParameterValue(LaunchConfiguration('enable_ir'),
                                                       value_type=bool)}],
             on_exit=[Shutdown(reason='Camera node stopped')]),
        Node(package='orbbec_d2_camera', executable='d2_viewer', output='screen',
             condition=IfCondition(LaunchConfiguration('preview')),
             on_exit=[Shutdown(reason='Viewer closed')]),
    ])
