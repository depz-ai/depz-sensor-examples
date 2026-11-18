package ai.depz.examples.tof

import ai.depz.sensor.android.DepzAndroid
import ai.depz.sensor.android.DepzRecording
import ai.depz.sensor.android.DepzSensor
import ai.depz.sensor.android.DepzUsbDevice
import ai.depz.sensor.android.UsbPermissionDeniedException
import ai.depz.sensor.android.Vl53l8Sensor
import ai.depz.sensor.devices.DepzException
import ai.depz.sensor.devices.DeviceLostException
import ai.depz.sensor.sensors.vl53l8.Vl53l8Frame
import android.app.Activity
import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.os.Bundle
import android.util.Log
import android.view.View
import android.view.WindowManager
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import java.io.File
import java.time.LocalDateTime
import java.time.format.DateTimeFormatter
import java.util.Locale
import kotlin.math.min
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.asCoroutineDispatcher
import kotlinx.coroutines.cancel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.mapNotNull
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/*
 * Example project 9 — The depth map on a phone (VL53L5CX / VL53L7CH / VL53L8CH / VL53L8CX time-of-flight matrix, Android).
 *
 * Example project 4 with the laptop taken away: the board hangs on the phone's USB port, and the
 * phone lists the attached DEPZ boards, shows the 8x8 depth map live and records it into a
 * dataset file that the desktop SDKs and the web viewer open.
 *
 * The whole program is this file, and it does three things with the DEPZ Android SDK:
 *
 *   list     DepzAndroid.devices()   the attached boards, again whenever one is plugged in or out
 *   stream   DepzAndroid.open()      asks for the USB permission and returns the board as the
 *                                    class of its sensor family; its frames are a Kotlin Flow
 *   record   sensor.record()         every frame from now on into a .depzdata file
 *
 * Everything that has to do with the sensor itself — the protocol, the firmware upload, decoding
 * a frame — is the SDK's. What is left here is what example 4 is about: read the validity flag
 * of every zone, put the grid the right way up, and show distances in metres.
 */

private const val TAG = "DEPZ"

private const val SIDE = 8            // 8x8 zones — the full resolution of this sensor
private const val ZONES = SIDE * SIDE
private const val RANGING_HZ = 15     // the maximum at 8x8; 4x4 can go to 60

// The colour scale of example 4: fixed, so that a colour means the same distance in every frame.
private const val SCALE_NEAR_M = 0.10
private const val SCALE_FAR_M = 2.50

// Near to far: warm is close, cool is far.
private val RAMP = intArrayOf(
    Color.rgb(214, 69, 65),
    Color.rgb(232, 154, 58),
    Color.rgb(206, 205, 80),
    Color.rgb(86, 170, 130),
    Color.rgb(60, 110, 190),
)
private val COLOR_VOID = Color.rgb(232, 230, 226)   // a zone with no usable reading

/** True for the boards this example streams: the 8x8 ToF family, told by the USB product id. */
private fun isDepthBoard(board: DepzUsbDevice): Boolean =
    board.modelHint?.let { it.startsWith("vl53l5") || it.startsWith("vl53l7") || it.startsWith("vl53l8") } ?: false

/**
 * ST treats target status 5 and 9 as the readings you may use. A zone with nothing to reflect
 * off still carries a number — a zero, or a plausible two metres — and only this byte says that
 * the number means nothing.
 */
private fun usable(targetStatus: Int): Boolean = targetStatus == 5 || targetStatus == 9

/**
 * The frame as a map in metres, row by row from the top left as seen from behind the sensor
 * looking where it looks; NaN for a zone without a usable reading.
 *
 * The zones do not arrive in that order: zone 0 sits at the sensor die's own corner, and the raw
 * grid is the scene turned a quarter turn. Example 4 measured that on the bench (a doorway on
 * the right of a wall put its empty zones into raw row 0) and turns the grid once clockwise;
 * this is the same turn.
 */
