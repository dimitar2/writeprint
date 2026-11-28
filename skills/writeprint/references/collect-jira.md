# Collecting Jira texts

Goal: every issue the person created or commented on (their descriptions and comments), with the other comments
in those issues for context and baseline.

## With the person's Atlassian connector

1. Get the person's account id (the connector's user-info tool) and the site's cloud id (accessible resources).
   If they use several Jira sites, collect each site separately; a connector may reach only one site at a time,
   so finish one, then ask them to switch.
2. Search with JQL, newest last so pages are stable:
   `reporter = "<accountId>" OR issue in updatedBy("<accountId>") ORDER BY key ASC`
   Narrow by project (`project = ABC AND (...)`) when a project is its own channel.
   Request the fields `summary, issuetype, status, created, reporter, description, comment`, 100 results per
   page, and the full view so comment bodies are complete.
3. Large results are saved to a file by the tool. Move each page file into `writeprint-data/raw/jira/` as
   `p01.json`, `p02.json`, ... and do not print the pages into the conversation (it wastes context). Continue
   with the next-page token until there is none.
4. Import: `import_jira.py --channel <name> --me <accountId> --json raw/jira/*.json --skip-types Test`.
   Issue types that are not prose (test cases, automated tasks) belong in `--skip-types`.
5. The connector returns at most about 20 comments per issue. The importer prints the issues that have more.
   Long threads matter (they show how the person argues and follows up), so ask the person to export them:
   in Jira, open Filters > Advanced search, paste `key in (<the printed list>)`, then Export > Export XML.
   One export holds up to 1,000 issues. They put the file in the connected folder (or attach it); stage it into
   `raw/jira/` and rerun the importer with `--xml raw/jira/*.xml` added. XML comments replace the truncated ones.

## Without a connector

Ask for XML exports from Jira's issue search with
`reporter = currentUser() OR issue in updatedBy(currentUser()) ORDER BY created ASC`, split by year when there
are more than 1,000 issues (`AND created >= "2023-01-01" AND created < "2024-01-01"`). The XML holds every
comment and the descriptions. Who is "me": the account id or user name in the XML's `author` attributes, which
the importer prints in its summary when nothing matches.

## Notes

- Comments are the richest source. Issue descriptions follow a template more often; the profile should treat
  tickets (title + description) and comments as separate sections of the Jira channel.
- Mentions are kept as `@[Name]` for context; the analysis uses only where a mention sits, never who it is.
- Comments edited by someone else are kept but never used in blind tests.
- If the person writes to customers in one project and to their own team in another, compare the two in the
  analysis; if they differ clearly, make them two channels.
