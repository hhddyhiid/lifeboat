package com.lifeboat

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.TextFieldDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.lifeboat.ui.theme.LifeboatTheme
import java.text.NumberFormat
import java.util.Locale
import kotlin.math.abs

class MainActivity : ComponentActivity() {

    /** Registered in onCreate: the wallet adapter registers an activity result launcher,
     *  which is only legal before the activity is STARTED. */
    private lateinit var walletSender: com.solana.mobilewalletadapter.clientlib.ActivityResultSender

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        walletSender = com.solana.mobilewalletadapter.clientlib.ActivityResultSender(this)
        enableEdgeToEdge()
        setContent {
            LifeboatTheme {
                val model: MainViewModel = viewModel()
                val state by model.state.collectAsStateWithLifecycle()
                Scaffold(modifier = Modifier.fillMaxSize()) { padding ->
                    Box(
                        modifier = Modifier
                            .fillMaxSize()
                            .background(Brush.verticalGradient(listOf(Bg, Panel)))
                            .padding(padding),
                    ) {
                        val selected = state.selected
                        if (selected != null) {
                            TokenScreen(selected, onBack = model::back)
                        } else {
                            WatchlistScreen(
                                state = state,
                                onConnect = { model.connect(walletSender) },
                                onDemo = model::showDemo,
                                onOpen = model::open,
                                onRefresh = model::refresh,
                                onWatch = model::watchAddress,
                            )
                        }
                    }
                }
            }
        }
    }
}

/* ---------------------------------------------------------------- palette */

private val Bg = Color(0xFF070B12)
private val Panel = Color(0xFF0C141E)
private val Card = Color(0xFF111C28)
private val Line = Color(0xFF1E2C3C)
private val TextMain = Color(0xFFE8F0F8)
private val Muted = Color(0xFF93A6BA)
private val Mint = Color(0xFF5EEAD4)
private val Amber = Color(0xFFF6C177)
private val Rose = Color(0xFFFB7185)
private val Sky = Color(0xFF7DD3FC)

private fun levelColor(level: String) = when (level) {
    "ok" -> Mint
    "warn" -> Amber
    "bad" -> Rose
    else -> Muted
}

private fun money(value: Double): String {
    if (value >= 1_000_000) return "$" + String.format(Locale.US, "%.2fM", value / 1_000_000)
    if (value >= 1_000) return "$" + String.format(Locale.US, "%,.0f", value)
    if (value >= 1) return "$" + String.format(Locale.US, "%,.2f", value)
    return "$" + String.format(Locale.US, "%.4f", value)
}

private fun price(value: Double): String {
    if (value == 0.0) return "—"
    return if (value >= 0.01) "$" + String.format(Locale.US, "%.4f", value)
    else "$" + String.format(Locale.US, "%.9f", value).trimEnd('0')
}

private fun short(address: String, head: Int = 4, tail: Int = 4): String =
    if (address.length <= head + tail + 2) address else address.take(head) + "…" + address.takeLast(tail)

/* ---------------------------------------------------------------- screens */

