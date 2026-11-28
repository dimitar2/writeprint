# Collecting email texts

Goal: emails the person wrote (new emails, replies, forwards with their own text), cut down to what they wrote,
plus the emails they replied to for context and baseline.

## With the person's Microsoft 365 / Outlook connector

1. List messages in the **Sent Items** folder, newest first, with the fields `id, internetMessageId,
   conversationId, subject, from, toRecipients, sentDateTime, body, uniqueBody, isDraft`. `uniqueBody` holds only
   the new part of a reply, which saves the quote-stripping step; request it when the tool allows.
2. Page through until the start of the period, but skip everything from the AI cut-off on.
3. For context and baseline, fetch the messages in the same conversations from the Inbox (by `conversationId`)
   for a few hundred threads.
4. Save the raw JSON the tool returns into `writeprint-data/raw/email/` (one file per page). Do not print the pages
   into the conversation.
5. Import: `import_email.py --channel email --me <address> [--me <alias>] --graph raw/email/*.json`.

If the connector only returns previews or plain text, that is fine; the importer removes reply history
("On ... wrote:", "From: / Sent:" blocks, "-----Original Message-----") and repeated signature blocks.

## With exported files

- **Outlook desktop (Windows / Mac)**: open Sent Items, select the messages (Ctrl+A for a whole year after sorting
  by date), drag them into a folder. They become `.msg` files (Windows) or `.eml` (Mac). Do the same for the
  Inbox if they want context. Import with `--msg <folder>` (needs `pip install extract-msg`) or `--eml <folder>`.
- **Gmail**: Google Takeout > Mail > choose labels (Sent) > `.mbox`. Import with `--mbox`.
- **Thunderbird / Apple Mail**: export or drag messages as `.eml`, or use the mbox files directly.

Large mailboxes: start with the last two to three years before the cut-off; 500-1,000 sent emails are plenty.

## Notes

- Signature blocks (lines repeated at the end of many emails) are removed; short sign-offs ("Best regards,",
  "Thanks,") are kept because they are part of the style. Check the importer's printed list of removed lines.
- Automatic replies, calendar responses, newsletters and no-reply senders are excluded.
- Emails to customers and to colleagues often differ. Note the recipient type in the analysis (internal vs
  external domain) and describe both registers in the profile if they differ.
- Forwarded emails count only for the text the person added above the forwarded part.
