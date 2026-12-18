--!strict
-- OmniWM settings for the mac-mini desk, owned by the dotfiles repository.
-- Shortcuts live in init.luau: this file assigns only the shortcuts for
-- features AeroSpace never had. Every other default shortcut is omitted, which
-- unassigns it, so applications keep receiving those chords.
local settings: OmniWMSettings = {
    appRules = {
        { bundleId = "com.openai.codex", id = "6A31F08A-4051-4354-B439-42F4C71894A3", minHeight = 600, minWidth = 800 },
        { bundleId = "com.eltima.cmd1.pro.mas", id = "4BA546DA-2875-4BEF-B13F-1539E833B1A0", minHeight = 550, minWidth = 950 },
        { bundleId = "com.google.Chrome", id = "486CEFA6-69AA-4A3C-AF27-BCD38F4F138B", minHeight = 375, minWidth = 500 },
        { bundleId = "dev.zed.Zed", id = "979F05F4-FFA2-4EDD-B23F-08A9944C759F", minHeight = 240, minWidth = 360 },
        { bundleId = "com.apple.Safari", id = "81426D13-C1A5-475E-AFBC-00BBA05042D0", minHeight = 220, minWidth = 574 },
        { bundleId = "app.zen-browser.zen", id = "1CF39647-F30D-4E76-9686-79B551F1B094", minHeight = 495, minWidth = 500 },
        { bundleId = "org.mozilla.firefox", id = "005C00D3-F665-47F8-BDAE-D80790E9E46B", minHeight = 120, minWidth = 500 },
        { bundleId = "company.thebrowser.dia", id = "C21156B1-0224-4998-97E3-8F4FA65B9F3B", minHeight = 420, minWidth = 500 },
        { bundleId = "com.spotify.client", id = "2DE9390B-0DB4-4D0C-9ABA-06F76F1D4EA9", minHeight = 600, minWidth = 800 },
        { bundleId = "com.hnc.Discord", id = "AF752D95-8497-4844-BE20-4C93E73BAEF2", minHeight = 500, minWidth = 800 },
        { bundleId = "com.mitchellh.ghostty", id = "7876C9EF-437E-4D4F-9C27-B1B02F4AABCE", minHeight = 48, minWidth = 90 },
        { bundleId = "com.microsoft.Outlook", id = "8ECAB78B-BCDD-4245-BC25-1609A49B1C86", minHeight = 650, minWidth = 930 },
        { bundleId = "com.apple.MobileSMS", id = "552FB77D-BF0E-4737-90A6-B5BC6986C579", minHeight = 320, minWidth = 660 },
        -- The remote-desktop session and the local Omarchy VM run in macOS Full
        -- Screen. Floating windows keep no placeholder tile in the layout. The
        -- VM's window belongs to a binary inside its app bundle that reports no
        -- bundle ID, so that rule matches the app name instead.
        { bundleId = "com.citrix.receiver.icaviewer.mac", id = "abec4e76-8a5c-4600-a004-fb96cd2bead7", layout = "float" },
        { appNameSubstring = "Try Omarchy", bundleId = "", id = "2c0bcb93-ec91-44fa-b23a-2eb8ade4ddb3", layout = "float" },
    },
    borders = {
        -- Catppuccin Mocha mauve, the active color of the retired window borders.
        color = { alpha = 1, blue = 247 / 255, green = 166 / 255, red = 203 / 255 },
        enabled = true,
        width = 5,
    },
    focus = {
        followsMouse = true,
        raiseOnMouseFocus = false,
    },
    gaps = {
        fullscreenUsesOuterGaps = true,
        outer = { bottom = 5, left = 5, right = 5, top = 5 },
        size = 5,
    },
    general = {
        defaultLayoutType = "dwindle",
        ipcEnabled = true,
    },
    hotkeys = {
        { binding = "Control+Option+O", id = "toggleOverview" },
        { binding = "Control+Option+Space", id = "openCommandPalette" },
        -- OmniWM would keep its own undo and redo chords if these were omitted.
        { binding = "Unassigned", id = "undo" },
        { binding = "Unassigned", id = "redo" },
    },
    workspaces = {
        { id = "AD36F001-C57E-41A5-AC1D-DF5249D007F0", layoutType = "dwindle", monitorAssignment = { type = "main" }, name = "1" },
        { id = "454CECD4-5E9D-4ED1-95D7-979D48817F5F", layoutType = "dwindle", monitorAssignment = { type = "main" }, name = "2" },
        { id = "BEB842B5-E894-4791-9FD1-397C3CDD3538", layoutType = "dwindle", monitorAssignment = { type = "main" }, name = "3" },
        { id = "248AA883-2261-4D45-943C-79C0E46A232B", layoutType = "dwindle", monitorAssignment = { type = "main" }, name = "4" },
        { id = "8B8C45D6-CE9D-41E9-BD50-BE4989D5E3DE", layoutType = "dwindle", monitorAssignment = { type = "main" }, name = "5" },
        { id = "5953F2BF-A378-4266-91B2-287174C4FA4D", layoutType = "dwindle", monitorAssignment = { type = "main" }, name = "6" },
        { id = "A7D5E104-6985-4516-8ED5-07F144F2A33D", layoutType = "dwindle", monitorAssignment = { type = "main" }, name = "7" },
    },
    workspaceBar = {
        -- No OmniWM bar over a native-fullscreen app such as the Omarchy VM.
        hideInNativeFullscreen = true,
    },
}
return settings
