#!/usr/bin/env python3
"""
Example project 10c — A spirit level on ROS 2 (BNO086 IMU, or a BNO055 / BNO085).

Example project 6 with ROS in the middle: the depz_sensors node owns the board
and publishes sensor_msgs/Imu; this program subscribes and reads the tilt off
the one thing an IMU knows for free — which way is down.

    ros2 run depz_sensor_examples imu_level_ros2.py --ros-args -p topic:=/depz/bno086_xxxx/imu

One line per `window` samples (25 by default: four lines a second at 100 Hz):

    bno086_xxxx: pitch  +1.59°  roll  -1.52°  tilt   2.20°   |g| 9.813 m/s²

The message's `linear_acceleration` includes gravity: at rest it is the push of
the table, about 9.8 m/s² pointing up, and tipping the board swings that vector
in the board's own axes. pitch — the +Y edge up is positive; roll — the +X
edge up is positive; tilt — the angle between the board's +Z and up. The
quaternion in the same message is not used: that is example project 7.

|g| is printed because it is the honesty check: it should be 9.807 whatever
the pose, and how far it is off says how far the angles may be.
The first messages of a BNO085 / BNO086 carry no acceleration yet — the
message marks that with -1 in its covariance — and are skipped.
"""

import math
import signal

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Imu


def level(x, y, z):
    """(pitch, roll, tilt in degrees, |g| in m/s²) of one gravity vector."""
    g = math.sqrt(x * x + y * y + z * z)
    return (math.degrees(math.atan2(y, z)), math.degrees(math.atan2(x, z)),
            math.degrees(math.acos(max(-1.0, min(1.0, z / g)))), g)


class ImuLevel(Node):

    def __init__(self):
        super().__init__('depz_imu_level')
        topic = self.declare_parameter('topic', '/depz/imu/imu').value
        self.window = max(1, self.declare_parameter('window', 25).value)
        self.samples = []  # the (x, y, z) of the window being filled, m/s²
        # The QoS the node publishes with: best effort, a short queue.
        self.create_subscription(Imu, topic, self.on_imu, qos_profile_sensor_data)
        self.get_logger().info(f'listening on {topic}')

    def on_imu(self, msg: Imu):
        if msg.linear_acceleration_covariance[0] < 0:  # -1: no acceleration in this message
            return
        a = msg.linear_acceleration
        self.samples.append((a.x, a.y, a.z))
        if len(self.samples) < self.window:
            return
        # Averaging the vectors, then one angle: steadier than averaging angles.
        x, y, z = (sum(axis) / len(self.samples) for axis in zip(*self.samples))
        self.samples = []
        if x == 0.0 and y == 0.0 and z == 0.0:
            self.get_logger().info(f'{msg.header.frame_id}: no gravity to read — in free fall?')
            return
        pitch, roll, tilt, g = level(x, y, z)
        self.get_logger().info(
            f'{msg.header.frame_id}: pitch {pitch:+6.2f}°  roll {roll:+6.2f}°  '
            f'tilt {tilt:6.2f}°   |g| {g:.3f} m/s²')


def main():
    rclpy.init()
    node = ImuLevel()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass  # Ctrl+C: which of the two comes depends on how the program was started
    finally:
        # A second Ctrl+C must not break the clean-up: in a terminal `ros2 launch`
        # passes on the one the program got from the keyboard already.
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
