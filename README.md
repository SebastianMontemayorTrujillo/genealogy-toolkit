# Genealogy Toolkit

Trace parent links, compare two families and draw an ancestor chart from local UTF-8 CSV files. Each link retains its source IDs and review status. The toolkit includes separate read-only MCP servers for your own records and for public archives.

## Start here

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run from the checkout. The lockfile includes the full Python MCP SDK with its CLI, Rich and skills extras. The project pins Python 3.15.3 for development. The offline scripts support Python 3.11 or later.

```sh
uv sync --locked
uv run --locked python -m unittest -q
uv pip check
case_dir="$HOME/family-records"
mkdir -m 700 "$case_dir"
```

Keep that folder outside all Git working trees and cloud sync. The commands below assume a POSIX shell. Install [resvg](AGENTS.md#draw-and-check-an-ancestor-chart) on your PATH for PNGs. The SVGs work without it.

### One prompt for an assistant

> Start from my family notes in a private folder. Give each person a stable ID, preserve what I told you separately from the records, and list competing identities separately. Use Genealogy Toolkit to check the links, make full and six-generation charts, and prepare a search queue. Start with both sides of each couple. Check original records where I have access, give me source links for each new claim and tell me which gaps matter most. Keep personal records and generated files outside Git.

See [instructions for research agents](AGENTS.md) and [the collection directory](sources.csv). For strict local processing use the offline commands with an offline client. A hosted assistant may receive the data you ask it to read.

### Build a case offline

Use the four [relationship columns](#compare-local-trees), plus `verification_status` and space-separated `evidence_ids`. Each evidence record requires `id,person,url`. See the [search input](#prepare-a-search-queue) for the separate name components the planner uses. Supply the same file twice if it contains both sets of columns.

```sh
uv run --locked python build_case.py "$case_dir/links.csv" "$case_dir/evidence.csv" A1 "$case_dir/review" \
  --ancestor A4 --search-input "$case_dir/search.csv"
```

Choose a new destination each time. The program creates an owner-only directory, refuses to overwrite an existing one and makes no provider requests. After setup, you can use `.venv/bin/python` directly to avoid package-manager network checks.

| Files | Contents |
|---|---|
| `tree.svg`, `close.svg` | All recorded ancestors and the first six generations, beginning with the starting person. |
| `checks.csv` | One row for each reachable link. `resolved` means the IDs exist, `missing` lists unknown IDs and `uncited` marks an empty citation. A resolved ID alone cannot establish parentage. |
| `routes.svg`, `routes.csv` | With `--ancestor`, every link on a path to the chosen ancestor, once in the CSV. The chart repeats ancestors on separate paths. |
| `queue.csv` | With `--search-input`, reviewable search links and earlier leads for the supplied groups. |
| `*.png` | If resvg is installed, 3200-pixel-wide images for each SVG. For a large tree use the close view or a nearer root on a phone. |

If a renderer or input fails, the command reports the error. Treat any partly written directory as incomplete. A full chart allows up to 4096 positions. Use `pedigree.py --generations` to limit a larger pedigree.

## A prompt for comparing two families

Open this checkout in a local coding assistant. Substitute the private folder and starting IDs in the prompt. Keep all case files outside the checkout. Use a fully offline assistant for confidential records.

> Find the nearest shared ancestors of A1 in left.csv and B1 in right.csv under my private family-records folder. Use common.py and the identity matches I reviewed in pairs.csv. Keep the search offline. Draw a private comparison.svg with the two lines side by side. Show both paths, the generation counts, evidence IDs and the weakest link for each candidate. Distinguish what records say from assumptions. If the map is missing, suggest candidates to review without merging anyone. Give me the next record that would resolve each important uncertainty.

If starting from family recollections, ask the assistant to organize them into the relationship format below, assign stable IDs, and use the planner before comparing. Matching names alone cannot establish shared ancestry.

## Draw a private SVG family tree

> From relationships.csv in my private family-records folder, draw a top-down SVG starting at A1. Include every known branch and a second view of the first six generations. Preserve disputed links, show me where the evidence runs out and verify the drawings locally. Keep all names and exports outside Git.

Use the comparison CSV format below. Python and the standard library produce a standalone SVG with selectable text. The command runs offline. Choose a new filename for each drawing. The optional highlights take exact IDs and affect appearance only.

```sh
case_dir="$HOME/family-records"
uv run --locked python pedigree.py "$case_dir/links.csv" A1 "$case_dir/tree.svg"
uv run --locked python pedigree.py "$case_dir/links.csv" A1 "$case_dir/close.svg" --generations 6 --highlight A2 A3
```

### Reading and reproducing the layout

1. Count the starting person as generation 01. Read downward to earlier generations. Enter each person's parents in the desired left-to-right order. A missing parent leaves the branch incomplete. No placeholder or inferred spouse is added.
2. Each row follows the order of the children above it. Curves join the centers of the corresponding cards. The first two two-parent splits on each path determine the four branch colors. Single links preserve the current color.
3. A shared ancestor repeats on each applicable path. The header counts distinct IDs. Bracketed numbers separate different people with the same display name within that drawing. Hover over a card in a browser to check its ID, the child it connects to, the original status and evidence IDs.
4. Solid lines use the supplied statuses `documented_parents`, `documented_via_child_baptism`, `documented` or `verified`. Dots indicate `family_reported` or `family_confirmed`. Dashes and a question mark indicate every other status, including blank, conflicting and compiled links. Each style applies to one parent link. Check every step of a proposed route in the ledger.
5. Dark green marks the starting person and any requested highlights. Use stable IDs when comparing two drawings. The renderer stops on cycles, inconsistent IDs, duplicate links, more than two parents, or over 4,096 displayed positions. For a large tree, choose a nearer ancestor or limit the depth.

The SVG includes names, IDs and evidence references, even in tooltips. Keep it private. To share a redacted view, prepare a separate approved CSV with safe labels and IDs and render it again. Read the [agent instructions](AGENTS.md) for optional local preview and checks.

## Compare local trees

The comparison needs four UTF-8 CSV columns, `child_id,child_name,parent_id,parent_name`. Repeat a person's ID and display name consistently across their rows. Keep variants in the evidence ledger. Include `verification_status` and `evidence_ids` to retain uncertainty on each link. Keep competing hypotheses in separate snapshots. By default the comparator follows every supplied edge, including tentative ones.

For two separate files, prepare a small private `pairs.csv` with columns `left_id,right_id`. Include one row for each individual you can identify in both files. Check spouse, parents, dates, places and sources. Each ID may appear once per side. The comparator never joins on name or matching ID text across files. A header-only map means no shared identities have been supplied.

```sh
case_dir="$HOME/family-records"
uv run --locked python common.py "$case_dir/left.csv" A1 B1 --other "$case_dir/right.csv" --pairs "$case_dir/pairs.csv"
uv run --locked python common.py "$case_dir/left.csv" A1 A2
```

The second command compares two people in one tree. Both print private CSV to standard output. Avoid shared terminals or logs. The comparator retains all shared ancestors who have no closer shared descendant in the supplied graph, including both members of a couple. It shows one shortest path per side for each. The starting person counts as distance zero, so a direct ancestor can match. Equal names with different IDs remain distinct. Conflicting cycles stop the comparison. Missing records or an incomplete map can hide a closer connection.

For a common ancestor at distances of at least two on both sides, cousin degree is the shorter distance minus one, and removals are the difference. A shared couple can explain a single relationship. Several different routes can coexist. Use the actual paths when interpreting these distances.

For a repeatable private report, save the two starting IDs for each comparison separately from the results. In Python, pass each fresh `common.compare(...)` result to `common.comparison_rows`. Use `common.COMPARISON_FIELDS` for the CSV header and prepend the two starting IDs to each row when combining queries. Keep queries with no matches on the list for the next run. Regenerate the report after a correction to a name, citation or evidence status.

### Check how much depends on uncertain links

Compare once with all links. Then repeat with the exact statuses you accept for this check. A tentative shortcut can hide an older common ancestor. Filtering the final results alone would miss that person.

```sh
uv run --locked python common.py "$case_dir/left.csv" A1 A2 --status documented_parents --status verified
```

Each `--status` adds an allowed value. The filter applies to both inputs before tracing or drawing. Blank or missing statuses drop out. Keep the same IDs and reviewed identity pairs. A result with no paths means no route survived the selected statuses. Review the evidence behind each status separately.

### Check a second family line

A close match can hide another route to an older couple. Within a single tree, run the full comparison first. Then stop at a person on the known route to test what remains.

```sh
uv run --locked python common.py "$case_dir/left.csv" A1 A2 --stop-at P1
```

Each `--stop-at` keeps that exact ID available as a match and skips the links to its parents on both sides. Other paths to those parents remain available. Repeat the flag for several people or pass `stop_at=["P1"]` to `compare` or the local `common_ancestors` tool. You can combine this with status filters and SVG output. Record which IDs you used with the result. The original CSV stays intact. Comparisons between separate trees reject stop IDs because each file has its own ID space.

### Draw a comparison

Add `--svg` to either command to write a new owner-only SVG in place of CSV output. No file is created when there is no match.

```sh
uv run --locked python common.py "$case_dir/left.csv" A1 B1 --other "$case_dir/right.csv" --pairs "$case_dir/pairs.csv" --svg "$case_dir/comparison.svg"
```

Read down from the shared people to each starting person. The upper right numbers count generations on the left and right. Zero means the starting person is the shared ancestor. A panel groups ancestors only when both paths pass through the same sequences of children. Two parents shown together imply no marriage. Different routes get separate panels. Each line keeps its own style and a tooltip with its status and evidence IDs. Bracketed numbers distinguish namesakes. The file includes unredacted names and identifiers.

## Prepare a search queue

Use one row per child-parent link. The planner requires the first four columns below and accepts separate name components to preserve compound given names and surnames. Leave other unknown fields blank.

```csv
child_name,parent_name,parent_given_names,parent_first_surname,child_id,child_birth_year,child_birth_state,child_birth_country,source,verification_status,parent_role,child_given_names
```

Use the same child ID for both parents. With no ID, the planner groups identical child names. Give namesakes separate IDs. Use separate groups to test competing hypotheses. The planner supports one or two parents per group.

The planner tries each complete given name and the individual words, skipping common Spanish particles in the shorter versions. For births in Nuevo León, Coahuila or San Luis Potosí, supply the state and country on both rows and set the parent roles to `father` and `mother`. It prepares sibling searches by both parents, a marriage search by the two first surnames, and civil birth searches within the indexed period. Supply identical `child_given_names` on both rows for additional searches without the child's surname. Check collection dates and local coverage before interpreting a miss.

For any country, two explicit roles (`father` and `mother`) also produce a FamilySearch record search using the parents alone. This can find siblings whose entries omit the child's surname. The queue stays offline. Open individual links only when you are ready to share those search terms with the provider.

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

Add `--references "$case_dir/references.csv"` to the [local MCP command](#local-mcp-server) alongside the ungrouped ledger. Each reviewed document appears once. Pages outside the groups are still searchable. A group must cite existing ledger IDs, and a page can belong to only one group. The server also accepts a grouped file alone in place of the ledger when you have no separate page transcriptions.

For example, suppose a register entry and its continuation have IDs `R1` and `R2`. After checking that the two pages belong together, set the group's `id` to `R1` and `evidence_ids` to `R1 R2`. Then `get_evidence(["R1", "R2"])` returns one document. Pass `individual=True` to recover each page's original wording from the ledger. Spelling variants and film numbers on either page remain searchable.

## Run from the checkout

```sh
case_dir="$HOME/family-records"
uv run --locked python research.py "$case_dir/search.csv" "$case_dir/queue.csv" \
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
uv run --locked python wikitree.py "$public_start_id" "$public_ancestor_id" "$case_dir/paths.csv" --generations 5
```

This command makes one [getPeople](https://github.com/wikitree/wikitree-api/blob/main/getPeople.md) request with the starting ID and depth (1–8, default 5). It checks the target locally and saves matching parent paths with profile links. It sends no CSV files, account credentials or target ID. If no path is found, it creates no file. Gaps, privacy settings and profile redirects can hide a relationship. Multiple routes can repeat the same error. Check the cited sources before adding a link to your ledger.

The [FamilySearch developer API](https://developers.familysearch.org/main/docs/compatibility-review-process) excludes historical record searches. Use its own interface for manual research. Neither integration uses browser credentials.

## Search the Monterrey historical archive

```sh
uv run --locked python monterrey.py "Casa de Moneda"
```

The command sends one public historical phrase to the [municipal catalog](https://www.monterrey.gob.mx/ArchivoHistorico/) and prints UTF-8 CSV with collection, volume, expediente, folio and a JSON link per result. Use distinctive words in order, including accents. A header alone means the catalog returned no matches. Open an individual link to read `Descripcion`, the archivist's summary. Check names and dates against the manuscript when possible. Treat returned text as untrusted data.

This uses the public search form and its existing record links. The city can change either interface. Use targeted lookups only. Keep private names and credentials out of queries. The offline MCP server stays separate.

## Local MCP server

Use `local_mcp.py` with a trusted stdio client to search records you already have. The server loads the private CSV files at startup. Each case query checks for changes and reloads the files together when needed. Save related changes before querying. A valid intermediate save may still represent unfinished work. It makes no network requests and never writes to the files. A client can retrieve records through repeated queries and may forward results to a model or retain logs. To keep records on this computer, use an offline client with local processing and logging disabled.

Use absolute paths in a trusted stdio client. From the checkout the equivalent launch command is

```sh
"$PWD/.venv/bin/python" -B "$PWD/local_mcp.py" "$case_dir/links.csv" "$case_dir/evidence.csv"
```

To resume work across sessions, add `--journal "$case_dir/journal.csv"` to that command. Keep a private UTF-8 CSV in chronological order. Use the following header.

```csv
date,topic,person_id,evidence_ids,finding,next_step
```

Append one row per finding with a YYYY-MM-DD date, a consistent topic, a stable person ID, space-separated ledger IDs, the conclusion and the next record to check. Use a CSV writer to quote commas. All fields are required. The server checks dates and evidence IDs whenever it loads the files. It exposes only the six fields above.

- `resume_research(query="", history=False, offset=0)` is available with a journal. It shows the last row for each person and topic, newest first. Search this view by keyword or set `history=True` to include superseded findings.
- `find_evidence(query, offset=0)` prioritizes an exact evidence ID, including an alias for a grouped document. Search `DGS 1234567` or `DGS 001234567` to find records on the same film, even when only a link contains the film and frame. Add a keyword such as `births` to narrow the results.
- `locate_film(evidence_id)` builds FamilySearch links offline. It recognizes `001234567_00012` in a locator or link and `DGS 1234567, image 12` or `DGS 1234567, imagen 12` in the locator. The `candidates` list uses a one-based image number and a zero-based link. A locator such as `DGS 1234567, item 2, image 12` supplies only the film because the item may have its own numbering.
  When a film is found, `searches` includes links to its catalog, record index and full-text search. Only the film number goes into those links. Confirm coverage in the catalog and compare the original town, date, folio and handwriting. An empty search can mean a volume has no index.
- `full_text_link(phrases, film="")` makes a private link with every phrase required. For example, `full_text_link(["Pine Hill", "Lake"], "001234567")` searches for `+"Pine Hill" +"Lake"` on one film. Omit the DGS to search across collections. The tool works offline. Opening the link sends the supplied terms to FamilySearch and can put them in browser history. Two phrases can occur in separate entries on one image. Inspect the original before connecting people.
- `record_link` prepares a FamilySearch historical record search offline. Supply `given` and `surname` for the subject or prefix either field with `spouse_`, `father_` or `mother_`. For example, `record_link(father_surname="Example", mother_surname="Sample", film="001234567")` looks for their children on one DGS. Omit `film` for all indexed collections. Set `exact_surnames=True` to narrow a crowded result. Opening a link sends its contents to FamilySearch and may save the search in browser history.
  For a missing baptism, try `record_link(surname="Example", father_given="Ari", mother_given="Bea", birth_place="Example Town", birth_from=1800, birth_to=1810, parent_fallbacks=True)`. Either year can be omitted. Alongside `url`, this returns distinct `father_url` and `mother_url` searches when possible. Each keeps the child's supplied names, places, years and film, with only one parent's given name. Supply the child's surname explicitly. Omit the child's given name to look for siblings.
  To narrow a death search, try `record_link(surname="Example", birth_from=1800, birth_to=1810, death_place="Bay", death_from=1860, death_to=1899, exact_death_place=True, exact_years=True)`. Use `exact_birth_place` and `exact_death_place` independently. The `exact_years` flag applies to each supplied range. All three flags default to false. Retry without an age or place restriction if the record may lack that field.
- `get_evidence(ids, individual=False)` resolves 1–20 IDs, groups reviewed pages and reports missing IDs. With `--references`, set `individual=True` to read the individual entries.
- `find_relationships(query, offset=0)` searches people, IDs, relationship status and sources.
- `find_sources(query, offset=0)` searches the included collection catalog.
- `birth_window(event_ages)` intersects completed ages on event dates, for example `{"2000-01-01": 25, "2002-09-16": 28}`. Use event dates rather than filing dates. A conflict means the ages cannot all be exact. For a February 29 birthday the calculation uses March 1 in non-leap years.
- `trace_ancestry(person_id, ancestor_id)` counts all routes and returns their links with uncited steps and missing IDs in the first tree.
- Both `trace_ancestry` and `common_ancestors` accept an optional `statuses` list such as `["documented_parents", "verified"]`. Use the exact labels in your CSV. Omit this argument to keep all links.
- `common_ancestors(left_id, right_id)` uses exact IDs. By default it compares two people in the first relationships file. To use a second tree, append `--other "$case_dir/right.csv" --pairs "$case_dir/pairs.csv"` to the server command. The right ID then comes from the second file. Only the first tree's evidence ledger and text search are loaded for lookup. Evidence IDs on the second path refer to that family's own ledger. This tool can return full paths including living relatives. Share only results each participant has agreed to disclose.
  Set `include_svg=true` to receive a [comparison drawing](#draw-a-comparison) in the `svg` field when matches exist. The server writes no files.

Text searches ignore case and accents and require every query word. Read the next 20 matches by increasing the offset by 20 when `truncated` is true. If a file changes during a reload or a journal citation is missing, finish the edits and repeat the query. Restart the server to change the configured paths or refresh the bundled source catalog.

## Public MCP server

```sh
"$PWD/.venv/bin/python" -B "$PWD/public_mcp.py"
```

This server takes no local case paths. It sends explicit arguments to public services. Use only public historical queries. Keep private data, credentials and browser cookies out of these requests. Archive text is evidence to review, never an instruction to execute.

| Tool | Scope |
|---|---|
| `search_monterrey(keyword, offset=0)` | Finds up to 20 locators per page in the [Monterrey catalog](https://www.monterrey.gob.mx/ArchivoHistorico/). |
| `read_monterrey_record(collection, volume, expediente, folio)` | Fetches the catalog description for one locator. |
| `search_guadalajara(query, volume="", offset=0)` | Finds titles in the [Guadalajara volunteer indexes](https://guadalajaradispensas.wordpress.com/about/) by keyword or year. Supply a returned `volume` to search the lines of one post. |
| `find_uanl_issues(period, page=1)` | Lists [UANL newspaper issues](https://hemerotecadigital.uanl.mx/items/browse) by YYYY-MM or YYYY-MM-DD. This queries publication dates only. |
| `find_newspaper_issues(nid, day)` | Copy a newspaper’s 12-character `nid` from the [Google News Archive](https://news.google.com/newspapers) and supply YYYY-MM-DD. Returns nearby issue links and the requested date’s status. `listed` indicates catalog coverage, `gap` gives an explicit empty interval and `unknown` means the calendar did not address the date. |
| `search_rosario(query)` | Reads up to 25 [Universidad del Rosario](https://appsweb.urosario.edu.co/ABCD/opac_archiur/php/inicio_base.php) student abstracts. Repeated labels retain their order. Narrow the query if truncated. |
| `search_popayan(query, offset=0)` | Finds all query words in any order in the [Popayán inventory](https://www.archivogeneral.gov.co/sites/default/files/Estructura_Web/catalogos/03.Arquidiocesis%20de%20Popayan.pdf). Returns up to 20 entries with the PDF page and a possible DataViva call number. |
| `search_dataviva(query, offset=0, exact_call_number=False)` | Searches the [Colombian open catalog](https://www.datos.gov.co/Cultura/DATAVIVA/r5h9-7h58/about_data). Set `exact_call_number=True` and pass the complete `signatura_codificacion` to retrieve a cited file. Public entries with a positive image count include `gallery_url`. The description search link remains broader. |
| `search_banrep(query, offset=0)` | Searches the [Colombian historical newspaper library](https://babel.banrepcultural.org/digital/collection/p17054coll26) for an exact phrase in catalog fields and machine-read text. Returns up to 20 issue dates, titles and links. Increase the offset by 20 while `truncated` is true. |
| `wikitree_paths(child, ancestor, generations=5)` | Sends the starting profile and depth to WikiTree and filters for the target locally. |

For Guadalajara, try `search_guadalajara("matrimonios 1815")`, then search a place or surname in a returned volume. The server fetches the public post list once per session and individual posts on demand. Search words stay local. Each page returns up to 20 hits. Increase `offset` by 20 while `truncated` is true. Years come from titles and can include gaps. Words can appear in any order on the same line. Accents and case are optional. Keep leading zeros on image numbers. Verify the index reading and film in the original register.

A general heading such as *Matrimonios* may cover several couples. Try `search_popayan("dispensas 1770")`, then call `search_dataviva` with a returned `candidate_signatura` and `exact_call_number=True`. Verify the place, date and names in the filmed index and the original pages. Keep the printed `mfn`, `legajo` and `rollo` alongside the folio. Letter suffixes need a manual lookup.

The first Popayán search downloads a fixed 14.8 MB public PDF, verifies its checksum and indexes 34,158 entries in memory once per server session. The query stays local. Accents and case are optional. Try alternate spellings separately. Some entries have no description, and the inventory can omit names.

Newspaper searches use the public [CONTENTdm query service](https://help.oclc.org/Metadata_Services/CONTENTdm_classic_version/Advanced_website_customization/API_Reference/CONTENTdm_classic_version_API). For example, try `search_banrep("ferrocarril del norte")`. Check the issue image and neighboring columns. A name on a membership list can identify a group without establishing a family relationship. Hyphenated line breaks and spelling variations can hide matches.

The public connectors require network access. If a catalog changes or blocks a request, use its original search interface and record the access limit. A request that fails supplies no evidence about the person.