@Composable
private fun WatchlistScreen(
    state: UiState,
    onConnect: () -> Unit,
    onDemo: () -> Unit,
    onOpen: (Holding) -> Unit,
    onRefresh: () -> Unit,
    onWatch: (String) -> Unit,
) {
    var address by remember { mutableStateOf("") }
    Column(modifier = Modifier.fillMaxSize()) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(start = 20.dp, end = 20.dp, top = 18.dp, bottom = 10.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Column(modifier = Modifier.weight(1f)) {
                Text("Lifeboat", color = TextMain, fontSize = 26.sp, fontWeight = FontWeight.Bold)
                Text(
                    when {
                        state.watchlist?.demo == true -> "Demo positions · no wallet connected"
                        state.walletAddress != null -> "Signed in · ${short(state.walletAddress)}"
                        state.watchedAddress != null -> "Watching · ${short(state.watchedAddress)} (read-only)"
                        else -> "Exit risk for the long tail"
                    },
                    color = Muted, fontSize = 12.sp,
                )
            }
            if (state.walletAddress == null) {
                Button(
                    onClick = onConnect,
                    colors = ButtonDefaults.buttonColors(containerColor = Mint, contentColor = Color(0xFF04211D)),
                    contentPadding = androidx.compose.foundation.layout.PaddingValues(horizontal = 16.dp, vertical = 6.dp),
                    modifier = Modifier.height(38.dp),
                ) { Text("Connect", fontSize = 13.sp, fontWeight = FontWeight.SemiBold) }
            } else {
                TextButton(onClick = onDemo) { Text("Demo", color = Sky) }
            }
        }

        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(start = 20.dp, end = 20.dp, top = 2.dp, bottom = 6.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            OutlinedTextField(
                value = address,
                onValueChange = { address = it },
                modifier = Modifier.weight(1f),
                singleLine = true,
                placeholder = { Text("Watch any Solana address", color = Muted, fontSize = 12.sp) },
                textStyle = androidx.compose.ui.text.TextStyle(color = TextMain, fontSize = 12.sp,
                    fontFamily = FontFamily.Monospace),
                colors = TextFieldDefaults.colors(
                    focusedContainerColor = Panel,
                    unfocusedContainerColor = Panel,
                    focusedIndicatorColor = Mint,
                    unfocusedIndicatorColor = Line,
                ),
            )
            Spacer(Modifier.width(8.dp))
            Button(
                onClick = { if (address.isNotBlank()) onWatch(address) },
                colors = ButtonDefaults.buttonColors(containerColor = Panel, contentColor = Sky),
                contentPadding = androidx.compose.foundation.layout.PaddingValues(horizontal = 14.dp, vertical = 6.dp),
                modifier = Modifier.height(46.dp),
            ) { Text("Watch", fontSize = 12.sp, fontWeight = FontWeight.SemiBold) }
        }

        if (state.walletNote != null) {
            Text(
                state.walletNote,
                color = Mint,
                fontSize = 12.sp,
                modifier = Modifier.padding(horizontal = 20.dp, vertical = 4.dp),
            )
        }
        if (state.error != null) {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 20.dp, vertical = 8.dp)
                    .clip(RoundedCornerShape(10.dp))
                    .background(Rose.copy(alpha = 0.12f))
                    .padding(12.dp),
            ) {
                Text(state.error, color = Color(0xFFFFD8DE), fontSize = 12.sp)
            }
        }

        when {
            state.loading && state.watchlist == null -> Box(
                modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center,
            ) { CircularProgressIndicator(color = Mint) }

            state.watchlist == null -> Box(
                modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center,
            ) {
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    Text("Nothing loaded yet", color = Muted)
                    Spacer(Modifier.height(10.dp))
                    Button(onClick = onRefresh) { Text("Try again") }
                }
            }

            else -> LazyColumn(
                modifier = Modifier.fillMaxSize(),
                contentPadding = androidx.compose.foundation.layout.PaddingValues(20.dp, 6.dp, 20.dp, 24.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                if (state.watchlist.holdings.isEmpty() && !state.watchlist.demo) {
                    item {
                        Column(modifier = Modifier.padding(vertical = 12.dp)) {
                            Text("No CoinGecko-priced holdings found for this address.",
                                color = TextMain, fontSize = 14.sp, fontWeight = FontWeight.Medium)
                            Spacer(Modifier.height(6.dp))
                            Text("A wallet with long-tail tokens will show them here. Nothing was signed to read this.",
                                color = Muted, fontSize = 12.sp, lineHeight = 17.sp)
                            Spacer(Modifier.height(10.dp))
                            OutlinedButton(onClick = onDemo) { Text("Open the demo book instead") }
                        }
                    }
                }
                items(state.watchlist.holdings, key = { it.mint }) { holding ->
                    HoldingCard(holding) { onOpen(holding) }
                }
                item {
                    Column(modifier = Modifier.padding(top = 8.dp)) {
                        if (state.walletAddress == null) {
                            Button(
                                onClick = onConnect,
                                modifier = Modifier.fillMaxWidth().height(48.dp),
                                colors = ButtonDefaults.buttonColors(containerColor = Mint, contentColor = Color(0xFF04211D)),
                            ) { Text("Connect a wallet and sign", fontWeight = FontWeight.SemiBold) }
                        } else {
                            OutlinedButton(onClick = onRefresh, modifier = Modifier.fillMaxWidth()) {
                                Text("Refresh this wallet")
                            }
                        }
                        Spacer(Modifier.height(10.dp))
                        Text(
                            "Market and pool data provided by CoinGecko · on-chain data provided by GeckoTerminal. " +
                                "Exit Risk is Lifeboat's own calculation, not a CoinGecko field. Nothing here is financial advice.",
                            color = Muted.copy(alpha = 0.7f), fontSize = 10.sp, lineHeight = 14.sp,
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun HoldingCard(holding: Holding, onClick: () -> Unit) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(18.dp))
            .background(Card)
            .clickable(onClick = onClick)
            .padding(16.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Column(modifier = Modifier.weight(1f)) {
                Text(holding.symbol, color = TextMain, fontSize = 18.sp, fontWeight = FontWeight.SemiBold,
                    maxLines = 1, overflow = TextOverflow.Ellipsis)
                Text("${money(holding.valueUsd)} · ${money(holding.liquidityUsd)} in pools",
                    color = Muted, fontSize = 12.sp)
            }
            ScoreBadge(holding.score, holding.level)
        }
        Spacer(Modifier.height(12.dp))
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            Column {
                Text("Exit risk", color = Muted, fontSize = 10.sp)
                Text(holding.label.replaceFirstChar { it.uppercase() }, color = levelColor(holding.level),
                    fontSize = 13.sp, fontWeight = FontWeight.Medium)
            }
            Column(horizontalAlignment = Alignment.End) {
                Text("Sellable at 3%", color = Muted, fontSize = 10.sp)
                Text(
                    if (holding.exitPct >= 0.995) "all of it" else "${(holding.exitPct * 100).toInt()}%",
                    color = if (holding.exitPct >= 0.8) Mint else if (holding.exitPct >= 0.4) Amber else Rose,
                    fontSize = 13.sp, fontWeight = FontWeight.Medium,
                )
            }
            Column(horizontalAlignment = Alignment.End) {
                Text("Price", color = Muted, fontSize = 10.sp)
                Text(price(holding.priceUsd), color = TextMain, fontSize = 13.sp)
            }
        }
        Spacer(Modifier.height(10.dp))
        Text(
            holding.exitDetail,
            color = Muted, fontSize = 11.sp, lineHeight = 15.sp, maxLines = 2, overflow = TextOverflow.Ellipsis,
        )
    }
}

@Composable
private fun ScoreBadge(score: Double, level: String) {
    val color = levelColor(level)
    Box(
        modifier = Modifier
            .size(52.dp)
            .clip(CircleShape)
            .background(color.copy(alpha = 0.12f)),
        contentAlignment = Alignment.Center,
    ) {
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            Text(String.format(Locale.US, "%.0f", score), color = color, fontSize = 17.sp,
                fontWeight = FontWeight.Bold, fontFamily = FontFamily.Monospace)
            Text("risk", color = color.copy(alpha = 0.75f), fontSize = 8.sp)
        }
    }
}

