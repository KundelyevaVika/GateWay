package com.example.myflight.ui.theme

import androidx.compose.material3.Typography
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.DeviceFontFamilyName
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.googlefonts.Font
import androidx.compose.ui.text.googlefonts.GoogleFont
import androidx.compose.ui.unit.sp
import com.example.myflight.R

private val gmsFontProvider = GoogleFont.Provider(
    providerAuthority = "com.google.android.gms.fonts",
    providerPackage = "com.google.android.gms",
    certificates = R.array.com_google_android_gms_fonts_certs
)

private val googleSansGoogleFont = GoogleFont("Google Sans")
private val systemGoogleSans = DeviceFontFamilyName("google-sans")

val GoogleSansFontFamily = FontFamily(
    // Regular (400)
    Font(familyName = systemGoogleSans, weight = FontWeight.Normal),
    Font(googleFont = googleSansGoogleFont, fontProvider = gmsFontProvider, weight = FontWeight.Normal),
    // Medium (500)
    Font(familyName = systemGoogleSans, weight = FontWeight.Medium),
    Font(googleFont = googleSansGoogleFont, fontProvider = gmsFontProvider, weight = FontWeight.Medium),
    // SemiBold (600)
    Font(familyName = systemGoogleSans, weight = FontWeight.SemiBold),
    Font(googleFont = googleSansGoogleFont, fontProvider = gmsFontProvider, weight = FontWeight.SemiBold),
    // Bold (700)
    Font(familyName = systemGoogleSans, weight = FontWeight.Bold),
    Font(googleFont = googleSansGoogleFont, fontProvider = gmsFontProvider, weight = FontWeight.Bold)
)

private val DefaultTypography = Typography()

val Typography = Typography(
    displayLarge = DefaultTypography.displayLarge.copy(fontFamily = GoogleSansFontFamily),
    displayMedium = DefaultTypography.displayMedium.copy(fontFamily = GoogleSansFontFamily),
    displaySmall = DefaultTypography.displaySmall.copy(fontFamily = GoogleSansFontFamily),
    headlineLarge = TextStyle(
        fontFamily = GoogleSansFontFamily,
        fontWeight = FontWeight.Normal,
        fontSize = 32.sp,
        lineHeight = 34.sp,
        letterSpacing = (-0.6).sp
    ),
    headlineMedium = DefaultTypography.headlineMedium.copy(fontFamily = GoogleSansFontFamily),
    headlineSmall = DefaultTypography.headlineSmall.copy(fontFamily = GoogleSansFontFamily),
    titleLarge = TextStyle(
        fontFamily = GoogleSansFontFamily,
        fontWeight = FontWeight.SemiBold,
        fontSize = 22.sp,
        lineHeight = 28.sp,
        letterSpacing = (-0.3).sp
    ),
    titleMedium = DefaultTypography.titleMedium.copy(fontFamily = GoogleSansFontFamily),
    titleSmall = DefaultTypography.titleSmall.copy(fontFamily = GoogleSansFontFamily),
    bodyLarge = TextStyle(
        fontFamily = GoogleSansFontFamily,
        fontWeight = FontWeight.Medium,
        fontSize = 15.sp,
        lineHeight = 21.sp
    ),
    bodyMedium = DefaultTypography.bodyMedium.copy(fontFamily = GoogleSansFontFamily),
    bodySmall = DefaultTypography.bodySmall.copy(fontFamily = GoogleSansFontFamily),
    labelLarge = DefaultTypography.labelLarge.copy(fontFamily = GoogleSansFontFamily),
    labelMedium = TextStyle(
        fontFamily = GoogleSansFontFamily,
        fontWeight = FontWeight.Medium,
        fontSize = 12.sp,
        lineHeight = 16.sp
    ),
    labelSmall = DefaultTypography.labelSmall.copy(fontFamily = GoogleSansFontFamily)
)
