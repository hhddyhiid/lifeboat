package com.lifeboat.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

private val LifeboatColors = darkColorScheme(
    primary = Color(0xFF5EEAD4),
    onPrimary = Color(0xFF04211D),
    background = Color(0xFF070B12),
    onBackground = Color(0xFFE8F0F8),
    surface = Color(0xFF111C28),
    onSurface = Color(0xFFE8F0F8),
    surfaceVariant = Color(0xFF0C141E),
    onSurfaceVariant = Color(0xFF93A6BA),
    secondary = Color(0xFF7DD3FC),
    tertiary = Color(0xFFF6C177),
)

@Composable
fun LifeboatTheme(content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = LifeboatColors, content = content)
}