internal fun depthMapMetres(frame: Vl53l8Frame): DoubleArray {
    val map = DoubleArray(ZONES) { Double.NaN }
    if (frame.resolution() != ZONES) return map
    for (row in 0 until SIDE) {
        for (column in 0 until SIDE) {
            val raw = (SIDE - 1 - column) * SIDE + row   // one clockwise quarter turn
            if (usable(frame.targetStatus()[raw])) map[row * SIDE + column] = frame.distanceMm()[raw] / 1000.0
        }
    }
    return map
}

/** The mean of the four middle zones that have a reading — the number to hold a tape against. NaN without one. */
internal fun centreMetres(map: DoubleArray): Double {
    val middle = listOf(3 * SIDE + 3, 3 * SIDE + 4, 4 * SIDE + 3, 4 * SIDE + 4).map { map[it] }.filterNot { it.isNaN() }
    return if (middle.isEmpty()) Double.NaN else middle.average()
}

/** The colour of a distance on the fixed scale. */
internal fun rampColor(metres: Double): Int {
    val position = ((metres - SCALE_NEAR_M) / (SCALE_FAR_M - SCALE_NEAR_M)).coerceIn(0.0, 1.0) * (RAMP.size - 1)
    val index = min(position.toInt(), RAMP.size - 2)
    val t = position - index
    fun mix(a: Int, b: Int) = (a + (b - a) * t).toInt()
    val from = RAMP[index]
    val to = RAMP[index + 1]
    return Color.rgb(
        mix(Color.red(from), Color.red(to)),
        mix(Color.green(from), Color.green(to)),
        mix(Color.blue(from), Color.blue(to)),
    )
}

private fun metresText(metres: Double): String = String.format(Locale.ROOT, "%.3f m", metres)

class TofDepthMapActivity : Activity() {
    private lateinit var boardList: TextView
    private lateinit var status: TextView
    private lateinit var map: DepthMapView
    private lateinit var reading: TextView
    private lateinit var recordButton: Button
    private lateinit var recordLine: TextView

    /** Everything runs here, on the main thread: the SDK's `suspend` functions do not block it. */
    private var scope: CoroutineScope? = null

    /** The attached DEPZ boards, as `DepzAndroid.devices` last told them. */
    private val attached = MutableStateFlow<List<DepzUsbDevice>>(emptyList())

