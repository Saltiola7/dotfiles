--!strict
-- OmniWM shortcuts for the mac-mini desk. The chords are the ones the
-- AeroSpace configuration had, plus the ones only the Hyprland bindings had
-- (private_dot_config/hypr/bindings.lua.tmpl). docs/keymap.md is the reference.
-- OmniWM's own defaults are unassigned in settings.luau, so nothing else fires.
local wm = omniwm

type Direction = "left" | "down" | "up" | "right"

-- focus: Option+N/E/I/O.
-- moveColumn swaps the focused window or tab group with its neighbour:
--   Option+Shift+N/E/I/O and Meh+arrows, like Hyprland's window swap.
-- move pulls the focused window into the neighbouring tab group, or out of
--   its own: Control+Option+Shift+N/E/I/O, AeroSpace's join-with.
local SHORTCUTS: { { chord: string, action: ConfigAction, label: string } } = {
    { chord = "Option+N", action = wm.cmd.focus("left"), label = "Focus left" },
    { chord = "Option+E", action = wm.cmd.focus("down"), label = "Focus down" },
    { chord = "Option+I", action = wm.cmd.focus("up"), label = "Focus up" },
    { chord = "Option+O", action = wm.cmd.focus("right"), label = "Focus right" },
    { chord = "Option+Shift+N", action = wm.cmd.moveColumn("left"), label = "Swap window left" },
    { chord = "Option+Shift+E", action = wm.cmd.moveColumn("down"), label = "Swap window down" },
    { chord = "Option+Shift+I", action = wm.cmd.moveColumn("up"), label = "Swap window up" },
    { chord = "Option+Shift+O", action = wm.cmd.moveColumn("right"), label = "Swap window right" },
    { chord = "Control+Option+Shift+Left Arrow", action = wm.cmd.moveColumn("left"), label = "Swap window left" },
    { chord = "Control+Option+Shift+Down Arrow", action = wm.cmd.moveColumn("down"), label = "Swap window down" },
    { chord = "Control+Option+Shift+Up Arrow", action = wm.cmd.moveColumn("up"), label = "Swap window up" },
    { chord = "Control+Option+Shift+Right Arrow", action = wm.cmd.moveColumn("right"), label = "Swap window right" },
    { chord = "Control+Option+Shift+N", action = wm.cmd.move("left"), label = "Join window left" },
    { chord = "Control+Option+Shift+E", action = wm.cmd.move("down"), label = "Join window down" },
    { chord = "Control+Option+Shift+I", action = wm.cmd.move("up"), label = "Join window up" },
    { chord = "Control+Option+Shift+O", action = wm.cmd.move("right"), label = "Join window right" },
    { chord = "Control+Option+Shift+1", action = wm.cmd.switchWorkspace(1), label = "Workspace 1" },
    { chord = "Control+Option+Shift+2", action = wm.cmd.switchWorkspace(2), label = "Workspace 2" },
    { chord = "Control+Option+Shift+3", action = wm.cmd.switchWorkspace(3), label = "Workspace 3" },
    { chord = "Control+Option+Shift+4", action = wm.cmd.switchWorkspace(4), label = "Workspace 4" },
    { chord = "Control+Option+Shift+5", action = wm.cmd.switchWorkspace(5), label = "Workspace 5" },
    { chord = "Control+Option+Shift+6", action = wm.cmd.switchWorkspace(6), label = "Workspace 6" },
    { chord = "Control+Option+Shift+7", action = wm.cmd.switchWorkspace(7), label = "Workspace 7" },
    { chord = "Control+Option+Shift+Command+1", action = wm.cmd.moveToWorkspace(1), label = "Move window to workspace 1" },
    { chord = "Control+Option+Shift+Command+2", action = wm.cmd.moveToWorkspace(2), label = "Move window to workspace 2" },
    { chord = "Control+Option+Shift+Command+3", action = wm.cmd.moveToWorkspace(3), label = "Move window to workspace 3" },
    { chord = "Control+Option+Shift+Command+4", action = wm.cmd.moveToWorkspace(4), label = "Move window to workspace 4" },
    { chord = "Control+Option+Shift+Command+5", action = wm.cmd.moveToWorkspace(5), label = "Move window to workspace 5" },
    { chord = "Control+Option+Shift+Command+6", action = wm.cmd.moveToWorkspace(6), label = "Move window to workspace 6" },
    { chord = "Control+Option+Shift+Command+7", action = wm.cmd.moveToWorkspace(7), label = "Move window to workspace 7" },
    { chord = "Option+Tab", action = wm.cmd.switchWorkspace("back-and-forth"), label = "Previous workspace" },
    { chord = "Option+Shift+R", action = wm.cmd.balanceSizes(), label = "Reset split sizes" },
    { chord = "Control+Command+T", action = wm.cmd.toggleFocusedWindowFloating(), label = "Toggle floating" },
}

