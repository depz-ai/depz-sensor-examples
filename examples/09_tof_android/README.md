# Show an 8×8 depth map on an Android phone (VL53L5CX / VL53L7CH / VL53L8CH / VL53L8CX over USB)

The depth map of [example project 4](../04_tof_depth_map/) with the laptop taken away: the board hangs on the phone's USB port, and one Kotlin file lists the attached DEPZ boards, shows the 64 distances live and records them into a dataset file.

Hardware used: [ToF VL53L8CH USB](https://depz.ai/product/tof-sensor-vl53l8ch-usb?utm_source=github&utm_medium=readme&utm_campaign=sensor-sdk&utm_content=09-tof-android-hardware), [ToF VL53L8CX USB](https://depz.ai/product/tof-sensor-vl53l8cx-usb?utm_source=github&utm_medium=readme&utm_campaign=sensor-sdk&utm_content=09-tof-android-hardware), [ToF VL53L7CH USB](https://depz.ai/product/tof-sensor-vl53l7ch-usb?utm_source=github&utm_medium=readme&utm_campaign=sensor-sdk&utm_content=09-tof-android-hardware) or [ToF VL53L5CX USB](https://depz.ai/product/tof-sensor-vl53l5cx-usb?utm_source=github&utm_medium=readme&utm_campaign=sensor-sdk&utm_content=09-tof-android-hardware), and an Android phone or board computer with a USB host port — a phone needs an OTG adapter (USB-C to USB-A).

- **Sensor:** VL53L5CX / VL53L7CH / VL53L8CH / VL53L8CX time-of-flight matrix — the app streams the first of them it finds
- **Runs on:** Android 12 or newer
- **What you get:** the three things an app does with a DEPZ board — list, stream, record — in one file of 400 lines, most of them the screen.

**Status:** run on a Samsung Galaxy A35 (Android 16) with a VL53L8CH, a VL53L5CX and a VL53L7CH on a powered USB hub, against a wall at about 0.97 m by tape: centre 2×2 read 1.003–1.006 m (L8CH), 0.987–1.010 m (L5CX), 0.971–0.989 m (L7CH); usable zones 61–63 of 64 on the L8CH, 39–58 on the other two, which flag more zones as unreliable at 15 frames a second. A hand over the top or the left half of the field turned the top rows or the left columns of the map red on all three: the map is as seen from behind the sensor. A 5-second recording held 75 frames (15 a second) and opened in the Python SDK. The VL53L8CX was not run.

## Quick start

Install [Android Studio](https://developer.android.com/studio), then:

```bash
git clone https://github.com/depz-ai/depz-sensor-examples.git
```

Open the folder `depz-sensor-examples/examples/09_tof_android` in Android Studio (**File → Open**), wait for the Gradle sync, plug the phone in with USB debugging on and press **Run**.

Without Android Studio — a JDK 17 or newer and the Android SDK (`ANDROID_HOME` set; platform 35, build-tools 35):

```bash
cd depz-sensor-examples/examples/09_tof_android
./gradlew :app:assembleDebug
adb install -r app/build/outputs/apk/debug/app-debug.apk
adb shell am start -n ai.depz.examples.tof/.TofDepthMapActivity
```

Then unplug the computer and plug the board into the phone. A phone has one USB port, and the board takes it: to keep `adb` while the board is attached, use Android's wireless debugging.

The app asks for access to the board in a system dialog — once per plug. The next seconds are silent: the sensor boots with no firmware of its own, and ~84 KB of it is pushed over USB before ranging can start. Then the map appears.

## What is on the screen

- **DEPZ boards on USB** — every attached DEPZ board: its model, its USB id and, once access is allowed, its serial number. The list follows the boards plugged in and out.
- **The map** — 64 tiles, the distance of each zone in metres and as a colour on a fixed scale: warm is close (0.10 m), cool is far (2.50 m). A zone with nothing usable to report stays an empty tile.
- **centre 2×2** — the mean of the four middle zones in metres: the number to hold a tape against.
- **usable zones** — how many of the 64 carry a reading the sensor itself calls valid.
- **Record** — starts a recording; **Stop and save** ends it and shows where the file is.

## The three calls

Everything about the sensor — the protocol, the firmware upload, decoding a frame — is the SDK's. The program is what is left ([`TofDepthMapActivity.kt`](./app/src/main/kotlin/ai/depz/examples/tof/TofDepthMapActivity.kt)):

```kotlin
// 1. list: the attached boards, again whenever one is plugged in or out
DepzAndroid.devices(context).collect { boards -> showBoards(boards) }

// 2. stream: open asks for the USB permission and returns the board's sensor family
val tof = DepzAndroid.open(context, board) as Vl53l8Sensor
tof.init()                                               // uploads the sensor's firmware
tof.configure(resolution = 64, rangingFrequencyHz = 15)
tof.start()
tof.frames.collect { frame -> show(frame) }              // until the board is unplugged

// 3. record: every frame from now on into a dataset file
val recording = tof.record(File(filesDir, "run.depzdata").outputStream())
val records = recording.closeAndWait()                   // the file is complete
```

Two things from example project 4 are done by hand, because they are facts about the sensor and not about the phone:

- **The validity flag.** A zone with nothing to reflect off still reports a number. Only target status 5 or 9 is a reading; everything else is left as a hole.
- **The grid's orientation.** The zones arrive turned a quarter turn against the scene; the program turns them back the way example project 4 measured, so that the top row of the map is the top of the field as seen from behind the sensor.

The SDK comes from Maven Central — one line in [`app/build.gradle.kts`](./app/build.gradle.kts), no manifest entry, no native code:

```kotlin
implementation("io.github.depz-ai:depz-sensor-sdk-android:1.0.0")
```

## Get the recording off the phone

The file is a `.depzdata` dataset, the same format the desktop SDKs write. The app shows the command for the file it just saved:

```bash
adb exec-out run-as ai.depz.examples.tof cat files/tof-20261113-101500.depzdata > tof-20261113-101500.depzdata
```

Open it in the web viewer — [sensor-viewer.depz.ai](https://sensor-viewer.depz.ai/?utm_source=github&utm_medium=readme&utm_campaign=sensor-viewer&utm_content=09-tof-android-viewer) — or read it with the Python SDK of this repository's other projects:

```python
from depz_sensor_sdk import DatasetReader

for record in DatasetReader("tof-20261113-101500.depzdata"):
    print(record.device_id, record.kind, record.t_host_us)
```

## If the board is not listed

- **The phone is not a USB host.** A phone's port becomes one only through an OTG adapter; without it Android lists no USB device at all.
- **Power.** The board is fed by the phone's port. Several boards need a hub with its own power supply.
- **The permission was refused.** Android asks once per plug: unplug the board and plug it in again.

## Documentation

The Android SDK's own pages — install, the guide, every sensor family, the Java API — are in the SDK repository: [depz-sensor-sdk/packages/depz-sensor-sdk-android](https://github.com/depz-ai/depz-sensor-sdk/tree/main/packages/depz-sensor-sdk-android).

The complete program: [`TofDepthMapActivity.kt`](./app/src/main/kotlin/ai/depz/examples/tof/TofDepthMapActivity.kt).
