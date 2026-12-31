# Genealogy research harness

Prepare a private search queue from family testimony and cross-reference existing evidence. The planner uses Python 3.9+ and the standard library. The [agent instructions](AGENTS.md) describe how to follow a lead through a browser and evaluate the records. The [source catalog](sources.csv) lists collections, date ranges, access requirements and finding aids.

## A prompt for comparing two families

Open this checkout in a local coding assistant. Substitute the private folder and starting IDs in the prompt. Keep all case files outside the checkout. Use a fully offline assistant for confidential records.

> Find the nearest shared ancestors of A1 in left.csv and B1 in right.csv under my private family-records folder. Use common.py and the identity matches I reviewed in pairs.csv. Keep the search offline. Show both paths, the generation counts, evidence IDs and the weakest link for each candidate. Distinguish what records say from assumptions. If the map is missing, suggest candidates to review without merging anyone. Give me the next record that would resolve each important uncertainty.

If starting from family recollections, ask the assistant to organize them into the relationship format below, assign stable IDs, and use the planner before comparing. Matching names alone cannot establish shared ancestry.

## Draw a private SVG family tree

> From relationships.csv in my private family-records folder, draw a top-down SVG starting at A1. Include every known branch and a second view of the first six generations. Preserve disputed links, show me where the evidence runs out and verify the drawings locally. Keep all names and exports outside Git.

Use the comparison CSV format below. Python 3.9+ and the standard library produce a standalone SVG with selectable text. The command runs offline. Choose a new filename for each drawing. The optional highlights take exact IDs and affect appearance only.

```sh
case_dir="$HOME/family-records"
python3 pedigree.py "$case_dir/relationships.csv" A1 "$case_dir/tree.svg"
python3 pedigree.py "$case_dir/relationships.csv" A1 "$case_dir/close.svg" --generations 6 --highlight A2 A3
```

### Reading and reproducing the layout

1. Count the starting person as generation 01. Read downward to earlier generations. Enter each person's parents in the desired left-to-right order. A missing parent leaves the branch incomplete. No placeholder or inferred spouse is added.
2. Each row follows the order of the children above it. Curves join the centers of the corresponding cards. The first two two-parent splits on each path determine the four branch colors. Single links preserve the current color.
3. A shared ancestor repeats on each applicable path. The header counts distinct IDs. Bracketed numbers separate different people with the same display name within that drawing. Hover over a card in a browser to check its ID, the child it connects to, the original status and evidence IDs.
4. Solid lines use the supplied statuses `documented_parents`, `documented_via_child_baptism`, `documented` or `verified`. Dots indicate `family_reported` or `family_confirmed`. Dashes and a question mark mark every other status, including blank, conflicting and compiled links. Each style applies to one parent link. Check every step of a proposed route in the ledger.
5. Dark green marks the starting person and any requested highlights. Use stable IDs when comparing two drawings. The renderer stops on cycles, inconsistent IDs, duplicate links, more than two parents, or over 4,096 displayed positions. For a large tree, choose a nearer ancestor or limit the depth.

The SVG includes names, IDs and evidence references, even in tooltips. Keep it private. To share a redacted view, prepare a separate approved CSV with safe labels and IDs and render it again. Read the [agent instructions](AGENTS.md) for optional local preview and checks.

## Compare local trees

The comparison needs four UTF-8 CSV columns, `child_id,child_name,parent_id,parent_name`. Repeat a person's ID and display name consistently across their rows. Keep variants in the evidence ledger. Include `verification_status` and `evidence_ids` to retain uncertainty on each link. Keep competing hypotheses in separate snapshots. The comparator follows every supplied edge, including tentative ones.

For two separate files, prepare a small private `pairs.csv` with columns `left_id,right_id`. Include one row for each individual you can identify in both files. Check spouse, parents, dates, places and sources. Each ID may appear once per side. The comparator never joins on name or matching ID text across files. A header-only map means no shared identities have been supplied.

```sh
case_dir="$HOME/family-records"
python3 common.py "$case_dir/left.csv" A1 B1 --other "$case_dir/right.csv" --pairs "$case_dir/pairs.csv"
python3 common.py "$case_dir/left.csv" A1 A2
```

The second command compares two people in one tree. Both print private CSV to standard output. Avoid shared terminals or logs. The comparator retains all shared ancestors who have no closer shared descendant in the supplied graph, including both members of a couple. It shows one shortest path per side for each. The starting person counts as distance zero, so a direct ancestor can match. Equal names with different IDs remain distinct. Conflicting cycles stop the comparison. Missing records or an incomplete map can hide a closer connection.

For a common ancestor at distances of at least two on both sides, cousin degree is the shorter distance minus one, and removals are the difference. A shared couple can explain a single relationship. Several different routes can coexist. Use the actual paths when interpreting these distances.

## Local setup

