"""
The DEPZ sensors node and the three example projects, started by one command.

    ros2 launch depz_sensor_examples examples.launch.py \
        range_topic:=depz/hcsr04_xxxx/range \
        depth_topic:=depz/vl53l8ch_xxxx/depth \
        imu_topic:=depz/bno086_xxxx/imu

The node prints the name it gave each board when it starts; the defaults are
the names of depz_sensors' own aliases example (`front`, `depth`, `imu`):
pass `config:=<your yaml>` with your boards' serial numbers to use them. The
topic names have no leading `/`: they are inside `namespace`, as the node's
topics are. An example whose board is not plugged in simply prints nothing.
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    sensors = get_package_share_directory('depz_sensors')
    namespace = LaunchConfiguration('namespace')

    def example(executable, topic):
        return Node(package='depz_sensor_examples', executable=executable, namespace=namespace,
                    parameters=[{'topic': LaunchConfiguration(topic)}],
                    output='screen', emulate_tty=True)

    return LaunchDescription([
        DeclareLaunchArgument('config',
                              default_value=os.path.join(sensors, 'config', 'sensors.yaml'),
                              description="YAML file with the sensors node's parameters"),
        DeclareLaunchArgument('namespace', default_value='',
                              description='ROS namespace in front of every topic'),
        DeclareLaunchArgument('range_topic', default_value='depz/front/range',
                              description='sensor_msgs/Range topic for sr04_ruler_ros2.py'),
        DeclareLaunchArgument('depth_topic', default_value='depz/depth/depth',
                              description='sensor_msgs/Image topic for tof_depth_map_ros2.py'),
        DeclareLaunchArgument('imu_topic', default_value='depz/imu/imu',
                              description='sensor_msgs/Imu topic for imu_level_ros2.py'),
        # The sensors node, exactly as `ros2 launch depz_sensors sensors.launch.py` starts it.
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(sensors, 'launch', 'sensors.launch.py')),
            launch_arguments={'config': LaunchConfiguration('config'),
                              'namespace': namespace}.items()),
        example('sr04_ruler_ros2.py', 'range_topic'),
        example('tof_depth_map_ros2.py', 'depth_topic'),
        example('imu_level_ros2.py', 'imu_topic'),
    ])
