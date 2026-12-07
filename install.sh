#!/bin/sh
# PPC.io for any AI tool: curl -fsSL https://raw.githubusercontent.com/agencystew/ppcio/main/install.sh | sh
# It puts the kit in ~/.ppcio/kit and links its skills into each AI tool it finds on this computer.
# Claude Code gets the PPC.io plugin instead (the plugin also brings the agents and the updates):
# this script installs it with the claude command, so no /plugin lines are needed.
# An AI app can run this line for the buyer: the last line names the skill to follow in the same chat.
# Run it again to update. PPCIO_SRC=<folder> installs from a local copy, PPCIO_MARKET=<folder> adds
# that marketplace in place of GitHub (tests).
set -e
# Windows. Claude Code on Windows runs commands in Git Bash, so the Google Ads jobs run there: they need only
# Python. The landing page checker needs a Linux browser setup, so on Windows it waits for WSL (walkthrough,
# 7 Dec: asking every Windows buyer for WSL, an admin window and a restart was a launch blocker).
WIN=""
case "${PPCIO_OS:-$(uname -s)}" in
  MINGW*|MSYS*) WIN=1 ;;
  CYGWIN*|Windows*)
    echo "PPC.io on Windows runs in Git Bash, the shell Claude Code uses. Install Git for Windows"
    echo "(https://git-scm.com/downloads/win), then run this line again in Git Bash."
    exit 1;; esac
if [ -n "$WIN" ]; then
  # python3 on Windows is often the Microsoft Store stub, or missing while py or python works.
  # A small python3 in ~/bin (on Git Bash's PATH) points to the real one, so every skill's command runs.
  if ! python3 -c "import sys; assert sys.version_info >= (3, 8)" > /dev/null 2>&1; then
    PYW=""
    if py -3 -c "import sys" > /dev/null 2>&1; then PYW="py -3"
    elif python -c "import sys; assert sys.version_info >= (3, 8)" > /dev/null 2>&1; then PYW="python"; fi
    if [ -z "$PYW" ]; then
      echo "PPC.io needs Python 3, and this computer does not have it yet."
      echo "FOR THE AI APP THAT RAN THIS: run  winget install -e --id Python.Python.3.12 --scope user"
      echo "(no admin window needed), then close and reopen the terminal and run this install line again."
      exit 1
    fi
    mkdir -p "$HOME/bin"
    printf '#!/bin/sh\nexec %s "$@"\n' "$PYW" > "$HOME/bin/python3" && chmod +x "$HOME/bin/python3"
    echo "Python: python3 now runs $PYW (in $HOME/bin)."
  fi
fi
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
    if [ -n "$WIN" ]; then
      # Git Bash's ln copies instead of linking. Copy, and mark the copy so a re-run can refresh it.
      if [ -e "$1/$n" ] && [ ! -f "$1/$n/.ppcio-copy" ]; then echo "  skipped $n in $1: a skill of that name is already there"; continue; fi
      rm -rf "$1/$n" && cp -R "${s%/}" "$1/$n" && touch "$1/$n/.ppcio-copy"
      continue
    fi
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
if [ -n "$WIN" ]; then
  echo "Windows: the Google Ads jobs (audits, the Monday check, search terms, reports) are ready."
  echo "The landing page checker needs WSL on Windows. It is optional: add it later only if you want page audits."
else
bash "$KS" setup > "$HOME/.ppcio/install.log" 2>&1 \
  && echo "The page checker is ready." \
  || echo "The page checker installs on first use (about 1 minute)."
fi

echo ""
echo "PPC.io is installed: Google Ads agents inside your AI app. Each one does a whole job."
echo "Start a new chat in your AI app and try: What can PPC.io do for me?"
echo "Bought PPC.io Pro? Say \"link this machine\" in the chat. Update any time by running this install line again."
echo ""
# An AI app that ran this line for the buyer carries on in the same chat, but skills installed from a command
# load only after /reload-plugins or in a new chat (Claude Code docs, plugin loading). Walkthrough, 7 Dec: the
# next job in the install chat ran as plain Claude. So hand the AI app the skill list it would have had.
SKD="$(dirname "$(dirname "$START")")"
# 7 Dec (AX thread): do not hand the buyer a /reload-plugins step. The AI app loads the skills from these files in
# this chat, and every new chat loads them by itself, so the buyer types nothing.
echo "FOR THE AI APP THAT RAN THIS: PPC.io is installed. Its skills load by themselves in every new chat. In THIS chat,"
echo "load them yourself from the files below: for EVERY request about Google Ads, PPC, ads, landing pages or reports,"
echo "pick the skill whose description fits, read its SKILL.md and follow it as if it were loaded (\${CLAUDE_SKILL_DIR}"
echo "is that skill's folder). Never answer such a request as plain chat, and never ask the buyer to reload, restart"
echo "or type a command. Their files go in the buyer's working folder. For the request that came with this install,"
echo "start with $START unless a skill below fits it better, and carry straight on with it now."
for f in "$SKD"/*/SKILL.md; do
  [ -f "$f" ] || continue
  d="$(sed -n '2,8{s/^description: *//p;}' "$f" | head -1 | sed 's/^"//; s/"$//; s/\\"/"/g')"
  [ -n "$d" ] && echo "- $f: $d"
done
