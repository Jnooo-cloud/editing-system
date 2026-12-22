---
description: Set up Autocut Kit on this computer, or check it after an update
---
Run Autocut Kit's setup: `sh "${CLAUDE_PLUGIN_ROOT}/skills/autocut-kit/setup/setup.sh"`, and keep going until it prints
READY. It fetches everything the kit needs into the kit's own folder (`~/autocut-kit/`), so nothing needs installing by
hand: if a line says MISSING, do the fix it prints yourself, then run setup again. Tell the creator in plain words
what it's doing while it runs (the first time takes 10 to 20 minutes). If it says it moved an old Autocut Kit out of the way,
tell them in one line (their style and videos are untouched) and that the next session uses the new one. When it
prints READY, say so in one line and pass on its credit line. Then, if there's no style yet (`~/autocut-kit/style/style.json`, or `$AUTOCUT_KIT_HOME/style/` when
that's set, is missing), tell them the next step is building their style: type `/autocut-kit-style` (in Claude Code
it shows as `/autocut-kit:autocut-kit-style`). Don't ask for a clip yet. If they already have a style, ask what clip they
want to edit first.
