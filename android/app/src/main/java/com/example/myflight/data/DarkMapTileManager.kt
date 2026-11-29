package com.example.myflight.data

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas as AndroidCanvas
import android.graphics.ColorMatrix
import android.graphics.ColorMatrixColorFilter
import android.graphics.Paint
import android.graphics.Rect
import android.util.LruCache
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.IntSize
import java.io.File
import java.io.FileOutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.ConcurrentHashMap
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.async
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

data class ResolvedTilePatch(
    val bitmap: ImageBitmap,
    val srcOffset: IntOffset,
    val srcSize: IntSize,
    val isExact: Boolean
)

/**
 * 100% нативный загрузчик и двухслойный композитор реальных тёмных карт через Esri Dark Gray Canvas API
 * (World_Dark_Gray_Base + World_Dark_Gray_Reference) с кэшем в памяти (LruCache) и на диске.
 */
object DarkMapTileManager {
    private const val TILE_SIZE = 256
    private const val DISK_DIR_NAME = "dark_map_tiles_v1"
    private const val BASE_URL =
        "https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile"
    private const val REF_URL =
        "https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile"

    private val ioDispatcher = Dispatchers.IO.limitedParallelism(8)
    private val scope = CoroutineScope(SupervisorJob() + ioDispatcher)

    private val memoryCache = object : LruCache<String, ImageBitmap>(180) {}
    private val inFlightKeys = ConcurrentHashMap.newKeySet<String>()

    val revision = mutableIntStateOf(0)

    // Лёгкая цветокоррекция тёмно-серой подложки в глубокий авиационный тёмно-синий радарный оттенок
    private val darkRadarBasePaint = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG).apply {
        val cm = ColorMatrix(
            floatArrayOf(
                0.56f, 0f, 0f, 0f, -2f,
                0f, 0.68f, 0f, 0f, 1f,
                0f, 0f, 0.94f, 0f, 8f,
                0f, 0f, 0f, 1f, 0f
            )
        )
        colorFilter = ColorMatrixColorFilter(cm)
    }

    private val refLabelPaint = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG).apply {
        alpha = 232
    }

    private fun key(z: Int, x: Int, y: Int): String = "$z/$x/$y"

    fun resolveTileOrAncestor(context: Context?, z: Int, rawX: Int, y: Int): ResolvedTilePatch? {
        val n = 1 shl z
        if (y !in 0 until n) return null
        val x = ((rawX % n) + n) % n
        val exactKey = key(z, x, y)

        synchronized(memoryCache) {
            memoryCache.get(exactKey)
        }?.let { bmp ->
            return ResolvedTilePatch(
                bitmap = bmp,
                srcOffset = IntOffset.Zero,
                srcSize = IntSize(bmp.width, bmp.height),
                isExact = true
            )
        }

        if (context != null) {
            enqueueTileLoad(context.applicationContext, z, x, y)
        }

        // Пока точный тайл грузится, бесшовно масштабируем родительский тайл (z-1..z-3), если он уже в памяти
        for (dz in 1..3) {
            val pz = z - dz
            if (pz < 1) break
            val px = x shr dz
            val py = y shr dz
            val parentBmp = synchronized(memoryCache) {
                memoryCache.get(key(pz, px, py))
            } ?: continue

            val subDiv = 1 shl dz
            val subW = parentBmp.width / subDiv
            val subH = parentBmp.height / subDiv
            if (subW <= 0 || subH <= 0) continue
            val localX = x - (px shl dz)
            val localY = y - (py shl dz)
            return ResolvedTilePatch(
                bitmap = parentBmp,
                srcOffset = IntOffset(localX * subW, localY * subH),
                srcSize = IntSize(subW, subH),
                isExact = false
            )
        }

        return null
    }

    private fun enqueueTileLoad(appContext: Context, z: Int, x: Int, y: Int) {
        val k = key(z, x, y)
        if (!inFlightKeys.add(k)) return

        scope.launch {
            try {
                val diskFile = File(appContext.cacheDir, "$DISK_DIR_NAME/$z/$x/$y.png")
                val cachedBitmap: Bitmap? = if (diskFile.exists() && diskFile.length() > 128L) {
                    runCatching { BitmapFactory.decodeFile(diskFile.absolutePath) }.getOrNull()
                } else {
                    null
                }

                val finalBitmap = cachedBitmap ?: downloadAndCompositeDarkTile(z, x, y)?.also { bmp ->
                    runCatching {
                        diskFile.parentFile?.mkdirs()
                        FileOutputStream(diskFile).use { out ->
                            bmp.compress(Bitmap.CompressFormat.PNG, 92, out)
                        }
                    }
                }

                if (finalBitmap != null) {
                    val img = finalBitmap.asImageBitmap()
                    synchronized(memoryCache) {
                        memoryCache.put(k, img)
                    }
                    withContext(Dispatchers.Main) {
                        revision.intValue++
                    }
                }
            } finally {
                inFlightKeys.remove(k)
            }
        }
    }

    private suspend fun downloadAndCompositeDarkTile(z: Int, x: Int, y: Int): Bitmap? =
        withContext(ioDispatcher) {
            // Внимание: у Esri MapServer порядок координат тайла — /tile/{z}/{y}/{x}
            val baseDeferred = async { fetchBitmap("$BASE_URL/$z/$y/$x") }
            val refDeferred = async { fetchBitmap("$REF_URL/$z/$y/$x") }

            val baseBmp = baseDeferred.await() ?: return@withContext null
            val refBmp = refDeferred.await()

            val out = Bitmap.createBitmap(TILE_SIZE, TILE_SIZE, Bitmap.Config.ARGB_8888)
            val canvas = AndroidCanvas(out)
            val dstRect = Rect(0, 0, TILE_SIZE, TILE_SIZE)

            canvas.drawColor(android.graphics.Color.rgb(7, 13, 25))
            canvas.drawBitmap(
                baseBmp,
                Rect(0, 0, baseBmp.width, baseBmp.height),
                dstRect,
                darkRadarBasePaint
            )
            baseBmp.recycle()

            if (refBmp != null) {
                canvas.drawBitmap(
                    refBmp,
                    Rect(0, 0, refBmp.width, refBmp.height),
                    dstRect,
                    refLabelPaint
                )
                refBmp.recycle()
            }

            out
        }

    private fun fetchBitmap(urlStr: String): Bitmap? {
        var conn: HttpURLConnection? = null
        return try {
            conn = (URL(urlStr).openConnection() as HttpURLConnection).apply {
                connectTimeout = 7000
                readTimeout = 7000
                instanceFollowRedirects = true
                setRequestProperty("User-Agent", "MyFlightAndroid/2.0 (Native Dark Flight Map)")
                setRequestProperty("Accept", "image/png,image/jpeg,image/*;q=0.8")
            }
            if (conn.responseCode != HttpURLConnection.HTTP_OK) return null
            val bytes = conn.inputStream.use { it.readBytes() }
            if (bytes.size < 64) return null
            BitmapFactory.decodeByteArray(bytes, 0, bytes.size)
        } catch (_: Throwable) {
            null
        } finally {
            conn?.disconnect()
        }
    }
}
