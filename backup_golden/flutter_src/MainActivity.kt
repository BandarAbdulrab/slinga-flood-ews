package id.uinsaizu.k5.slinga_flood_ews

import android.media.AudioManager
import android.media.ToneGenerator
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
    private val channelName = "id.uinsaizu.k5.slinga_flood_ews/alert"

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, channelName)
            .setMethodCallHandler { call, result ->
                if (call.method == "playAlarm") {
                    try {
                        val tg = ToneGenerator(AudioManager.STREAM_ALARM, 90)
                        tg.startTone(ToneGenerator.TONE_CDMA_ALERT_CALL_GUARD, 600)
                        result.success(true)
                    } catch (e: Exception) {
                        result.error("TONE_ERR", e.message, null)
                    }
                } else {
                    result.notImplemented()
                }
            }
    }
}