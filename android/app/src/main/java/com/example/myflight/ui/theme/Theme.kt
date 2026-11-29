package com.example.myflight.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

private val MyFlightDarkScheme = darkColorScheme(
    primary = FlightColors.BlueIos,
    secondary = FlightColors.PillBlushWarm,
    tertiary = FlightColors.GreenStatus,
    background = FlightColors.BgPhone,
    surface = FlightColors.BgSurface,
    onPrimary = Color.White,
    onSecondary = FlightColors.PillCode,
    onTertiary = Color.White,
    onBackground = Color.White,
    onSurface = Color.White
)

@Composable
fun MyFlightTheme(
    content: @Composable () -> Unit
) {
    MaterialTheme(
        colorScheme = MyFlightDarkScheme,
        typography = Typography,
        content = content
    )
}
