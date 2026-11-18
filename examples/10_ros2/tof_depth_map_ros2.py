#!/usr/bin/env python3
r"""
Example project 10b — The depth map on ROS 2 (VL53L8CH / VL53L8CX time-of-flight matrix).

Example project 4 with ROS in the middle: the depz_sensors node owns the board
and publishes every frame as a sensor_msgs/Image; this program subscribes and
prints the map as text, with the number to hold a tape against.

    ros2 run depz_sensor_examples tof_depth_map_ros2.py \
        --ros-args -p topic:=/depz/vl53l8ch_xxxx/depth

Every `every`-th frame (15 by default: once a second at 15 frames a second):

    vl53l8ch_xxxx: centre 2x2 0.011 m, usable zones 55 of 64
       --     --     --    0.00   0.01   0.01   0.02   0.02
       ...

The image is not a picture: it is 32FC1, one 32-bit float per zone, the
distance in metres. The node has read the validity flag of every zone already —
a zone without a usable reading is NaN, printed `--` and left out of the
centre. Rows are in the sensor's own zone order, zone 0 first; example project
4 measures how that grid lies against the scene.

Any multizone DEPZ sensor publishes the same message, so this runs unchanged
on a VL53L5CX, a VL53L7 or a TMF8829, at whatever grid the node was given.
"""

import math
import signal
import struct

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image


def zones_of(msg: Image):
    """Rows of distances in metres (NaN: no usable reading) of a 32FC1 image, or None."""
    if msg.encoding != '32FC1' or len(msg.data) < msg.height * msg.step:
        return None
    order = '>' if msg.is_bigendian else '<'
    return [list(struct.unpack_from(f'{order}{msg.width}f', msg.data, row * msg.step))
            for row in range(msg.height)]


def centre_of(rows):
    """Mean of the four middle zones that have a reading, or NaN without one."""
    r, c = len(rows) // 2, len(rows[0]) // 2
    middle = [v for row in rows[r - 1:r + 1] for v in row[c - 1:c + 1] if not math.isnan(v)]
    return sum(middle) / len(middle) if middle else math.nan


class TofDepthMap(Node):

    def __init__(self):
        super().__init__('depz_tof_depth_map')
        topic = self.declare_parameter('topic', '/depz/depth/depth').value
        self.every = max(1, self.declare_parameter('every', 15).value)
        self.count = 0
        # The QoS the node publishes with: best effort, a short queue.
        self.create_subscription(Image, topic, self.on_image, qos_profile_sensor_data)
        self.get_logger().info(f'listening on {topic}')

    def on_image(self, msg: Image):
        self.count += 1
        if (self.count - 1) % self.every:  # the first frame, then every `every`-th
            return
        rows = zones_of(msg)
        if rows is None:
            self.get_logger().warning(f'{msg.header.frame_id}: not a 32FC1 depth image')
            return
        usable = sum(not math.isnan(v) for row in rows for v in row)
        centre = centre_of(rows)
        reading = 'no usable reading' if math.isnan(centre) else f'{centre:.3f} m'
        grid = '\n'.join(' '.join('   -- ' if math.isnan(v) else f'{v:6.2f}' for v in row)
                         for row in rows)
        self.get_logger().info(
            f'{msg.header.frame_id}: centre 2x2 {reading}, '
            f'usable zones {usable} of {msg.width * msg.height}\n{grid}')


def main():
    rclpy.init()
    node = TofDepthMap()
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
