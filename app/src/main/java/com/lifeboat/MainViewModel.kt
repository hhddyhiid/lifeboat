package com.lifeboat

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

data class UiState(
    val loading: Boolean = false,
    val watchlist: Watchlist? = null,
    val selected: Holding? = null,
    val walletAddress: String? = null,
    val watchedAddress: String? = null,
    val walletNote: String? = null,
    val error: String? = null,
)

class MainViewModel(application: Application) : AndroidViewModel(application) {

    private val _state = MutableStateFlow(UiState())
    val state: StateFlow<UiState> = _state.asStateFlow()

    private val wallet = WalletClient()

    init {
        loadDemo()
    }

    fun loadDemo() {
        viewModelScope.launch {
            _state.update { it.copy(loading = true, error = null) }
            val result = withContext(Dispatchers.IO) {
                runCatching { Api.demo() }
            }
            _state.update { current ->
                result.fold(
                    onSuccess = { current.copy(loading = false, watchlist = it, selected = null) },
                    onFailure = { current.copy(loading = false, error = it.message ?: "Could not reach the proxy.") },
                )
            }
        }
    }

    fun refresh() {
        val address = _state.value.walletAddress
        if (address.isNullOrBlank()) loadDemo() else loadWallet(address)
    }

    fun loadWallet(address: String) {
        viewModelScope.launch {
            _state.update { it.copy(loading = true, error = null) }
            val result = withContext(Dispatchers.IO) {
                runCatching { Api.wallet(address) }
            }
            val loaded = result.getOrNull()
            if (loaded != null && loaded.holdings.isEmpty()) {
                // A signed-in wallet with nothing priced. Say exactly that and offer the demo book as a
                // separate action; never swap the demo in under a label that reads as this wallet's.
                _state.update { current ->
                    current.copy(
                        loading = false,
                        watchlist = loaded,
                        selected = null,
                        walletNote = "No CoinGecko-priced holdings found for this address. The demo book is one tap away.",
                    )
                }
                return@launch
            }
            _state.update { current ->
                result.fold(
                    onSuccess = { current.copy(loading = false, watchlist = it, selected = null) },
                    onFailure = { current.copy(loading = false, error = it.message ?: "Could not read this wallet.") },
                )
            }
        }
    }

    /** Read any address without a wallet: the cards are that address's, nothing is signed. */
    fun watchAddress(raw: String) {
        val address = raw.trim().split("?").first().trimEnd('/').split("/").last()
        if (address.length !in 32..44 || address.any { !it.isLetterOrDigit() }) {
            _state.update { it.copy(error = "That does not look like a Solana address (${address.length} characters).") }
            return
        }
        viewModelScope.launch {
            _state.update { it.copy(loading = true, error = null) }
            val result = withContext(Dispatchers.IO) { runCatching { Api.wallet(address) } }
            _state.update { current ->
                result.fold(
                    onSuccess = {
                        current.copy(
                            loading = false,
                            watchlist = it,
                            selected = null,
                            watchedAddress = address,
                            walletNote = if (it.holdings.isEmpty())
                                "No CoinGecko-priced holdings found for this address."
                            else "Watching ${address.take(4)}…${address.takeLast(4)} — read-only, nothing signed.",
                        )
                    },
                    onFailure = { current.copy(loading = false, error = it.message ?: "Could not read this address.") },
                )
            }
        }
    }

    fun connect(sender: com.solana.mobilewalletadapter.clientlib.ActivityResultSender) {
        viewModelScope.launch {
            _state.update { it.copy(loading = true, walletNote = null, error = null) }
            val message = "Lifeboat wallet check\n" +
                "This signature proves this wallet controls this account. " +
                "It moves no tokens and approves nothing.\n" +
                "time: " + System.currentTimeMillis()
            when (val outcome = wallet.connectAndSign(sender, message)) {
                is WalletClient.Outcome.Connected -> {
                    _state.update {
                        it.copy(loading = false, walletAddress = outcome.address, walletNote = outcome.detail)
                    }
                    loadWallet(outcome.address)
                }
                is WalletClient.Outcome.Failed -> {
                    _state.update { it.copy(loading = false, error = outcome.message) }
                }
            }
        }
    }

    fun showDemo() {
        _state.update { it.copy(walletAddress = null, watchedAddress = null, walletNote = null) }
        loadDemo()
    }

    fun open(holding: Holding) {
        _state.update { it.copy(selected = holding) }
    }

    fun back() {
        _state.update { it.copy(selected = null) }
    }
}
