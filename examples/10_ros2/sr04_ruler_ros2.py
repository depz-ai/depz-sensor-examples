#!/usr/bin/env python3
"""
Example project 10a — An honest ruler on ROS 2 (HC-SR04, or any DEPZ distance sensor).

Example project 1 with ROS in the middle: the depz_sensors node owns the board
and publishes every reading as a sensor_msgs/Range; this program subscribes and
does what the ruler did — it does not believe a single reading.

    ros2 run depz_sensor_examples sr04_ruler_ros2.py --ros-args -p topic:=/depz/hcsr04_xxxx/range

One line per `window` readings (20 by default):

    hcsr04_xxxx: 0.981 m   mean of 19, spread 4.7 mm, 1 stray dropped

A Range message says three different things in one float, and all three are
handled here: a distance, +inf for "nothing in range" and NaN for "the sensor
rejected this one". Strays — an echo off something else in the 50° cone — are
readings farther than `stray_m` (0.05 m) from the window's median; they are
dropped before the mean, which is why one of them does not move the answer.
"""

import math
import signal
import statistics

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Range


def answer(readings, stray_m):
    """(mean in metres, spread in mm, kept, strays) of one window's distances."""
    median = statistics.median(readings)
    kept = [r for r in readings if abs(r - median) <= stray_m]
    spread_mm = statistics.stdev(kept) * 1000.0 if len(kept) > 1 else 0.0
    return statistics.fmean(kept), spread_mm, len(kept), len(readings) - len(kept)


class Sr04Ruler(Node):

    def __init__(self):
        super().__init__('depz_sr04_ruler')
        topic = self.declare_parameter('topic', '/depz/front/range').value
        self.window = self.declare_parameter('window', 20).value
        self.stray_m = self.declare_parameter('stray_m', 0.05).value
        self.readings = []  # the distances of the window being filled, metres
        self.empty = 0      # its messages without a distance: +inf
        self.rejected = 0   # ... and NaN
        # The QoS the node publishes with: best effort, a short queue.
        self.create_subscription(Range, topic, self.on_range, qos_profile_sensor_data)
        self.get_logger().info(f'listening on {topic}')

    def on_range(self, msg: Range):
        if math.isnan(msg.range):
            self.rejected += 1
        elif math.isinf(msg.range):
            self.empty += 1
        else:
            self.readings.append(msg.range)
        if len(self.readings) + self.empty + self.rejected < self.window:
            return
        name = msg.header.frame_id
        if self.readings:
            mean, spread_mm, kept, strays = answer(self.readings, self.stray_m)
            line = f'{name}: {mean:.3f} m   mean of {kept}, spread {spread_mm:.1f} mm'
            if strays:
                line += f', {strays} stray dropped'
            if self.empty + self.rejected:
                line += f', {self.empty + self.rejected} without a distance'
            self.get_logger().info(line)
        elif self.empty >= self.rejected:
            self.get_logger().info(f'{name}: nothing in range')
        else:
            self.get_logger().info(f'{name}: no valid measurement')
        self.readings = []
        self.empty = self.rejected = 0


def main():
    rclpy.init()
    node = Sr04Ruler()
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
