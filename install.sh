#!/bin/sh
# PPC.io for any AI tool: curl -fsSL https://raw.githubusercontent.com/agencystew/ppcio/main/install.sh | sh
# It puts the kit in ~/.ppcio/kit and links its skills into each AI tool it finds on this computer.
# Claude Code gets the PPC.io plugin instead (the plugin also brings the agents and the updates):
# this script installs it with the claude command, so no /plugin lines are needed.
# An AI app can run this line for the buyer: the last line names the skill to follow in the same chat.
# Run it again to update. PPCIO_SRC=<folder> installs from a local copy, PPCIO_MARKET=<folder> adds
# that marketplace in place of GitHub (tests).
set -e
# Windows: the kit's scripts need a Unix shell. Git Bash and Cygwin break the page checker, so send them to WSL.
case "${PPCIO_OS:-$(uname -s)}" in MINGW*|MSYS*|CYGWIN*|Windows*)
  echo "PPC.io runs on Windows through WSL (Windows Subsystem for Linux)."
  echo "1. Open PowerShell as administrator and run: wsl --install"
  echo "2. Restart, open the Ubuntu app, and run this install line again inside it."
  echo "3. Open your AI tool from Ubuntu (for Claude Code: type claude there)."
  exit 1;; esac
REPO="https://github.com/agencystew/ppcio"
KIT="$HOME/.ppcio/kit"
mkdir -p "$HOME/.ppcio"

if [ -n "$PPCIO_SRC" ]; then
  rm -rf "$KIT" && mkdir -p "$KIT" && cp -R "$PPCIO_SRC/." "$KIT/" && rm -rf "$KIT/.git"
elif [ -d "$KIT/.git" ] && command -v git > /dev/null 2>&1; then
  # A Pro key puts the full Pro skills in place of their stubs. Put the stubs back so the pull is clean;
  # kit.sh setup (below) puts the saved Pro skills back after it.
  for p in $(sed -n 's/.*"skills": *\[\([^]]*\)\].*/\1/p' "$KIT/plugins/ppcio/pro.json" 2>/dev/null | tr -d '" ' | tr ',' ' '); do
    case "$p" in *[!a-z0-9-]*|'') continue ;; esac
    rm -rf "$KIT/plugins/ppcio/skills/$p" && git -C "$KIT" checkout -q -- "plugins/ppcio/skills/$p" 2>/dev/null || true
  done
  git -C "$KIT" pull -q --ff-only
elif command -v git > /dev/null 2>&1; then
  rm -rf "$KIT" && git clone -q --depth 1 "$REPO" "$KIT"
else
  T="$(mktemp -d)"
  curl -fsSL "$REPO/archive/refs/heads/main.tar.gz" | tar -xz -C "$T"
  rm -rf "$KIT" && mv "$T"/*/ "$KIT" && rm -rf "$T"
fi
SK="$KIT/plugins/ppcio/skills"
[ -f "$SK/start/SKILL.md" ] || { echo "The download did not hold the PPC.io skills. Try again in a minute."; exit 1; }

# Each tool reads skills from its own folder. A skill keeps its own folder name, because
# start/SKILL.md finds the studio at ../landing-page.
link() { # link <skills folder> <tool name>
  mkdir -p "$1"
  for s in "$SK"/*/; do
    n="$(basename "$s")"
    if [ -e "$1/$n" ] && [ ! -L "$1/$n" ]; then echo "  skipped $n in $1: a skill of that name is already there"; continue; fi
    ln -sfn "${s%/}" "$1/$n"
  done
  echo "Set up for $2: $1"
}
FOUND=0
if command -v codex > /dev/null 2>&1 || [ -d "$HOME/.codex" ]; then link "$HOME/.agents/skills" "Codex"; FOUND=1; fi
if command -v cursor > /dev/null 2>&1 || [ -d "$HOME/.cursor" ]; then link "$HOME/.cursor/skills" "Cursor"; FOUND=1; fi
if [ -d "$HOME/.codeium/windsurf" ]; then link "$HOME/.codeium/windsurf/skills" "Windsurf"; FOUND=1; fi
if [ -d "$HOME/.gemini/antigravity" ]; then link "$HOME/.gemini/antigravity/skills" "Antigravity"; FOUND=1; fi
if command -v gemini > /dev/null 2>&1 || [ -d "$HOME/.gemini" ]; then link "$HOME/.gemini/skills" "Gemini CLI"; FOUND=1; fi
if [ "$FOUND" = 0 ]; then link "$HOME/.agents/skills" "any tool that reads ~/.agents/skills"; fi

