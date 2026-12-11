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
                // a signed-in wallet with nothing priced: show the demo book, and say so
                val demo = withContext(Dispatchers.IO) { runCatching { Api.demo() }.getOrNull() }
                _state.update { current ->
                    current.copy(
                        loading = false,
                        watchlist = demo ?: loaded,
                        selected = null,
                        walletNote = "Signed in. This wallet holds no priced Solana tokens, so the demo book is shown below.",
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
        _state.update { it.copy(walletAddress = null, walletNote = null) }
        loadDemo()
    }

    fun open(holding: Holding) {
        _state.update { it.copy(selected = holding) }
    }

    fun back() {
        _state.update { it.copy(selected = null) }
    }
}
