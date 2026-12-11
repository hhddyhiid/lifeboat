package com.lifeboat

import android.net.Uri
import androidx.activity.ComponentActivity
import com.solana.mobilewalletadapter.clientlib.ConnectionIdentity
import com.solana.mobilewalletadapter.clientlib.MobileWalletAdapter
import com.solana.mobilewalletadapter.clientlib.TransactionResult
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

/**
 * The wallet flow, through the Mobile Wallet Adapter: any MWA wallet on the device can
 * answer it (Phantom, Solflare, Backpack, or Solana Mobile's Fake Wallet on an emulator).
 *
 * Authorising and signing happen in one association, and what is signed is a message —
 * no transaction, no funds, nothing that can move a token.
 */
class WalletClient {

    sealed class Outcome {
        data class Connected(val address: String, val signed: Boolean, val detail: String) : Outcome()
        data class Failed(val message: String, val noWallet: Boolean = false) : Outcome()
    }

    private val adapter = MobileWalletAdapter(
        connectionIdentity = ConnectionIdentity(
            identityUri = Uri.parse("https://check.amerb.com/lifeboat"),
            iconUri = Uri.parse("favicon.ico"),
            identityName = "Lifeboat",
        )
    )

    suspend fun connectAndSign(sender: com.solana.mobilewalletadapter.clientlib.ActivityResultSender,
                               message: String): Outcome =
        withContext(Dispatchers.Main) {
            val payload = com.solana.mobilewalletadapter.common.signin.SignInWithSolana.Payload(
                "check.amerb.com", message,
            )
            val result = try {
                adapter.transact(sender, payload) { Unit }
            } catch (error: Throwable) {
                return@withContext Outcome.Failed(error.message ?: "The wallet association failed.")
            }
            when (result) {
                is TransactionResult.Success<*> -> {
                    val accounts = result.authResult.accounts
                    val address = accounts.firstOrNull()?.publicKey?.let { Base58.encode(it) }.orEmpty()
                    if (address.isEmpty()) {
                        Outcome.Failed("The wallet authorised but returned no account.")
                    } else {
                        Outcome.Connected(
                            address = address,
                            signed = true,
                            detail = "Signed a message with this wallet (no transaction, no funds moved).",
                        )
                    }
                }
                is TransactionResult.NoWalletFound<*> ->
                    Outcome.Failed("No Mobile Wallet Adapter wallet on this device. Install Phantom, Solflare or Backpack.",
                        noWallet = true)
                is TransactionResult.Failure<*> ->
                    Outcome.Failed(result.message ?: "The wallet refused the request.")
            }
        }
}

/** Base58, because a public key is shown to a person and 32 bytes are not. */
object Base58 {
    private const val ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"

    fun encode(input: ByteArray): String {
        if (input.isEmpty()) return ""
        var zeros = 0
        while (zeros < input.size && input[zeros].toInt() == 0) zeros++
        var number = java.math.BigInteger(1, input)
        val base = java.math.BigInteger.valueOf(58)
        val builder = StringBuilder()
        while (number.signum() > 0) {
            val division = number.divideAndRemainder(base)
            builder.append(ALPHABET[division[1].toInt()])
            number = division[0]
        }
        repeat(zeros) { builder.append('1') }
        return builder.reverse().toString()
    }
}
