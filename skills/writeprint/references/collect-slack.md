# Collecting Slack texts

Goal: the person's messages (channel messages, thread replies, and DMs if they agree), each with the message it
replied to, plus other people's messages in the same channels for the baseline.

## With the person's Slack connector

1. Find the person's Slack user id (the connector's profile or user lookup tool).
2. Search their own messages: query `from:<@USERID>` (or `from:me`), newest first, page through all results.
   Narrow with `in:#channel` or `before:` / `after:` dates if the volume is large. Skip the AI era: stop at the
   cut-off date (`before:<cutoff>`).
3. For context and baseline, read the channel history or thread replies around a sample of their messages
   (threads where they replied, plus recent history of the channels they post in most).
4. Save what the tools return as JSON lines in `writeprint-data/raw/slack/`, one message per line, keeping the
   original fields: `{"channel": "<name or id>", "user": "<user id>", "user_name": "<name>", "text": "<text as
   returned>", "ts": "<ts>", "thread_ts": "<ts or empty>"}`. Keep Slack's own markup in `text` (`<@U123>`,
   `<url|label>`, `*bold*`); the importer converts it. Do not paraphrase or clean the text by hand.
5. Import: `import_slack.py --channel slack --me <USERID> --json raw/slack/*.jsonl`.

Search results often cut long messages or leave out thread context; when a message looks cut, fetch it again from
the conversation history.

## With a Slack export

- Workspace owners and admins can export (Settings > Import/Export > Export). Public channels are included; private
  channels and DMs only on plans that allow it.
- The export is a .zip with `users.json`, `channels.json` and one folder per channel. Stage the zip into
  `raw/slack/` and import: `import_slack.py --channel slack --me <USERID or display name> --export raw/slack/<file>.zip`.
- `--only general,dev-team` limits it to some channels.

## Notes

- Bot messages, joins, topic changes and other system messages are excluded automatically.
- DMs and private channels: ask before using them. They often show the most natural voice, but they are also the
  most private. The baseline from DMs is only the other person in that DM.
- Slack voice often differs between quick replies and long posts (announcements, incident summaries). The text
  types in the analysis should cover both.
- Emoji and reactions: emoji in text are measured; reactions are not text and are ignored.
