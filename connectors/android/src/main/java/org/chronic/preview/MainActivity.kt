package org.chronic.preview

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.view.WindowManager
import android.widget.*
import java.time.Instant
import kotlinx.coroutines.*
import org.json.JSONArray

class MainActivity : Activity() {
    private val work = CoroutineScope(SupervisorJob() + Dispatchers.Main)
    private lateinit var status: TextView
    private lateinit var export: Button
    private lateinit var selector: Spinner
    private var selected = ""
    private var batch: JSONArray? = null
    private val contract by lazy { HealthReader.permissionContract() }

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
        val panel = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(32, 48, 32, 32)
        }
        panel.addView(TextView(this).apply {
            text = "Synthetic Health Connect test only\nUse an isolated test profile. Read the previous 24 hours. No uploads. Sleep is session duration."
            textSize = 18f
        })
        selector = Spinner(this).apply {
            adapter = ArrayAdapter(this@MainActivity, android.R.layout.simple_spinner_dropdown_item,
                HealthReader.types.keys.toList())
        }
        panel.addView(selector)
        val consent = CheckBox(this).apply { text = "This profile contains only synthetic test data" }
        panel.addView(consent)
        status = TextView(this)
        export = Button(this).apply {
            text = "Save reviewed test batch in private app storage"
            isEnabled = false
            setOnClickListener { fetch(true) }
        }
        panel.addView(Button(this).apply {
            text = "Request read access and preview"
            setOnClickListener {
                reset()
                if (!consent.isChecked || !HealthReader.available(this@MainActivity)) {
                    status.text = "Confirm the test profile and check Health Connect availability."
                    return@setOnClickListener
                }
                selected = selector.selectedItem.toString()
                try {
                    startActivityForResult(contract.createIntent(this@MainActivity,
                        HealthReader.permissions(setOf(selected))), 80)
                } catch (_: Exception) { status.text = "Permission request unavailable." }
            }
        })
        panel.addView(export)
        panel.addView(Button(this).apply {
            text = "Clear local test export"
            setOnClickListener {
                reset()
                status.text = if (deleteFile("samples.json")) "Removed." else "No export removed."
            }
        })
        consent.setOnCheckedChangeListener { _, checked -> if (!checked) reset() }
        panel.addView(status)
        setContentView(ScrollView(this).apply { addView(panel) })
    }

    private fun reset() {
        work.coroutineContext.cancelChildren()
        batch = null
        export.isEnabled = false
        status.text = ""
    }

    override fun onActivityResult(code: Int, result: Int, data: Intent?) {
        super.onActivityResult(code, result, data)
        if (code != 80) return
        if (!contract.parseResult(result, data).containsAll(HealthReader.permissions(setOf(selected)))) {
            status.text = "Access unavailable."
            return
        }
        fetch(false)
    }

    private var until = Instant.EPOCH

    private fun fetch(save: Boolean) {
        if (!save) until = Instant.now()
        val metric = selected
        val end = until
        export.isEnabled = false
        work.launch {
            try {
                val rows = HealthReader.read(this@MainActivity, metric, end.minusSeconds(86400), end)
                ensureActive()
                val origins = (0 until rows.length()).map { rows.getJSONObject(it).getString("origin") }.toSet()
                when {
                    rows.length() == 0 -> status.text = "No visible samples. Coverage unknown."
                    origins.size != 1 -> status.text = "Multiple origins. Export disabled to avoid mixing sources."
                    save && rows.toString() == batch?.toString() -> {
                        openFileOutput("samples.json", MODE_PRIVATE).use { it.write(rows.toString().toByteArray()) }
                        status.text = "Saved samples.json locally. Clear after review."
                        batch = null
                    }
                    else -> {
                        batch = rows
                        status.text = "$metric · ${origins.first()} · ${rows.length()} samples\n" + rows.toString(2)
                        export.isEnabled = true
                    }
                }
            } catch (e: CancellationException) { throw e }
            catch (_: Exception) { status.text = "Read failed. Check permissions and sample count." }
        }
    }

    override fun onStop() { reset(); super.onStop() }
    override fun onDestroy() { work.cancel(); super.onDestroy() }
}
