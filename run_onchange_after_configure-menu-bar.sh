#!/bin/sh
# OmniWM starts from Login Items and reloads its settings when they are saved, so
# this hook owns only the menu-bar preferences that the retired desktop-bar stack
# hook wrote. OmniWM's workspace bar overlaps the auto-hidden menu bar, and macOS
# reveals the native bar at the top edge.
# macOS 26+ stores this dropdown as a two-key combo in NSGlobalDomain
# (verified 2026-11-16 on macOS 27):
#   Always:          _HIHideMenuBar=true   AppleMenuBarVisibleInFullscreen=false
# _HIHideMenuBar must NOT be deleted or the combo decodes as "In Full Screen Only"
# and the bar stays visible.
set -eu
defaults write NSGlobalDomain _HIHideMenuBar -bool true
defaults write NSGlobalDomain AppleMenuBarVisibleInFullscreen -bool false
