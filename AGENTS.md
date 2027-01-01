# Genealogy Toolkit for research agents

## Keep family records local

Read the relationship and evidence CSV files and Markdown notes from a private local folder outside Git. Keep all case material there, including searches, record links, images and exports. Never copy it into commits, issues, shared logs or automated remote services. Use UTF-8 CSV for tables and Markdown for notes.

## Start with one relationship

From the checkout run `uv sync --locked` and `uv run --locked python -m unittest -q` before handling records. Use the resulting local interpreter for offline work. Follow the [single-command workflow](README.md#build-a-case-offline) when a relationship CSV and ledger are ready. Keep one stable ID per individual. Use a new directory per run.

Identify the link to test. Gather names as remembered, including compound given names, both surnames where customary, spelling variants and married forms. Note approximate event dates, places, relatives and any distinguishing occupation. Record who supplied each fact. Leave unknown fields blank and keep proposed identities separate from family testimony.

## Find records

Use `sources.csv` to select collections by event, jurisdiction, period and access. Verify the specific volume and index coverage. Birth, registration and baptism can occur in different places and years.

Start with existing evidence. If a [private journal](README.md#local-mcp-server) is configured, run `resume_research` first. Read its cited evidence and check the outstanding question before repeating a search. Query the local MCP server with `find_sources`, `find_relationships` and `find_evidence`. Use `get_evidence` for a group of IDs and `trace_ancestry` for all routes to a named ancestor. Save the ledger and relationships before appending the journal entry. The local server reloads changed inputs on the next case query. Verify the new journal entry and its cited IDs before resuming. For public historical profiles, the WikiTree command can identify leads using a single starting profile ID. Keep family files and credentials out of network requests.

After a code or configuration change, check the client's tool list and look up the newest saved ID with `get_evidence(ids, individual=True)`. If the option or ID is missing, check the configured paths and reconnect with a fresh stdio process. Compare the result with the saved row before treating a missing match as evidence.

For authorized browser lookups, use the Brave extension when available. Follow provider limits on automation. FamilySearch historical record searches require manual use of its site. Enter only the details needed for a search. Search both spouses in turn as the principal person, then look for records naming the couple as parents. Vary accents and surnames individually. Preserve the original spelling and surname order in the transcript.

For Monterrey historical references, use `search_monterrey` and `read_monterrey_record` or `monterrey.py` with a public historical phrase. Read the relevant JSON description and cite the collection, volume, expediente and folio. Distinguish the municipal abstract from an original document.

For Nuevo León, Coahuila and San Luis Potosí civil and parish searches, enter known parent roles and the child's given names explicitly. Check the couple's other children and burial entries for reused names. Compare the original pages, village, ages and witnesses before identifying a child with an adult. Never infer a surname or role from row order.

When an index gives a digital film number, use `locate_film` with the ledger ID and check the catalog for index or full-text coverage. Try `find_evidence("DGS 1234567")` to locate other entries on the film. Compare the town heading, volume, year, pagination and act number before using nearby frames. Confirm the selected image in the viewer. Record the stable link shown after opening the page. Write `DGS 1234567, image 12` for a full-film frame or `DGS 1234567, item 2, image 12` for an item-relative page. Never treat an item-relative number as a full-film frame. Keep both numbers when known. Count duplicate exposures once.

Use `full_text_link` with separate required phrases to look for two people together. Check that both belong to the same entry. A name can span two witnesses or be a misread signature. When there is no match, drop the less certain phrase or search one spouse at a time. On mixed films compare the physical item slate with the viewer's numbering. Check the parish heading and the event on the page. A confirmation list can appear among baptisms. Distinguish parents from sponsors and record the child's age separately from the sacrament date.

Look for the marriage investigation in the weeks or months before the ceremony. A previous spouse or a sibling reporting a death can distinguish people sharing a name. Check the original handwriting even when the text search returns no matches.

Use `record_link` to prepare an indexed search offline. Try a parent-only search with `father_given`, `father_surname`, `mother_given` and `mother_surname`, omitting unknown fields. Set `film` to the DGS when you know the register. Check the active session and the displayed fields before recording a negative result. If the site asks for another surname, refine the search and log the interrupted attempt separately. For dispensations, confirm the file number and both spouses. Several petitions can share a date and place.

If both parents yield few results, use `record_link` with the child's known `surname`, each parent's given name, `birth_place`, a generous `birth_from` and `birth_to` range and `parent_fallbacks=True`. Check siblings' original entries for the other parent. Repeat without dates on a known film if the index got the century wrong. An unnamed child can appear beside a namesake. Read both pages of the opening and compare the stable image links across overlapping film sequences.

For a death search, use `death_from`, `death_to` and `death_place`. Narrow a large result with `exact_birth_place`, `exact_death_place` or `exact_years`. Check that the deceased is the subject. An entry under the surviving spouse's name can index the same act. Retry without dates on the relevant film and inspect annual surname lists where available. A grandparent named in a birth act may already have died.

When a date or surname seems absent from a register, bracket the event by dated entries on the film. Look at the following line for split names and dates. Inspect the witnesses and sponsors, then check them in independent wills or land transfers. Keep the literal index reading in the notes so the page can be found again. Distinguish permission to marry from a wedding entry.

Search a person as the subject and as a spouse, child, parent and informant. Try each given name, the first surname alone and both surnames in their original order. Check the previous and next image when an act crosses a page. Use `birth_window` with event dates and completed ages, then look outside the overlap for age errors or delayed registration. For newspapers, use `find_uanl_issues` to select editions by date and inspect the relevant pages separately.

For Colombia, check the municipality in the national archive inventory. Distinguish a notary office from a parish and the civil registry locator from a birth record. Use `search_dataviva` for headings and its archive search link for descriptions. A generic heading can hide a full file. If the source cites a signatura, check the collection code, volume and document number, then use `exact_call_number=True`. Open `gallery_url` when provided and record both the image number and handwritten folio with recto or verso. Verify the date and place on the sheet. One gallery can include part of a neighboring document. For the Archdiocese of Popayán, search the couple and town separately with `search_popayan`. Record the inventory number (MFN) and page. Use a numeric legajo’s suggested signatura for an exact DataViva lookup, then verify the folder and individual case. A dispensation can show kinship without establishing the wedding date. Use `search_rosario` for surname variants in the university catalog and identify the applicant's relationship to the person of interest. Use the registry's instructions to determine coverage before interpreting a missing result.

For Guadalajara marriage dispensations, use `search_guadalajara` to find volumes for the wedding year and the preceding years. Within each volume, try each spouse and town separately. Follow the film and image number on the source page. Read the petition, witness statements and decision, then trace each line of descent separately. Preserve the volunteer reading if the original spelling differs.

Use `search_banrep` for public historical phrases in Colombian newspapers. Inspect the scanned page and record its date, issue, page and column. Check a second identifying detail before connecting a namesake to the tree.

For a known publication date, use `find_newspaper_issues` with the title’s `nid` from the [Google News Archive](https://news.google.com/newspapers). It sends only a title ID and a date. Follow the dated link and read the printed date on the relevant page. A scan can contain neighboring issues. Record conflicting catalog dates and gaps in coverage. Nearby dates can be years apart.

## Evaluate each claim

Inspect the original image when available. Record the source key, stable record link, volume, page or image, access limits and the wording that supports or contradicts the link. Distinguish a missing result from an inaccessible volume.

Treat search suggestions and user trees as leads. Count an index and its original as one source. Compare independently created records for explicit kinship, age, place and chronology. Shared residence alone cannot establish parentage. Keep conflicting candidates separate. Update the local notes with the conclusion, remaining uncertainty and the next record most likely to resolve it.

Append each new finding or excluded match to the private journal if present. Cite the ledger, record the scope of an unsuccessful search and leave a specific next step. Preserve earlier rows and distinguish the research date from the event date.

Maintain a private [archive index](README.md#keep-an-archive-index). Check each grouped ID against its ledger and keep all page references together. Retain only citations when the provider restricts copying. Verify that every claimed link can be traced to evidence or an explicit family statement.

If the case has [reviewed references](README.md#local-mcp-server), pass `--references` with the private ledger and journal. Use `get_evidence(ids, individual=True)` to compare a transcription with another page before editing a group. Preserve disagreements even when scans describe one event.

## Compare people

Run the comparison with every link first, then repeat with a stated list of accepted `verification_status` values using `statuses` in the local MCP or repeated `--status` arguments on the command line. Check whether a closer tentative match masks another shared ancestor. Report the assumptions for each route and call out any shared records.

Use `common_ancestors` or `common.py` with exact IDs. Across separate trees use only reviewed identity pairs. When the mapping is missing, propose candidates based on shared evidence for review and leave the files separate. Show each nearest shared ancestor, a path from each starting person, distances, evidence IDs and any unverified steps. Report no match as limited to the supplied records. Redact living relatives from any shareable summary by default.

Use [the comparison drawing](README.md#draw-a-comparison) to put a document’s two lines beside each other. Keep people mentioned only in that case in a separate CSV. Compare the two terminal IDs. Check the generations and both sets of parents against the handwritten text. A file can be bound under the wrong year. Preserve the actual hearing date, the catalog dates, both film numbers and the image link. Group repeated drawings in one proceeding under the same reference.

When a record describes a second relationship in one tree, [test the other route](README.md#check-a-second-family-line) with `stop_at` or `--stop-at` on a person unique to the first path. Preserve the unrestricted result and list the stop IDs alongside the additional route. Check each link against its sources before interpreting a second relationship.

## Draw and check an ancestor chart

Follow the [SVG layout rules and commands](README.md#draw-a-private-svg-family-tree). Read the private CSV directly with `pedigree.py` on the local machine. Both MCP servers remain read-only. Treat example artwork as layout guidance only. Preserve the source order of parents and the supplied evidence status. Use `build_case.py --ancestor` to create a separate private CSV and SVG of the union of links on the requested paths. Preserve all IDs, statuses and evidence references.

Inspect the result in an offline vector viewer. For a reproducible raster preview, use [resvg](https://github.com/linebender/resvg) if available. The optional installation below needs Cargo and access to crates.io. Run installation separately from work with private files. The SVG generator itself needs only Python.

```sh
cargo install --locked --version 0.51.0 --root "$HOME/.local" resvg
```

From a private directory, use a new preview path and owner-only permissions. Check the whole page, a crowded row, long names, accent marks, distinguishing numbers and all question marks. Confirm that each occurrence has one connector to its child, except for the root. Check that repeated paths have distinct positions and that the unique people and links agree with the reachable portion of the CSV. Avoid web-based viewers and public logs.

```sh
umask 077
test ! -e preview.png && "$HOME/.local/bin/resvg" -w 1800 tree.svg preview.png
```