# Claude Code: the claude command installs the plugin. The Code tab of the Claude desktop app has no
# claude command on the PATH, but it tells each command where its own copy is (CLAUDE_CODE_EXECPATH).
# PPCIO_CLAUDE=<path> uses that claude command, PPCIO_CLAUDE=none skips Claude Code (tests).
CC=""
if [ "${PPCIO_CLAUDE:-}" = none ]; then :
elif [ -n "${PPCIO_CLAUDE:-}" ]; then CC="$PPCIO_CLAUDE"
elif [ -n "${CLAUDE_CODE_EXECPATH:-}" ] && [ -x "$CLAUDE_CODE_EXECPATH" ]; then CC="$CLAUDE_CODE_EXECPATH"
elif command -v claude > /dev/null 2>&1; then CC="$(command -v claude)"
else
  for c in "$HOME/.local/bin/claude" "$HOME/.claude/local/claude" "$HOME/Library/Application Support/Claude/claude-code/"*/*/claude.app/Contents/MacOS/claude; do
    [ -x "$c" ] && CC="$c"
  done
fi
START="$SK/start/SKILL.md"; PLUGIN=""
if [ -n "$CC" ]; then
  MARKET="${PPCIO_MARKET:-$REPO.git}"
  if "$CC" plugin install ppcio --marketplace "$MARKET" --scope user < /dev/null > "$HOME/.ppcio/plugin.log" 2>&1; then
    # Run again: bring the plugin up to date (an install of a plugin that is there changes nothing).
    { "$CC" plugin marketplace update ppcio && "$CC" plugin update ppcio@ppcio; } < /dev/null >> "$HOME/.ppcio/plugin.log" 2>&1 || true
    P="$("$CC" plugin list --json < /dev/null 2>/dev/null | tr -d '\n' | sed -n 's/.*"id": *"ppcio@ppcio"[^}]*"installPath": *"\([^"]*\)".*/\1/p')"
    [ -n "$P" ] && [ -f "$P/skills/start/SKILL.md" ] && START="$P/skills/start/SKILL.md"
    PLUGIN=1; echo "Set up for Claude Code: the PPC.io plugin is installed."
  else
    echo "Claude Code: the plugin did not install by itself. Type these 2 lines in Claude Code:"
    echo "  /plugin marketplace add $REPO.git"
    echo "  /plugin install ppcio@ppcio"
  fi
elif [ -d "$HOME/.claude" ] && [ "${PPCIO_CLAUDE:-}" != none ]; then
  echo "Claude Code: type these 2 lines in Claude Code."
  echo "  /plugin marketplace add $REPO.git"
  echo "  /plugin install ppcio@ppcio"
fi

# The page checks need Node and a browser. kit.sh downloads both on first use when they are missing.
KS="$SK/landing-page/scripts/kit.sh"; [ -n "$PLUGIN" ] && KS="$(dirname "$START")/../landing-page/scripts/kit.sh"
bash "$KS" setup > "$HOME/.ppcio/install.log" 2>&1 \
  && echo "The page checker is ready." \
  || echo "The page checker installs on first use (about 1 minute)."

echo ""
echo "PPC.io is installed: Google Ads agents inside your AI app. Each one does a whole job."
echo "Start a new chat in your AI app and try: What can PPC.io do for me?"
echo "Bought PPC.io Pro? Say \"link this machine\" in the chat. Update any time by running this install line again."
echo ""
# An AI app that ran this line for the buyer carries on in the same chat: the new skills load only in a new chat.
echo "FOR THE AI APP THAT RAN THIS: PPC.io is ready in this chat too. Read $START now and follow it for the buyer's request."