for _, shortcut in SHORTCUTS do
    wm.keymap.set(shortcut.chord, shortcut.action, { label = shortcut.label })
end
wm.log("init.luau loaded with " .. #SHORTCUTS + 2 .. " shortcuts")

-- AeroSpace's tiles toggle: turn every split on the workspace, so side by side
-- becomes stacked and stacked becomes side by side. OmniWM refuses to replace
-- the tree while a tiled window is minimized, its app is hidden, or it is
-- fullscreen, in a scratchpad or on another Space. Name those windows instead
-- of letting that refusal surface as a script error.
wm.keymap.set("Control+Option+Shift+Period", function(ctx: ConfigContext)
    local tree = ctx.dwindle
    if not tree then
        return
    end
    local blocked: { string } = {}
    for _, window in ctx.workspaceWindows or {} do
        local elsewhere = window.layoutReason ~= nil and window.layoutReason ~= "standard"
        -- A tiled window of the shown workspace that is not visible for no
        -- layout reason is minimized or its app is hidden.
        local suppressed = window.minimized or window.appHidden or window.fullscreen or window.scratchpad
            or elsewhere or (window.visible == false and window.hiddenReason == nil)
        if window.mode ~= "floating" and suppressed then
            table.insert(blocked, window.app or window.bundleId or window.id)
        end
    end
    if #blocked > 0 then
        wm.notify("Splits not rotated. Restore these windows first: " .. table.concat(blocked, ", "))
        return
    end
    local nodes: { ConfigDwindleNode } = {}
    for index, node in tree.nodes do
        if node.kind == "split" then
            local turned = if node.orientation == "horizontal" then "vertical" else "horizontal"
            nodes[index] = { kind = "split", orientation = turned, ratio = node.ratio }
        else
            nodes[index] = node
        end
    end
    wm.dispatch("dwindle", "replace", {
        workspaceId = tree.workspaceId,
        revision = tree.revision,
        preselect = tree.preselect,
        nodes = nodes,
    })
end, { reads = { "dwindle", "workspaceWindows", "details" } })

-- AeroSpace's and Hyprland's "move workspace to next monitor": move the active
-- workspace to the next display in OmniWM's display order (left to right, then
-- top first), wrapping at the end. With one display there is nothing to do.
wm.keymap.set("Option+Shift+Tab", function(ctx: ConfigContext)
    local monitors, workspaces = ctx.monitors, ctx.workspaces
    if not monitors or #monitors < 2 or not workspaces or not ctx.workspace then
        return
    end
    if ctx.truncated and (ctx.truncated.monitors or ctx.truncated.workspaces) then
        return
    end
    local current: ConfigMonitorRow? = nil
    for _, row in workspaces do
        if row.name == ctx.workspace then
            for _, monitor in monitors do
                if monitor.id == row.monitor then
                    current = monitor
                end
            end
        end
    end
    local from = current
    if not from or not from.frame then
        return
    end
    local target = monitors[(table.find(monitors, from) or 1) % #monitors + 1]
    local to = target.frame
    if not to then
        return
    end
    -- ponytail: the direction is the dominant axis between the two display
    -- centres; OmniWM's explicit routing actions are the upgrade for a
    -- diagonal or L-shaped arrangement that this misroutes.
    local dx = (to.x + to.width / 2) - (from.frame.x + from.frame.width / 2)
    local dy = (to.y + to.height / 2) - (from.frame.y + from.frame.height / 2)
    local direction: Direction = if math.abs(dx) >= math.abs(dy)
        then (if dx >= 0 then "right" else "left")
        else (if dy >= 0 then "down" else "up")
    wm.dispatch("workspace", "move-to-monitor", ctx.workspace, direction, { force = true })
end, { reads = { "workspaces", "monitors", "frames" } })
