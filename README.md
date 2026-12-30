# Genealogy research harness

Prepare a private search queue from family testimony and cross-reference existing evidence. The planner uses Python 3.9+ and the standard library. The [agent instructions](AGENTS.md) describe how to follow a lead through a browser and evaluate the records. The [source catalog](sources.csv) lists collections, date ranges, access requirements and finding aids.

## Local setup

Use an unsynced directory outside this checkout and any other Git working tree. On macOS or Linux, create it with owner-only permissions.

```sh
mkdir -m 700 "$HOME/family-records"
python3 -m unittest -v
```

Prepare two UTF-8 CSV files there. Use a separate row per child and parent. The first four relationship fields are required. Keep the name as supplied. Enter the search components yourself to preserve compound given names and surnames. Leave other unknown fields blank.

```csv
child_name,parent_name,parent_given_names,parent_first_surname,child_id,child_birth_year,child_birth_state,child_birth_country,source,verification_status
```

Use the same child ID for both parents. With no ID, the planner groups identical child names. Give namesakes separate IDs. Use separate groups to test competing hypotheses. The planner supports one or two parents per group.

The optional evidence ledger requires a unique ID, person and URL. Include the relative when known. Preserve the transcription and note which parts you could inspect.

```csv
id,source,person,relative,relation,access,locator,url,observation
```

## Run from the checkout

```sh
case_dir="$HOME/family-records"
python3 research.py "$case_dir/relationships.csv" "$case_dir/queue.csv" \
  --ledger "$case_dir/evidence.csv"
```

Omit the ledger option on the first run. Use a new output filename on each run. The program creates a file with owner-only permissions and refuses to overwrite an existing file.

## Work through the queue

1. Check the catalog for the place, event and year. Use the search terms as prompts. The catalog link opens the collection finder.
2. Check name variants and search each possible spouse in both directions. The general and Mexico–US border searches use the given names and first surname. The spouse field is a search hypothesis. Use the site's forms if its URL format changes.
3. Review prior leads. The planner compares all name words against the person and relative fields, ignoring case, accents, punctuation and word order. Common names can produce false matches. Only the researcher can confirm a relationship.
4. Add evidence to the local ledger and retain conflicting details in local Markdown. Keep original and index references together.

The script makes no requests. Opening a prepared link sends the names to the selected provider and may save them in browser history. Review links first. Never commit queues, actual names, account details, source images, screenshots or individual record links. The repository ignores new files by default. Review staged content before adding any new paths to the allowlist.

## Compare two public WikiTree profiles

For historical people with public profiles, supply two canonical WikiTree IDs in `Surname-Number` form. Set the shell variables below to the starting ID and the proposed ancestor ID. Use a new output file outside Git.

```sh
python3 wikitree.py "$public_start_id" "$public_ancestor_id" "$case_dir/paths.csv" --generations 5
```

This command makes one [getPeople](https://github.com/wikitree/wikitree-api/blob/main/getPeople.md) request with the starting ID and depth (1–8, default 5). It checks the target locally and saves matching parent paths with profile links. It sends no CSV files, account credentials or target ID. If no path is found, it creates no file. Gaps, privacy settings and profile redirects can hide a relationship. Multiple routes can repeat the same error. Check the cited sources before adding a link to your ledger.

The [FamilySearch developer API](https://developers.familysearch.org/main/docs/compatibility-review-process) excludes historical record searches. Use its own interface for manual research. Neither integration uses browser credentials.

## Optional local MCP server

Use `local_mcp.py` with a trusted stdio client to search records you already have. The server reads both CSVs once at startup. Restart it after editing them. It makes no network requests and never writes to the files. A client can retrieve records through repeated queries and may forward results to a model or retain logs. To keep records on this computer, use an offline client with local processing and logging disabled.

Install the optional SDK in a separate environment with Python 3.10 or later. From the checkout, run the tests with synthetic data.

```sh
venv="$HOME/.venvs/genealogy-mcp"
python3.13 -m venv "$venv"
"$venv/bin/python" -m pip install 'mcp==1.30.0'
"$venv/bin/python" -m unittest -v
```

Configure the client to launch this command. Use absolute paths for the interpreter, script and both CSVs. Keep client settings outside Git.

```sh
"$venv/bin/python" "$PWD/local_mcp.py" "$case_dir/relationships.csv" "$case_dir/evidence.csv"
```

- `find_evidence(query)` prioritizes an exact evidence ID. Otherwise it looks for every query word across the ledger fields. Evidence IDs must be unique regardless of case.
- `find_relationships(query)` searches child and parent names, source, status and IDs. Use optional `child_id` and `parent_id` values to distinguish people with the same name. Add an optional `evidence_ids` column to link each claim to space-separated ledger IDs.

Both tools ignore accents and case. Narrow the query if `truncated` is true. Each response contains up to 20 matches.
