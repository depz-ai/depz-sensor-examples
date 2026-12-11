# The ruler, the depth map and the spirit level on ROS 2

Three of this repository's example projects with ROS 2 in the middle: the `depz_sensors` node owns the boards and publishes standard `sensor_msgs`, and each program here is one Python file that subscribes to a topic and prints a number you can check.

Hardware used: [Ultrasonic HC-SR04 USB](https://depz.ai/product/ultrasonic-sensor-hc-sr04-usb?utm_source=github&utm_medium=readme&utm_campaign=sensor-sdk&utm_content=10-ros2-hardware), [ToF VL53L8CH USB](https://depz.ai/product/tof-sensor-vl53l8ch-usb?utm_source=github&utm_medium=readme&utm_campaign=sensor-sdk&utm_content=10-ros2-hardware) or [ToF VL53L8CX USB](https://depz.ai/product/tof-sensor-vl53l8cx-usb?utm_source=github&utm_medium=readme&utm_campaign=sensor-sdk&utm_content=10-ros2-hardware), [IMU BNO086 USB](https://depz.ai/product/imu-sensor-bno086-usb?utm_source=github&utm_medium=readme&utm_campaign=sensor-sdk&utm_content=10-ros2-hardware) — any one of them is enough for its own program.

| Program | Topic | Sensor | What it prints |
|---|---|---|---|
| [`sr04_ruler_ros2.py`](./sr04_ruler_ros2.py) | `range` — `sensor_msgs/Range` | HC-SR04, or any DEPZ single-distance sensor | The distance in metres as the mean of 20 readings, strays dropped, with the spread in millimetres — [example project 1](../01_sr04_ruler/) |
| [`tof_depth_map_ros2.py`](./tof_depth_map_ros2.py) | `depth` — `sensor_msgs/Image` | VL53L8CH / VL53L8CX, or any DEPZ multizone sensor | The zone grid in metres, the centre 2×2 to hold a tape against, and how many zones are usable — [example project 4](../04_tof_depth_map/) |
| [`imu_level_ros2.py`](./imu_level_ros2.py) | `imu` — `sensor_msgs/Imu` | BNO086, BNO085 or BNO055 | Pitch, roll and tilt in degrees from gravity alone, and \|g\| as the honesty check — [example project 6](../06_imu_level/) |

- **Runs on:** ROS 2 Jazzy (Ubuntu 24.04) and ROS 2 Lyrical (Ubuntu 26.04)
- **What you get:** how a ROS program reads a DEPZ sensor — the QoS to subscribe with, `+inf` and `NaN` in a distance, the floats inside a depth image, the covariance that says "not measured yet".

**Status:** run on 2026-11-18 on ROS 2 Jazzy with live boards, the node built from the public SDK repository's 1.0.0 as the quick start below says, against a tape. The ruler: 0.487 m for a wall 0.492 m away (22 °C), spread under 1 mm. The depth map: centre 2×2 0.517 m for a wall 0.515 m away, 64 usable zones of 64; a hand over the top or the left of the field turned up in the top rows or the left columns — the map is as seen from behind the sensor. The level: 1.45° lying flat, and 20.6° between flat and the board on a ruler raised by 101.5 mm over 282 mm, which is 21.1° by the tape — within what a tape read at the ruler's edges can tell (about ±0.3°). On Lyrical the three programs are built and tested on recorded sessions of the same boards.

## Quick start

You need ROS 2 and the DEPZ sensors node, `depz_sensors`, which is part of the DEPZ SDK repository — its page has the full install, the USB permissions and Docker instead of a ROS install: [depz-sensor-sdk/packages/depz-sensor-ros2](https://github.com/depz-ai/depz-sensor-sdk/tree/main/packages/depz-sensor-ros2).

Build the node and the examples into one workspace:

```bash
source /opt/ros/jazzy/setup.bash
git clone https://github.com/depz-ai/depz-sensor-sdk.git ~/depz-sensor-sdk
git clone https://github.com/depz-ai/depz-sensor-examples.git ~/depz-sensor-examples
mkdir -p ~/depz_ws && cd ~/depz_ws
colcon build --base-paths ~/depz-sensor-sdk/packages/depz-sensor-ros2 ~/depz-sensor-examples/examples/10_ros2
source install/setup.bash
```

Start the node. It finds every DEPZ board on USB and prints the name it gave each one — the name is in the board's topics:

```bash
ros2 launch depz_sensors sensors.launch.py
```

In a second terminal (`source /opt/ros/jazzy/setup.bash` and `source ~/depz_ws/install/setup.bash` first), look up the topics and run the program of your board on its topic:

```bash
ros2 topic list
ros2 run depz_sensor_examples sr04_ruler_ros2.py --ros-args -p topic:=/depz/hcsr04_umpvob2461/range
ros2 run depz_sensor_examples tof_depth_map_ros2.py --ros-args -p topic:=/depz/vl53l8ch_tmnq8e3prr/depth
ros2 run depz_sensor_examples imu_level_ros2.py --ros-args -p topic:=/depz/bno086_immrd8mg61/imu
```

`Ctrl+C` quits.

## What they print

The lines below are what the programs printed for recorded sessions of the three boards — the layout is exact, the numbers are those sessions'.

The ruler, one line per 20 readings. One of these twenty was an echo off something nearer, 0.746 m against the wall's 0.98 m, and was dropped before the mean:

```text
hcsr04_umpvob2461: 0.981 m   mean of 19, spread 4.7 mm, 1 stray dropped
```

The depth map, once a second — `--` is a zone without a usable reading. In this session the sensor was almost covered, a centimetre from a surface:

```text
vl53l8cx_tmnq8e3prr: centre 2x2 0.011 m, usable zones 55 of 64
   --     --     --    0.00   0.01   0.01   0.02   0.02
   --     --    0.00   0.01   0.01   0.01   0.02   0.03
   --     --    0.00   0.01   0.01   0.02   0.02   0.02
   --    0.00   0.00   0.01   0.01   0.02   0.02   0.03
   --    0.01   0.01   0.01   0.01   0.02   0.02   0.03
  0.01   0.01   0.01   0.01   0.01   0.02   0.03   0.03
  0.01   0.01   0.01   0.02   0.02   0.02   0.03   0.03
  0.01   0.01   0.02   0.02   0.02   0.02   0.03   0.03
```

The level, four lines a second at the IMU's 100 Hz — here one line per 4 samples of a short session:

```text
bno086_immrd8mg61: pitch  +1.59°  roll  -1.52°  tilt   2.20°   |g| 9.813 m/s²
```

## Parameters

Each program takes its topic as the `topic` parameter, and one number of its own:

| Program | Parameter | Default | What it is |
|---|---|---|---|
| `sr04_ruler_ros2.py` | `window` | `20` | Readings per printed line |
| | `stray_m` | `0.05` | A reading farther than this from the window's median is a stray, metres |
| `tof_depth_map_ros2.py` | `every` | `15` | Print every N-th frame: once a second at the node's 15 frames a second |
| `imu_level_ros2.py` | `window` | `25` | Samples averaged per printed line |

How the sensors themselves run — the ultrasonic period, the ToF grid and frame rate — is the node's business: its parameters are listed on [its page](https://github.com/depz-ai/depz-sensor-sdk/tree/main/packages/depz-sensor-ros2).

## Everything with one command

[`launch/examples.launch.py`](./launch/examples.launch.py) starts the node and the three programs together. Give it the topics without the leading `/`:

```bash
ros2 launch depz_sensor_examples examples.launch.py \
    range_topic:=depz/hcsr04_umpvob2461/range \
    depth_topic:=depz/vl53l8ch_tmnq8e3prr/depth \
    imu_topic:=depz/bno086_immrd8mg61/imu
```

A program whose board is not plugged in simply prints nothing. `namespace:=robot1` moves the node's topics and the programs' subscriptions together; `config:=<file>` hands the node your own parameter file.

## Record a run

ROS has its own recorder. This writes every depth frame into a bag while the node runs:

```bash
ros2 bag record -o run1 /depz/vl53l8ch_tmnq8e3prr/depth
```

`Ctrl+C` ends the recording. Later, with no board and no node, the bag plays the frames back onto the same topic, and the depth map program reads them as if they were live:

```bash
ros2 run depz_sensor_examples tof_depth_map_ros2.py --ros-args -p topic:=/depz/vl53l8ch_tmnq8e3prr/depth
ros2 bag play run1        # in a second terminal
```

## What a ROS program has to know about these topics

- **Subscribe with `qos_profile_sensor_data`.** The node publishes best effort with a short queue, as sensor drivers do; a subscription with ROS's default, reliable QoS does not match it and gets nothing.
- **A `Range` carries three answers in one float.** A distance, `+inf` for "nothing in range" and `NaN` for "the sensor rejected this one". Averaging without telling them apart gives `inf` or `nan`.
- **The depth image is not a picture.** It is `32FC1`: one 32-bit float per zone, metres, `NaN` for a zone without a usable reading — the node has read the sensor's validity flags already. Rows are in the sensor's own zone order; [example project 4](../04_tof_depth_map/) measures how that grid lies against the scene.
- **`linear_acceleration` includes gravity,** which is what makes a level possible. The first messages of a BNO086 carry no acceleration yet, and the message says so with `-1` in its covariance.

## Documentation

The node — install, every topic and parameter, several boards, aliases, RViz: [depz-sensor-sdk/packages/depz-sensor-ros2](https://github.com/depz-ai/depz-sensor-sdk/tree/main/packages/depz-sensor-ros2).

The complete programs: [`sr04_ruler_ros2.py`](./sr04_ruler_ros2.py), [`tof_depth_map_ros2.py`](./tof_depth_map_ros2.py), [`imu_level_ros2.py`](./imu_level_ros2.py).