    /** The ToF board while it ranges: what the Record button records. */
    private var sensor: Vl53l8Sensor? = null
    private var recording: DepzRecording? = null
    private var recordingFile: File? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(screen())
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)   // a measurement, not a screensaver
        // The main thread as a coroutine dispatcher, from Android's own executor: the SDK brings
        // kotlinx-coroutines-core, which has no Dispatchers.Main of its own.
        val scope = CoroutineScope(SupervisorJob() + mainExecutor.asCoroutineDispatcher()).also { this.scope = it }

        // 1. List the boards. The flow gives the list at once and again on every plug and unplug.
        scope.launch {
            DepzAndroid.devices(this@TofDepthMapActivity).collect { boards ->
                attached.value = boards
                showBoards(boards)
            }
        }

        // 2. Stream the first ToF board, for as long as it stays plugged in; then wait for the next.
        scope.launch {
            while (true) {
                if (attached.value.none(::isDepthBoard)) {
                    say("No ToF board attached. Plug a VL53L5CX, VL53L7CH, VL53L8CH or VL53L8CX into the USB port.")
                }
                val board = attached.mapNotNull { boards -> boards.firstOrNull(::isDepthBoard) }.first()
                stream(board)
                // However that ended — unplugged, permission refused, a failure — this USB device
                // is not tried again: a board plugged in again is a new device, and gets a new try.
                attached.first { boards -> boards.none { it.deviceName == board.deviceName } }
            }
        }
    }

    override fun onDestroy() {
        // Cancels the stream; its `finally` still stops the sensor, saves the recording and closes the board.
        scope?.cancel()
        super.onDestroy()
    }

    /** One connection of [board]: from the permission dialog to the unplugging that ends it. */
    private suspend fun stream(board: DepzUsbDevice) {
        say(
            if (DepzAndroid.hasPermission(this, board)) "Opening ${board.modelHint}…"
            else "Allow access to ${board.modelHint} in the dialog.",
        )
        val opened: DepzSensor = try {
            DepzAndroid.open(this, board)   // shows the system's USB permission dialog when needed
        } catch (e: UsbPermissionDeniedException) {
            say("USB permission refused. Unplug the board and plug it in again to be asked again.")
            return
        } catch (e: DepzException) {
            say("The board did not open: ${e.message}")
            return
        }
        try {
            showBoards(DepzAndroid.discover(this))   // with the permission the serial number is readable
            val tof = opened as? Vl53l8Sensor
            if (tof == null) {
                say("${board.modelHint} answered as ${opened.device.javaClass.simpleName}, not as an 8x8 ToF sensor.")
                return
            }
            // The sensor boots with no firmware of its own: ~84 KB of it goes over USB first.
            say("Uploading the sensor's firmware…")
            tof.init()
            tof.configure(resolution = ZONES, rangingFrequencyHz = RANGING_HZ)
            tof.start()
            sensor = tof
            recordButton.isEnabled = true
            say("Ranging: ${SIDE}x$SIDE zones, $RANGING_HZ frames a second.")
            // Runs until the board is unplugged (DeviceLostException) or this coroutine is cancelled.
            tof.frames.collect(::show)
        } catch (e: DeviceLostException) {
            say("The board was unplugged.")
        } catch (e: DepzException) {
            Log.e(TAG, "the board failed", e)
            say("The board failed: ${e.message}")
        } finally {
            // Also when the app is closing: leave the board silent and released, the file complete.
            withContext(NonCancellable) {
                sensor = null
                recordButton.isEnabled = false
                if (opened is Vl53l8Sensor && opened.lost == null) runCatching { opened.stop() }
                saveRecording()
                runCatching { opened.closeAndWait() }
            }
        }
    }

    private fun show(frame: Vl53l8Frame) {
        val metres = depthMapMetres(frame)
        map.show(metres)
        val centre = centreMetres(metres)
        val usableZones = metres.count { !it.isNaN() }
        reading.text =
            (if (centre.isNaN()) "centre 2×2   —   no usable reading in the middle" else "centre 2×2   ${metresText(centre)}") +
            "\nusable zones   $usableZones of $ZONES"
        recording?.let { recordLine.text = "Recording: ${it.recordsWritten} records → ${recordingFile?.name}" }
    }

    /** 3. Record: every frame from now on goes into a dataset file, beside the map on the screen. */
    private suspend fun startRecording() {
        val tof = sensor ?: return
        val file = File(filesDir, "tof-${STAMP.format(LocalDateTime.now())}.depzdata")
        try {
            // The stream is the recording's from this call on: it closes it, also on a failure.
            val output = withContext(Dispatchers.IO) { file.outputStream() }
            recording = tof.record(output, note = "depz-sensor-examples 09_tof_android")
            recordingFile = file
            recordButton.text = "Stop and save"
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            Log.e(TAG, "recording failed", e)
            withContext(Dispatchers.IO) { file.delete() }
            recordLine.text = "Recording failed: ${e.message}"
        }
    }

    /** Ends the recording, if one runs, and says where the file is and how to get it off the phone. */
    private suspend fun saveRecording() {
        val running = recording ?: return
        val file = recordingFile
        recording = null
        recordingFile = null
        recordButton.text = "Record"
        try {
            val records = running.closeAndWait()   // the file is complete when this returns
            recordLine.text = "Saved $records records: ${file?.path}\n\n" +
                "adb exec-out run-as $packageName cat files/${file?.name} > ${file?.name}"
            Log.i(TAG, "recorded $records records to ${file?.path}")
        } catch (e: Exception) {
            Log.e(TAG, "saving ${file?.path} failed", e)
            recordLine.text = "Saving ${file?.name} failed: ${e.message}"
        }
    }

    private fun showBoards(boards: List<DepzUsbDevice>) {
        boardList.text = if (boards.isEmpty()) {
            "No DEPZ board attached."
        } else {
            boards.joinToString("\n") { board ->
                // Android hides a board's serial number until the app holds its USB permission.
                "${board.modelHint ?: "DEPZ board"}   USB %04X:%04X   ".format(board.vendorId, board.productId) +
                    (board.serial?.let { "serial $it" } ?: "serial hidden until access is allowed")
            }
        }
    }

    private fun say(text: String) {
        status.text = text
        Log.i(TAG, text)
    }

    private fun screen(): View {
        val pad = (16 * resources.displayMetrics.density).toInt()
        boardList = TextView(this).apply { textSize = 14f }
        status = TextView(this).apply {
            textSize = 16f
            setPadding(0, pad, 0, pad)
        }
        map = DepthMapView(this)
        reading = TextView(this).apply {
            textSize = 20f
            setPadding(0, pad, 0, pad)
        }
        recordButton = Button(this).apply {
            text = "Record"
            isEnabled = false   // until the sensor ranges
            setOnClickListener {
                scope?.launch {
                    isEnabled = false   // one tap, one action
                    if (recording == null) startRecording() else saveRecording()
                    isEnabled = sensor != null
                }
            }
        }
        recordLine = TextView(this).apply {
            textSize = 13f
            setTextIsSelectable(true)   // the adb command can be copied
            setPadding(0, pad / 2, 0, 0)
        }
        val column = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(pad, pad, pad, pad)
            addView(TextView(context).apply {
                text = "DEPZ boards on USB"
                textSize = 18f
            })
            addView(boardList)
            addView(status)
            addView(map)
            addView(reading)
            addView(recordButton)
            addView(recordLine)
        }
        return ScrollView(this).apply {
            fitsSystemWindows = true   // Android 15+ draws the app under the system bars
            addView(column)
        }
    }

    private companion object {
        val STAMP: DateTimeFormatter = DateTimeFormatter.ofPattern("yyyyMMdd-HHmmss")
    }
}

