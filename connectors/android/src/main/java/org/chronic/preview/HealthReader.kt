package org.chronic.preview

import android.app.Activity
import android.content.Context
import android.os.Bundle
import android.widget.TextView
import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.PermissionController
import androidx.health.connect.client.permission.HealthPermission
import androidx.health.connect.client.records.*
import androidx.health.connect.client.request.ReadRecordsRequest
import androidx.health.connect.client.time.TimeRangeFilter
import org.json.JSONArray
import org.json.JSONObject
import java.math.BigDecimal
import java.time.Instant
import java.time.Duration
import kotlin.reflect.KClass

class Rationale : Activity() {
    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        setContentView(TextView(this).apply {
            text = "Synthetic test profile only. Selected measurements are read in the foreground for local review. No writes, uploads or background sync. Revoke access in Health Connect."
        })
    }
}

object HealthReader {
    val types = mapOf("steps" to StepsRecord::class, "weight" to WeightRecord::class,
        "pulse" to HeartRateRecord::class, "sleep" to SleepSessionRecord::class,
        "nutrition" to NutritionRecord::class)

    fun available(context: Context) =
        HealthConnectClient.getSdkStatus(context) == HealthConnectClient.SDK_AVAILABLE

    fun permissions(selected: Set<String>) =
        selected.map { HealthPermission.getReadPermission(types.getValue(it)) }.toSet()

    fun permissionContract() = PermissionController.createRequestPermissionResultContract()

    // Host must explicitly request access first. Only use on synthetic test profiles.
    suspend fun read(context: Context, metric: String, from: Instant, until: Instant): JSONArray {
        require(available(context) && from < until && until <= Instant.now())
        require(Duration.between(from, until) <= Duration.ofDays(1))
        val client = HealthConnectClient.getOrCreate(context)
        val needed = permissions(setOf(metric))
        suspend fun checkGrant() {
            if (!client.permissionController.getGrantedPermissions().containsAll(needed))
                throw SecurityException("Read permission unavailable")
        }
        val result = JSONArray()
        suspend fun <T : Record> page(type: KClass<T>) {
            var token: String? = null
            do {
                checkGrant()
                val data = client.readRecords(ReadRecordsRequest(type,
                    TimeRangeFilter.between(from, until), pageSize = 100, pageToken = token))
                for (r in data.records) {
                    fun add(start: Instant, end: Instant?, value: Number, unit: String, suffix: String = "") {
                        require(result.length() < 500) { "Narrow the requested time range" }
                        val number = BigDecimal(value.toString()).stripTrailingZeros().toPlainString()
                        result.put(JSONObject().put("platform", "android")
                            .put("origin", r.metadata.dataOrigin.packageName)
                            .put("id", r.metadata.id + suffix).put("metric", metric)
                            .put("start", start.toString()).put("end", end?.toString() ?: JSONObject.NULL)
                            .put("recorded", r.metadata.lastModifiedTime.toString())
                            .put("value", number).put("unit", unit))
                    }
                    when (r) {
                        is StepsRecord -> add(r.startTime, r.endTime, r.count, "1")
                        is WeightRecord -> add(r.time, null, r.weight.inKilograms, "kg")
                        is HeartRateRecord -> r.samples.forEachIndexed { i, sample ->
                            if (sample.time >= from && sample.time < until)
                                add(sample.time, null, sample.beatsPerMinute, "/min", "-$i")
                        }
                        is SleepSessionRecord -> add(r.startTime, r.endTime,
                            Duration.between(r.startTime, r.endTime).toMinutes(), "min")
                        is NutritionRecord -> r.energy?.let { add(r.startTime, r.endTime, it.inKilocalories, "kcal") }
                    }
                }
                token = data.pageToken
            } while (token != null)
        }
        page(types.getValue(metric))
        checkGrant()
        return result
    }
}
