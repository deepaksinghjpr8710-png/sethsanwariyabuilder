#!/usr/bin/env bash
# Double-click this, then work in Excel. Every save updates the website.
exec "$(dirname "$0")/update-site.sh" --watch "$@"
