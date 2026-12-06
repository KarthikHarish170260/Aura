pragma Singleton
import QtQuick

QtObject {
    id: theme

    readonly property bool isDark: (typeof appViewModel !== "undefined" && appViewModel) ? appViewModel.isDark : true

    // Fonts (automatically prefers Inter / SF Pro Display / Segoe UI Variable & JetBrains Mono / Cascadia Mono)
    readonly property string fontSans: {
        var fams = Qt.fontFamilies();
        if (fams.indexOf("Inter") !== -1) return "Inter";
        if (fams.indexOf("SF Pro Display") !== -1) return "SF Pro Display";
        if (fams.indexOf("Segoe UI Variable Text") !== -1) return "Segoe UI Variable Text";
        return "Segoe UI";
    }
    readonly property string fontDisplay: {
        var fams = Qt.fontFamilies();
        if (fams.indexOf("Inter") !== -1) return "Inter";
        if (fams.indexOf("SF Pro Display") !== -1) return "SF Pro Display";
        if (fams.indexOf("Segoe UI Variable Display") !== -1) return "Segoe UI Variable Display";
        return "Segoe UI";
    }
    readonly property string fontMono: {
        var fams = Qt.fontFamilies();
        if (fams.indexOf("JetBrains Mono") !== -1) return "JetBrains Mono";
        if (fams.indexOf("Cascadia Mono") !== -1) return "Cascadia Mono";
        return "Consolas";
    }

    // Obsidian Studio (Dark) vs Porcelain Glass (Light) Semantic Tokens
    readonly property color bgCanvas: isDark ? "#07080B" : "#F6F7F9"
    readonly property color bgSubtle: isDark ? "#0D0F14" : "#ECEFF4"
    readonly property color surfaceGlass: isDark ? Qt.rgba(18/255, 20/255, 26/255, 0.72) : Qt.rgba(1, 1, 1, 0.85)
    readonly property color surfaceSolid: isDark ? "#12141A" : "#FFFFFF"
    readonly property color surfaceHover: isDark ? Qt.rgba(30/255, 34/255, 44/255, 0.85) : Qt.rgba(241/255, 245/255, 249/255, 0.96)
    readonly property color surfaceElevated: isDark ? Qt.rgba(24/255, 27/255, 35/255, 0.90) : Qt.rgba(1, 1, 1, 0.94)

    // Borders & Specular Top Hairline
    readonly property color hairlineBorder: isDark ? Qt.rgba(1, 1, 1, 0.08) : "#E2E8F0"
    readonly property color hairlineStrong: isDark ? Qt.rgba(1, 1, 1, 0.14) : "#CBD5E1"
    readonly property color specularHighlight: isDark ? Qt.rgba(1, 1, 1, 0.10) : Qt.rgba(1, 1, 1, 0.95)

    // Typography Colors
    readonly property color textPrimary: isDark ? "#F8FAFC" : "#0F172A"
    readonly property color textSecondary: isDark ? "#94A3B8" : "#475569"
    readonly property color textMuted: isDark ? "#64748B" : "#64748B"

    // Accent & Semantic Status Tokens (Sky & Indigo System)
    readonly property color accentPrimary: "#38BDF8"
    readonly property color accentSecondary: "#6366F1"
    readonly property color accentPrimaryTint: isDark ? Qt.rgba(56/255, 189/255, 248/255, 0.14) : Qt.rgba(56/255, 189/255, 248/255, 0.12)
    readonly property color accentSecondaryTint: isDark ? Qt.rgba(99/255, 102/255, 241/255, 0.16) : Qt.rgba(99/255, 102/255, 241/255, 0.10)

    readonly property color statusGood: "#10B981"
    readonly property color statusGoodTint: isDark ? Qt.rgba(16/255, 185/255, 129/255, 0.14) : Qt.rgba(16/255, 185/255, 129/255, 0.12)
    readonly property color statusWarn: "#F59E0B"
    readonly property color statusWarnTint: isDark ? Qt.rgba(245/255, 158/255, 11/255, 0.14) : Qt.rgba(245/255, 158/255, 11/255, 0.12)
    readonly property color statusError: "#EF4444"
    readonly property color statusErrorTint: isDark ? Qt.rgba(239/255, 68/255, 68/255, 0.14) : Qt.rgba(239/255, 68/255, 68/255, 0.12)

    // Track & Recessed Bars
    readonly property color trackBg: isDark ? Qt.rgba(1, 1, 1, 0.06) : Qt.rgba(15/255, 23/255, 42/255, 0.08)

    // Layout & Radii
    readonly property int radiusPanel: 16
    readonly property int radiusControl: 10
    readonly property int radiusPill: 999
    readonly property int spaceCanvas: 24
    readonly property int spaceGap: 16
}
