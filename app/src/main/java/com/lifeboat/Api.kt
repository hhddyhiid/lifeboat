package com.lifeboat

import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedReader
import java.net.HttpURLConnection
import java.net.URL

/**
 * The only network the app makes: our own proxy. No CoinGecko key, no key of any kind,
 * ships inside the APK.
 */
object Api {
    const val BASE = "https://check.amerb.com/lifeboat"

    class ApiError(message: String) : Exception(message)

    private fun get(path: String, timeout: Int = 30_000): JSONObject {
        val url = URL(BASE + path)
        val connection = (url.openConnection() as HttpURLConnection).apply {
            requestMethod = "GET"
            connectTimeout = timeout
            readTimeout = timeout
            setRequestProperty("Accept", "application/json")
            setRequestProperty("User-Agent", "Lifeboat/1.0 (Android)")
        }
        try {
            val code = connection.responseCode
            val body = (if (code in 200..299) connection.inputStream else connection.errorStream)
                ?.bufferedReader()?.use(BufferedReader::readText).orEmpty()
            if (code !in 200..299) {
                val message = runCatching { JSONObject(body).optString("error") }.getOrNull()
                throw ApiError(if (!message.isNullOrBlank()) message else "The proxy answered HTTP $code")
            }
            return JSONObject(body)
        } finally {
            connection.disconnect()
        }
    }

    fun demo(): Watchlist = parseWatchlist(get("/api/demo"))

    fun wallet(address: String): Watchlist = parseWatchlist(get("/api/wallet/$address", timeout = 60_000))

    private fun parseWatchlist(json: JSONObject): Watchlist {
        val array: JSONArray = json.optJSONArray("holdings") ?: JSONArray()
        val holdings = (0 until array.length()).mapNotNull { index ->
            parseHoldings(array.optJSONObject(index))
        }
        return Watchlist(
            address = json.optString("address"),
            demo = json.optBoolean("demo", false),
            note = json.optString("note"),
            fetchedAt = json.optString("fetched_at"),
            holdings = holdings,
        )
    }

    private fun parseHoldings(row: JSONObject?): Holding? {
        if (row == null) return null
        val risk = row.optJSONObject("risk") ?: return null
        val exit = risk.optJSONObject("exit")
        val factors = mutableListOf<Factor>()
        risk.optJSONArray("factors")?.let { array ->
            for (index in 0 until array.length()) {
                val factor = array.optJSONObject(index) ?: continue
                factors.add(Factor(
                    key = factor.optString("key"),
                    label = factor.optString("label"),
                    value = factor.optString("value"),
                    level = factor.optString("level"),
                    detail = factor.optString("detail"),
                ))
            }
        }
        return Holding(
            mint = row.optString("mint"),
            symbol = row.optString("symbol"),
            name = row.optString("name"),
            image = row.optString("image"),
            priceUsd = row.optDouble("price_usd", 0.0),
            amount = row.optDouble("amount", 0.0),
            valueUsd = row.optDouble("value_usd", 0.0),
            liquidityUsd = row.optDouble("liquidity_usd", 0.0),
            score = risk.optDouble("score", 0.0),
            label = risk.optString("label"),
            level = risk.optString("level"),
            factors = factors,
            exitPct = exit?.optDouble("absorbed_pct", 0.0) ?: 0.0,
            exitUsd = exit?.optDouble("absorbed_usd", 0.0) ?: 0.0,
            exitDetail = exit?.optString("detail").orEmpty(),
        )
    }
}

data class Watchlist(
    val address: String,
    val demo: Boolean,
    val note: String,
    val fetchedAt: String,
    val holdings: List<Holding>,
)

data class Holding(
    val mint: String,
    val symbol: String,
    val name: String,
    val image: String,
    val priceUsd: Double,
    val amount: Double,
    val valueUsd: Double,
    val liquidityUsd: Double,
    val score: Double,
    val label: String,
    val level: String,
    val factors: List<Factor>,
    val exitPct: Double,
    val exitUsd: Double,
    val exitDetail: String,
)

data class Factor(
    val key: String,
    val label: String,
    val value: String,
    val level: String,
    val detail: String,
)
