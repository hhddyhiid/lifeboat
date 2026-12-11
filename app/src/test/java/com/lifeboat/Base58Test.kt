package com.lifeboat

import org.junit.Assert.assertEquals
import org.junit.Test
import java.math.BigInteger

/** A public key shown to a person is base58; this pins the encoder. */
class Base58Test {

    private val alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"

    private fun decode(text: String): ByteArray {
        var number = BigInteger.ZERO
        for (char in text) {
            number = number.multiply(BigInteger.valueOf(58)).add(BigInteger.valueOf(alphabet.indexOf(char).toLong()))
        }
        var bytes = number.toByteArray()
        if (bytes.size > 1 && bytes[0].toInt() == 0) bytes = bytes.copyOfRange(1, bytes.size)
        val zeros = text.takeWhile { it == '1' }.count()
        return ByteArray(zeros) + bytes
    }

    @Test
    fun thirtyTwoZeroBytesAreThirtyTwoOnes() {
        assertEquals("1".repeat(32), Base58.encode(ByteArray(32)))
    }

    @Test
    fun roundTripsRandomPublicKeys() {
        val random = java.util.Random(7)
        repeat(200) {
            val key = ByteArray(32).also { random.nextBytes(it) }
            assertEquals(key.toList(), decode(Base58.encode(key)).toList())
        }
    }

    @Test
    fun emptyInputIsEmpty() {
        assertEquals("", Base58.encode(ByteArray(0)))
    }
}
