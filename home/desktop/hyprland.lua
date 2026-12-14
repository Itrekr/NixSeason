-- Personal NixOS desktop
-- Version 0.3

hl.monitor({
    output = "",
    mode = "preferred",
    position = "auto",
    scale = "auto",
})

local data_home = os.getenv("XDG_DATA_HOME") or (os.getenv("HOME") .. "/.local/share")
local state_home = os.getenv("XDG_STATE_HOME") or (os.getenv("HOME") .. "/.local/state")
local cursor_theme = "Adwaita"
local cursor_file = io.open(state_home .. "/seasonal-nixos/cursor-theme", "r")
if cursor_file then
    local saved = cursor_file:read("*l")
    cursor_file:close()
    if saved and saved:match("^[%w%-]+$") then cursor_theme = saved end
end
hl.env("XCURSOR_THEME", cursor_theme)
hl.env("XCURSOR_PATH", data_home .. "/icons:" .. (os.getenv("XCURSOR_PATH") or (os.getenv("HOME") .. "/.icons:/etc/profiles/per-user/" .. os.getenv("USER") .. "/share/icons:/run/current-system/sw/share/icons")))
hl.env("XCURSOR_SIZE", "24")
hl.env("HYPRCURSOR_SIZE", "24")

-- Appearance

hl.config({
    cursor = { enable_hyprcursor = false },
    general = {
        gaps_in = 8,
        gaps_out = 12,
        border_size = 2,
        layout = "dwindle",
        resize_on_border = true,

        col = {
            active_border = "rgba(7ea7bfff)",
            inactive_border = "rgba(30465799)",
        },
    },

    decoration = {
        rounding = 12,
        active_opacity = 1.0,
        inactive_opacity = 1.0,

        shadow = {
            enabled = true,
            range = 12,
            render_power = 3,
            color = "rgba(00000055)",
        },

        blur = {
            enabled = true,
            size = 8,
            passes = 3,
            variant = "kawase",
            ignore_opacity = true,
            new_optimizations = true,
            xray = false,
            noise = 0.008,
            vibrancy = 0.16,
        },
    },

    animations = {
        enabled = true,
    },

    input = {
        kb_layout = "us",
        follow_mouse = 1,

        touchpad = {
            natural_scroll = true,
        },
    },

    misc = {
        disable_hyprland_logo = true,
        disable_splash_rendering = true,
    },
})

-- Background-only glass for the launcher and notifications.
hl.layer_rule({ name = "seasonal-fuzzel-glass", match = { namespace = "fuzzel" }, blur = true, ignore_alpha = 0.12 })
hl.layer_rule({ name = "seasonal-notification-glass", match = { namespace = "notifications" }, blur = true, ignore_alpha = 0.12 })

-- Restore the last selected motion profile on every config reload.
local motion_dir = (os.getenv("XDG_CONFIG_HOME") or (os.getenv("HOME") .. "/.config")) .. "/hypr/seasonal-motion"
local motion_profile = "neutral"
local motion_file = io.open(state_home .. "/seasonal-nixos/motion-profile", "r")
if motion_file then
    local saved = motion_file:read("*l")
    motion_file:close()
    local valid = {spring=true, summer=true, autumn=true, winter=true, neutral=true, off=true}
    if saved and valid[saved] then motion_profile = saved end
end
dofile(motion_dir .. "/curves.lua")
dofile(motion_dir .. "/" .. motion_profile .. ".lua")

-- Restore runtime plugin settings after a compositor configuration reload.
hl.on("config.reloaded", function()
    hl.exec_cmd("seasonal-effects refresh")
end)

-- Startup applications

hl.on("hyprland.start", function()
    hl.exec_cmd("seasonal-waybar")
    hl.exec_cmd("hyprpaper")
    hl.exec_cmd("seasonal-mako")
    hl.exec_cmd("hypridle")
    hl.exec_cmd("seasonal-session-start")
end)

-- Keybinding helpers

local function bind(key, action)
    hl.bind("SUPER + " .. key, action)
end

local function run(key, command)
    bind(key, hl.dsp.exec_cmd(command))
end

-- Applications

run("Return", "seasonal-foot")
run("B", "firefox")
run("D", "seasonal-fuzzel")
run("SHIFT + D", "session-menu")
run("Escape", "seasonal-lock")

-- Window management

bind("Q", hl.dsp.window.close())
bind("V", hl.dsp.window.float({ action = "toggle" }))
bind("F", hl.dsp.window.fullscreen({ action = "toggle" }))

-- Vim-style navigation

local directions = {
    H = "left",
    J = "down",
    K = "up",
    L = "right",
}

for key, direction in pairs(directions) do
    bind(key, hl.dsp.focus({
        direction = direction,
    }))

    bind("SHIFT + " .. key, hl.dsp.window.move({
        direction = direction,
    }))
end

-- Twelve workspaces

local workspaceKeys = {
    "1", "2", "3", "4", "5", "6",
    "7", "8", "9", "0", "minus", "equal"
}

for index, key in ipairs(workspaceKeys) do
    bind(key, hl.dsp.focus({
        workspace = index,
    }))

    bind("SHIFT + " .. key, hl.dsp.window.move({
        workspace = index,
    }))
end

-- Mouse controls

hl.bind("SUPER + mouse:272",
    hl.dsp.window.drag(), { mouse = true })

hl.bind("SUPER + mouse:273",
    hl.dsp.window.resize(), { mouse = true })

-- Volume controls

hl.bind("XF86AudioRaiseVolume",
    hl.dsp.exec_cmd("wpctl set-volume -l 1 @DEFAULT_AUDIO_SINK@ 5%+"),
    { locked = true, repeating = true })

hl.bind("XF86AudioLowerVolume",
    hl.dsp.exec_cmd("wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-"),
    { locked = true, repeating = true })

hl.bind("XF86AudioMute",
    hl.dsp.exec_cmd("wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle"),
    { locked = true })

-- Brightness controls for Framework

hl.bind("XF86MonBrightnessUp",
    hl.dsp.exec_cmd("brightnessctl set 5%+"),
    { repeating = true })

hl.bind("XF86MonBrightnessDown",
    hl.dsp.exec_cmd("brightnessctl set 5%-"),
    { repeating = true })
