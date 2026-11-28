# Setup interview

Ask these with AskUserQuestion (up to 4 questions per call, two calls). Put the recommended option first. Record
every answer in `writeprint-data/NOTES.md`.

## First call

1. **Channels** (multi-select): "Which tools should your writing style be learned from?"
   - Jira (tickets and comments)
   - Slack (messages)
   - Email (Outlook / Microsoft 365, Gmail, or exported files)
   - Other (Teams, Confluence, documents, notes - via a file export)
   Each tool becomes a channel with its own profile. If the person writes very differently in two places within one
   tool (for example a customer Jira and an internal Jira), offer to make them two channels.

2. **AI cut-off**: "From when did you start writing with AI help (ChatGPT, Claude, Copilot, Grammarly rewrites)?"
   - Options: "I never did", "About this year: <month>", "Earlier", plus Other for an exact month.
   Use the first day of that month as `--cutoff`. If unsure, pick the earlier date: losing a few months of text
   costs less than learning AI phrasing.

3. **Quoting**: "How do you quote other people in your texts?" (multi-select)
   - Quote blocks (`>`): always handled
   - Italics: `--italic-quotes all` (every italic span is treated as a quote and dropped from the word list)
   - Quotation marks around long passages: add `--quoted-strings`
   - Email reply history: handled by the email importer
   If they use italics mostly for emphasis, use `--italic-quotes long` (only whole-line or 6+ word italics count as
   quotes).

4. **Language**: "Which language do you write in, per tool?" Offer the detected or likely ones. Mixed-language
   channels: use the main language; English uses EFLAW and word forms via lemminflect, other languages use LIX and
   simplemma.

## Second call

5. **Readability goal**: "Should drafts match your usual readability, or aim a little easier?"
   - Match my usual writing (warn only when a draft is harder than 9 in 10 of my own texts)
   - A little easier than usual (`--easier`: warn at EFLAW 26 / LIX 40)
   Explain in one line: lower EFLAW or LIX means easier to read; see `readability.md`.

6. **Skill name**: suggest `<first-name>-voice`, lowercase with hyphens. One skill holds all channels.

7. **Where to save**: a connected folder on their computer (Cowork) or the personal skills folder (Claude Code).
   The working data (`writeprint-data/`) holds their texts; keep it next to the skill or in the same folder, and
   never in a git repository that is pushed anywhere.

8. **Helper agent for blind tests**: "The blind tests work best when a separate agent writes the drafts without
   ever seeing your original texts. It uses extra tokens. OK to use it?"
   - Yes (recommended)
   - No: then drafts are written in this conversation from the briefs only, and the test is weaker, because this
     conversation has read the originals. Say so in the results.

## Identity check

Before collecting, confirm the ids that mean "me":
- Jira: the account id from the connector's user-info tool, or the name shown in exports.
- Slack: the user id (U...), display name and real name.
- Email: every address and alias they send from.
If the person asks to profile someone else, decline (see the ground rules) and offer to build their own.