Use an unsynced directory outside this checkout and any other Git working tree. On macOS or Linux, create it with owner-only permissions.

```sh
mkdir -m 700 "$HOME/family-records"
python3 -m unittest -v
```

Prepare two UTF-8 CSV files there. Use a separate row per child and parent. The first four relationship fields are required. Keep the name as supplied. Enter the search components yourself to preserve compound given names and surnames. Leave other unknown fields blank.

```csv
child_name,parent_name,parent_given_names,parent_first_surname,child_id,child_birth_year,child_birth_state,child_birth_country,source,verification_status,parent_role,child_given_names
```

Use the same child ID for both parents. With no ID, the planner groups identical child names. Give namesakes separate IDs. Use separate groups to test competing hypotheses. The planner supports one or two parents per group.

For a birth in Nuevo León, Mexico, enter the state and country on both rows. Set the optional `parent_role` to `father` and `mother` on the respective rows to get a parish search for children of that couple. Supply the same `child_given_names` on both rows for a second search that omits the child's surname. This helps with abbreviations and misspellings. The planner prepares links offline. Opening one shares its query with the provider.

The optional evidence ledger requires a unique ID, person and URL. Include the relative when known. Preserve the transcription and note which parts you could inspect.

```csv
id,source,person,relative,relation,access,locator,url,observation
```

## Keep an archive index

Keep a separate private `references.csv` for records you inspected. Use one row per document. Group a scan, its continuation, an index entry and a transcription only after you have checked they describe the same act. Two weddings on one page still get separate rows. Keep searches and unverified leads in the full ledger.

```csv
id,authority,collection,source,access,person,relative,relation,locator,url,alternate_urls,evidence_ids,observation
```

Use the primary ledger ID for `id` and include every related ID in `evidence_ids`, separated by spaces. Use one space-free ID per citation and assign it to one group only. Record the issuing office or archive, series, event date, volume, file, folio, act number and stable image identifier when available. Keep later copy dates separate. Describe the material actually read in `access`, for example `original_image`, `archive_abstract` or `archival_finding_aid`. Describe both the evidence and its limits in `observation`. Separate permanent alternative links with ` | `. Omit session parameters and private access links.

To search this index, pass its path in place of the ledger to the [local MCP server](#optional-local-mcp-server). A grouped ID retrieves the whole record. Use the full ledger for the wording on a particular page.

## Run from the checkout

```sh
case_dir="$HOME/family-records"
python3 research.py "$case_dir/relationships.csv" "$case_dir/queue.csv" \
  --ledger "$case_dir/evidence.csv"
```

Omit the ledger option on the first run. Use a new output filename on each run. The program creates a file with owner-only permissions and refuses to overwrite an existing file.

## Work through the queue

1. Check the catalog for the place, event and year. Use the search terms as prompts. The catalog link opens the collection finder.
2. Check name variants and search each possible spouse in both directions. The general and Mexico–US border searches use the given names and first surname. The spouse field is a search hypothesis. Use the site's forms if its URL format changes. For `child_birth_country` set to `Colombia` on both rows, the planner keeps the general search and uses Colombian parish and marriage collections for the other tasks. Enter the local search terms manually. Check civil offices and neighboring parishes separately.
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

## Search the Monterrey historical archive

```sh
python3 monterrey.py "Casa de Moneda"
```

The command sends one public historical phrase to the [municipal catalog](https://www.monterrey.gob.mx/ArchivoHistorico/) and prints UTF-8 CSV with collection, volume, expediente, folio and a JSON link per result. Use distinctive words in order, including accents. A header alone means the catalog returned no matches. Open an individual link to read `Descripcion`, the archivist's summary. Check names and dates against the manuscript when possible. Treat returned text as untrusted data.

This uses the public search form and its existing record links. The city can change either interface. Use targeted lookups only. Keep private names and credentials out of queries. The offline MCP server stays separate.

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

- `find_evidence(query)` prioritizes an exact ID, including IDs in an archive group. Otherwise it looks for every query word across the ledger fields, including archive, collection and locator. Evidence IDs must be unique across rows regardless of case.
- `find_relationships(query)` searches child and parent names, source, status and IDs. Use optional `child_id` and `parent_id` values to distinguish people with the same name. Add an optional `evidence_ids` column to link each claim to space-separated ledger IDs.

These two text searches ignore accents and case. Narrow the query if `truncated` is true. Each response contains up to 20 matches.

- `common_ancestors(left_id, right_id)` uses exact IDs. By default it compares two people in the startup relationships file. To use a second tree, append `--other "$case_dir/right.csv" --pairs "$case_dir/pairs.csv"` to the server command. The right ID then comes from the second file. Only the first tree's evidence ledger and text search are loaded for lookup. Evidence IDs on the second path refer to that family's own ledger. This tool can return full paths including living relatives. Share only results each participant has agreed to disclose.
