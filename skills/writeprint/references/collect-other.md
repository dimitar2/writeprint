# Collecting other texts

For Teams chats, Confluence pages, documents, blog posts, notes or any tool without a dedicated importer.

## Formats `import_generic.py` reads

- **Files**: `.txt`, `.md`, `.html` files or folders; each file is one text by the person. The date is the file's
  modified time, or a `YYYY-MM-DD` in the file name with `--date-from-name`.
- **Tables**: `.csv` or `.jsonl`, one text per row. Column names are matched loosely: `text|body|message|content`,
  `date|created|timestamp|time`, `author|from|user|sender`, `thread|conversation|channel`, `title|subject`.
  With an author column, only rows matching `--me` are the person's; other rows become context and baseline.

```
python3 scripts/import_generic.py --channel teams --me "Jane Doe" --table raw/teams/chat.csv --out corpus/teams.jsonl
python3 scripts/import_generic.py --channel blog --files raw/blog/ --date-from-name --out corpus/blog.jsonl
```

## Sources

- **Teams**: the person's own chat export (Microsoft account privacy page > download your data), or a
  connector's message results saved as JSON lines with `author`, `text`, `date`, `conversation`.
- **Confluence**: the Atlassian connector can fetch pages the person created; save each page body as a `.html`
  or `.md` file. Long documents follow templates; use them mainly for vocabulary (`--core-channels` in
  `build_lexicon.py` without this channel) unless the person writes them freely.
- **Word / Google Docs**: export as `.txt` or `.html` first.

Edited-by-many documents are not one person's voice. Use only texts the person wrote alone.
