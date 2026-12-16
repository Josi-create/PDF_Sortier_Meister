# Settings

**Tools › Settings...** opens the settings. They have six tabs.

Above the tabs there is the field **"Search settings …"** (also `Ctrl+F`). It searches the
headings and labels of all tabs; upper and lower case and umlauts do not matter. Clicking a
result or pressing Enter opens the tab, scrolls to the group and briefly frames it.

The mouse wheel scrolls the page. A selection or number field only follows the mouse wheel if
you clicked it first.

## AI assistant (LLM)

Provider, model and API key, consent for cloud providers and the length of the text excerpt. The
chat can have a model of its own. If you switch providers, the model you last used with that
provider is selected again, even after a restart. More in the chapter
[AI providers](06-ki.md).

## Personal data

Under "Your data" you enter who you are: Name, Initials, Name variants, Own company, Address and
E-mail addresses. This keeps PDFSM from taking you for the correspondent of a letter; the
correspondent is always the other party (company, authority, person).

- **Name variants:** other spellings of your name, separated by commas, e.g. "J. Doe, Doe".
- **Initials:** two or three capital letters for the placeholder `{initialen}` in file names.
  If the field is empty, PDFSM derives them from the name.

## File names

Here you set the pattern the AI follows when it suggests file names.

- **Template:** ready-made patterns to choose from, e.g. "Invoices & receipts" or "Case files &
  projects". If the pattern is empty ("Default – AI decides on its own"), the AI decides itself
  how to build the name.
- **Building blocks:** the pattern as a row of coloured blocks. Drag a block to another position
  with the mouse, × removes it. The separators in between stay where they are when you reorder.
- **Pattern:** the same as text, placeholders in curly braces with any separators in between,
  e.g. `{datum}_{kontakt}_{betreff}`. Clicking one of the coloured buttons below inserts the
  block at the cursor, "+ Custom text" a fixed word. "All placeholders" explains each one.
  `{datum}` gives `2024-03-12` everywhere, the short form `20240312` is `{datum_kompakt}`.
- **Preview:** immediately shows an example name built from the pattern. "With current PDF"
  works it out for the PDF that is selected right now.
- **"Save pattern…"** adds your own pattern to the templates under a name.
- **Blocks "Month" and "Account":** "Month" (`{monat}`) gives the month of the document,
  e.g. `2026-11`; for a bank statement, the month it covers. "Account" (`{konto}`) gives only
  the last four digits of the IBAN, account or card number, e.g. `1234`.
- **"Name bank statements like this: 2026-11_Musterbank_Konto-1234.pdf":** off by default.
  When ticked, bank statements and credit card statements that PDFSM recognises with certainty
  are named after the statement month, the sender and the last four digits of the account or
  card, regardless of the pattern above. Quarterly and annual statements start with `2026-Q4`
  or `2026`. This name is then at the top of the suggestions and also applies when you rename
  or file several files at once. If PDFSM cannot find the month or the account with certainty,
  the usual name suggestion stays. A full IBAN or card number never appears in a suggested name.
- **When moving to a folder:** with "Add folder building blocks", PDFSM adds parts of the target
  folder to the name on moving. The blocks "Folder numbers" and "Folder path" in the same
  pattern do that; clicking one of these two buttons switches the adding on. The name suggestion
  before moving does not contain them yet. If the pattern has neither, your initials, the number
  of the target folder and the date are put in front. The switch "Folder structure in name" next
  to the name suggestions in the middle column does the same.
- **Block "Free name":** the AI decides as it does without a pattern, and the folder blocks are
  still added, e.g. with `{ordnernummern}-{text}`.

## General

- **Sprache / Language:** Automatic (system language), German or English. A different language
  takes effect after restarting the program.
- **Language of AI suggestions:** the language in which the AI suggests file name, category and
  summary: "Same as the interface", Deutsch or English. This applies to new suggestions at once;
  suggestions already calculated stay until the cache is cleared under "Advanced". Your folder
  names, tags and correspondents stay as they are.
- **Display:** the color scheme (Same as system, Light, Dark), the maximum number of folder
  suggestions, "Suggest new folders", "Watch the scan folder (new files appear on their own)",
  "Notice about duplicate files" and "Detect deadlines in documents (payment due, objection)"
  (see [Sorting and naming](03-sortieren.md)).
- **Scanning:** scanning program (with "Browse…" and "Suggestions"), the folder "New scans are
  saved in:" and whether "Scan now" always switches to this folder automatically.
- **Open PDF (double-click on a thumbnail):** built-in preview, the system's default program or
  a program of your choice.
- **Correct perspective of photos (right-click on an image):** the tones used when photographed
  documents are converted.
- **Original after converting and splitting:** for each action "Ask every time", "Move to the
  Recycle Bin" or "Keep".

## Search

Document search: **Folders and drives**, **Mails**, **Text recognition (OCR)**, **Cloud files
and limits**, **Background indexing** (time of the daily run), **Browser interface**,
**Performance** (number of worker processes), **Improve scanned PDFs** (text layer, rotation,
skew), **Storage location and import**, **Semantic search for the chat** and **AI assistants
(MCP)** with the switch "Allow SQL queries on the search database (read-only)".

## Advanced

Rarely used settings. The groups are collapsed at first; click a heading to expand its group.

- **PDF analysis cache:** whether analyses are kept beyond the end of the program and AI
  suggestions are preloaded in the background; "Clear cache".
- **Windows Explorer integration** (Windows only): the entry "Open PDF Sortmeister here" in
  Explorer's right-click menu.
- **Updates:** check for new versions at program start. Only the version number is fetched;
  nothing is downloaded or installed automatically.
- **Backup reminder:** after how many days PDFSM asks whether a backup has been made (0 = off).
- **Support the project** and **Debug / reset** ("Delete learned folder suggestions" cannot be
  undone).

## Backing up data

The **Tools** menu also offers:

- **Back up data (ZIP)...**: save settings, database, search index and AI cache to a ZIP file.
- **Restore data from backup...**: load such a ZIP file at the next start.
- **Check backup status**.

The data is stored on Windows in `%APPDATA%\PDF_Sortier_Meister`, on macOS in
`~/Library/Application Support/PDF_Sortier_Meister`.

Next: [Keyboard shortcuts](08-tastenkuerzel.md)
