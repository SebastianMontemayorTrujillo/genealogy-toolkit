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