@Composable
private fun TokenScreen(holding: Holding, onBack: () -> Unit) {
    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = androidx.compose.foundation.layout.PaddingValues(20.dp, 14.dp, 20.dp, 30.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        item {
            Row(verticalAlignment = Alignment.CenterVertically) {
                TextButton(onClick = onBack) { Text("← Back", color = Sky) }
                Spacer(Modifier.width(4.dp))
                Text(holding.name, color = TextMain, fontSize = 17.sp, fontWeight = FontWeight.SemiBold,
                    maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
        }
        item {
            Row(verticalAlignment = Alignment.CenterVertically) {
                ScoreBadge(holding.score, holding.level)
                Spacer(Modifier.width(14.dp))
                Column {
                    Text(holding.label.replaceFirstChar { it.uppercase() }, color = levelColor(holding.level),
                        fontSize = 20.sp, fontWeight = FontWeight.Bold)
                    Text("Exit Risk ${String.format(Locale.US, "%.1f", holding.score)} / 100 · Lifeboat's own score",
                        color = Muted, fontSize = 11.sp)
                }
            }
        }
        item {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(16.dp))
                    .background(Card)
                    .padding(16.dp),
            ) {
                Text("If you sold right now", color = Muted, fontSize = 11.sp)
                Text(
                    "${(holding.exitPct * 100).toInt()}% of this position inside a 3% price floor",
                    color = TextMain, fontSize = 17.sp, fontWeight = FontWeight.SemiBold,
                )
                Spacer(Modifier.height(6.dp))
                Text(holding.exitDetail, color = Muted, fontSize = 12.sp, lineHeight = 17.sp)
                Spacer(Modifier.height(8.dp))
                Text(
                    "Position ${money(holding.valueUsd)} · Liquidity ${money(holding.liquidityUsd)} · Price ${price(holding.priceUsd)}",
                    color = Muted, fontSize = 11.sp,
                )
            }
        }
        item {
            Text("What produced the score", color = TextMain, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
        }
        items(holding.factors) { factor ->
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(14.dp))
                    .background(Card)
                    .padding(14.dp),
            ) {
                Box(
                    modifier = Modifier
                        .padding(top = 4.dp)
                        .size(8.dp)
                        .clip(CircleShape)
                        .background(levelColor(factor.level)),
                )
                Spacer(Modifier.width(12.dp))
                Column(modifier = Modifier.weight(1f)) {
                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Text(factor.label, color = TextMain, fontSize = 13.sp, fontWeight = FontWeight.Medium)
                        Text(factor.value, color = levelColor(factor.level), fontSize = 12.sp,
                            fontFamily = FontFamily.Monospace)
                    }
                    Spacer(Modifier.height(3.dp))
                    Text(factor.detail, color = Muted, fontSize = 11.sp, lineHeight = 15.sp)
                }
            }
        }
        item {
            Text(
                "Sources for every row: CoinGecko token info, pools, pool trades and top holders, read by the " +
                    "Lifeboat proxy at " + Api.BASE + ". CoinGecko data is attributed where it appears; the score, " +
                    "the exit estimate and every label are Lifeboat's own calculations.",
                color = Muted.copy(alpha = 0.75f), fontSize = 10.sp, lineHeight = 14.sp,
            )
        }
    }
}