/**
 * The 64 measurements as tiles: the distance as a colour and as a number in metres. A zone
 * without a usable reading stays an empty tile — a hole is left a hole, not painted over.
 */
private class DepthMapView(context: Context) : View(context) {
    private var metres = DoubleArray(ZONES) { Double.NaN }
    private val density = resources.displayMetrics.density
    private val tile = Paint()
    private val label = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        textAlign = Paint.Align.CENTER
        color = Color.rgb(40, 36, 32)
    }

    fun show(metres: DoubleArray) {
        this.metres = metres
        invalidate()
    }

    /** A square as wide as the screen lets it, up to 420 dp. */
    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        val side = min(MeasureSpec.getSize(widthMeasureSpec), (420 * density).toInt())
        setMeasuredDimension(side, side)
    }

    override fun onDraw(canvas: Canvas) {
        val cell = width.toFloat() / SIDE
        label.textSize = cell * 0.27f
        val baseline = (label.descent() + label.ascent()) / 2
        for (zone in 0 until ZONES) {
            val left = (zone % SIDE) * cell
            val top = (zone / SIDE) * cell
            val value = metres[zone]
            tile.color = if (value.isNaN()) COLOR_VOID else rampColor(value)
            canvas.drawRect(left + density, top + density, left + cell - density, top + cell - density, tile)
            if (!value.isNaN()) {
                canvas.drawText(String.format(Locale.ROOT, "%.3f", value), left + cell / 2, top + cell / 2 - baseline, label)
            }
        }
    }
}
