# Delivering the personal skill

## Cowork (Claude desktop app)

1. Write the folder `<name>-voice/` (SKILL.md, check_words.py, lexicon.json, checks.json, README.md) into the
   person's connected folder, next to `writeprint-data/`. Tell them the folder and file names.
2. Make sure the "Word check files" section of SKILL.md names that folder's real path on their computer and says
   how to run the checker (shell on their computer if available; otherwise copy the three files into the
   workspace and run them there).
3. Show the skill as a save card with the propose_skills tool: kind "new", name `<name>-voice`, the description
   from the frontmatter, and the full SKILL.md as `skillMd`. The card saves the instructions; the checker files
   stay in the folder.
4. For later changes (after more corrections or a refresh), propose edits to the saved skill instead of a new one:
   read the current SKILL.md first, then send only the changed parts as `edits`.

## Claude Code

Copy the folder to `~/.claude/skills/<name>-voice/` (personal, all projects) or `.claude/skills/<name>-voice/` in
one project. In SKILL.md, point the checker at the skill's own folder. The skill is available in the next session.

## Other assistants

SKILL.md is plain Markdown. For assistants without skills, the person can paste section 0 to section 3 into custom
instructions; the word check then needs to be run by hand.

## What not to do

- Do not publish the personal skill, the test pages or `writeprint-data/` anywhere, and do not commit them to a
  shared repository. The skill holds examples of the person's texts and their vocabulary; if they want to share it,
  suggest removing the examples first.
- Do not install the skill for anyone but the person it describes.

## Closing summary for the person

- Texts used per channel and period, and the cut-off date
- Blind-test score per round
- The 5 most important rules (section 0 and the strongest habits)
- Where the skill and the data are saved
- How to keep it current: "refresh my writeprint" (writeprint-refresh) to add new texts or a new channel
