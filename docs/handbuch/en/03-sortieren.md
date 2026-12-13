# Sorting and naming

## Name suggestion

PDFSM suggests a file name for the selected PDF. It uses the recognised **date** (e.g. 12.03.2026
or "March 2026"), the **category** (invoice, contract, insurance, bank, salary, tax …), the
**sender** and your previous renamings.

Example: `scan_0042.pdf` becomes `2026-03-12_Springfield Utilities_Electricity bill.pdf`.

## Renaming

- The suggested name is in the middle, in the "New file name" field. You can change it there;
  the line below shows what the file will be called. The arrow "Suggestions (…)" above it on the
  right unfolds more suggestions. Clicking a suggestion takes it over.
- `F2` (**Edit › Rename...**) opens the "Rename PDF" window: with the current name, the
  suggestions to click, the field for the new name and a preview. PDFSM adds the `.pdf`
  extension itself.
- You set your own **file name pattern** with placeholders such as
  `{datum}_{kontakt}_{betreff}` (date, contact, subject) under **Settings › File names**; "Edit
  patterns…" next to the unfolded suggestions takes you there. The AI suggests names following
  this pattern. More in the chapter [Settings](07-einstellungen.md).

## Moving

- **One click** on a target folder moves the PDF, renames it and keeps the metadata with the
  document.
- If **several files** are selected, a confirmation shows the new names first. "Move and rename"
  gives each file its name and keeps the metadata with the document. With "Move only" the names
  stay as they are and nothing is kept with the document; tax year, amount and category still go
  into the tax report and the search.
- **Location of the paper originals for all:** The same confirmation has "Set location of the
  originals for all:" below the list, with a field that suggests the location you used last.
  With the tick, the location is kept with every PDF, even with "Move only".
- **Copy instead of move:** right-click a target folder › "PDF: copy here", or drag the PDF onto
  the folder while holding `Ctrl` (macOS: Option key). The original stays in the scan folder.
  This way a PDF can go into several folders.

## Filing confident suggestions at once

After a large batch of scans, the best target folder is clear for many files. The **"File
confident suggestions (N)"** button in the toolbar files these in one go; N is their number. A
suggestion counts as confident if it is very certain, clearly ahead of the second best, the
folder already exists and no new folder (for example for a new year) is suggested. If there is
no such suggestion, the button is greyed out.

1. Click the button. The "File confident suggestions" window lists each file with its current
   name, the new name and the target folder.
2. Remove the tick for files that should stay where they are.
3. "File" moves and renames all ticked files and keeps the metadata with the document, like
   "Move and rename" for several files.

A single `Ctrl+Z` brings them all back. Whatever stays behind gets a yellow border: there you
decide yourself.

## Metadata kept with the document

Below the file name, the middle column has the fields Date, Tax year, Category, Correspondent,
Net amount, Gross amount, Currency, VAT rate, IBAN, Unit (the flat or point of consumption the
document belongs to), Deductible, Original, Tags, Summary and Note. PDFSM **keeps them with the
document**: as metadata of the file (XMP, an ISO standard). What is on the pages stays
unchanged. The data survives copying and moving. In addition it goes into the search index.

- With AI set up, PDFSM fills in the fields itself; the "Regenerate AI metadata" button asks the
  AI again. Above the fields it says where the values come from, e.g. "Source: AI suggestion
  (not saved yet)" or, if PDFSM detected them itself without an answer from the AI, "Source:
  detected automatically (not saved yet)". PDFSM only keeps a net amount if the document states
  one or if gross and net match a usual VAT rate. As the unit, a named point of consumption or
  delivery address counts, not the sender's address.
- The fields are kept with the document when you move the PDF to a target folder. If the PDF
  should stay where it is, use "Save metadata" or "Rename + save metadata".
- The **Note** is for your own remarks, e.g. "Copy sent to the tax office". It is kept with the
  document automatically as soon as you leave the field or the document, and search and chat
  find it.
- In the **Original** field you note where the paper is kept, e.g. "Binder 7, basement". While
  you type, the locations used last appear. The "Search" tab can filter by it (see
  [Search, mails and chat](05-suche-chat.md)).
- Separate **Tags** with commas. Write levels with a slash: "Tax/Work expenses" is also found
  under "Tax". If a tag already exists with different capitalisation, PDFSM uses the existing
  spelling when saving: "tax/work expenses" becomes "Tax/Work expenses". The suggestions while
  typing and the "Tag" filter list only show tags that appear in at least two documents or were
  saved in PDFSM; keywords that other people's PDFs bring along are not listed there. Searching
  with `schlagwort:` finds those too.
- For the **Unit**, PDFSM remembers the folder when you file a document and suggests it at the
  top for the next document of the same unit. **Tools › Learned units...** shows these links as
  a list: Unit, Meter / contract account, Folder and how often documents were filed there. If a
  row is wrong, "Delete" removes it after a confirmation; the folder is then no longer suggested
  for this unit. Documents and folders stay unchanged.

## Deadlines

If you like, the AI also reads a deadline from the document during the normal analysis, e.g. a
payment due date or a date for an objection. Switch this on under **Settings › General ›
Display** with "Detect deadlines in documents (payment due, objection)"; it is off at first.
Only a day that is written as a date in the document is detected.

- The metadata then include the field **Deadline**: the date and a short text saying what it is
  for. You can change both.
- **"Add to calendar"** creates an all-day appointment on the day of the deadline, with a
  reminder the day before, and opens it in the calendar program of the computer (e.g. Outlook,
  Apple Calendar or Thunderbird). You confirm the appointment there. PDFSM itself does not remind
  you.
- In the "Search" tab, the filter **"Deadline in the next 30 days"** shows the documents whose
  deadline is coming up.

## Correspondents

The correspondent is the other party of a letter: the sender of mail you receive, or the
recipient of letters you wrote yourself. The **"Correspondents"** tab on the left lists all
correspondents from the search index; document search must be switched on for this. PDFSM
groups different spellings of the same sender.

- The "Search correspondent…" field narrows the list.
- **One click** on a correspondent shows their documents below, with date, file name, location
  and category.
- Clicking a document selects it like a PDF under "PDFs": with fields, preview and folder
  suggestions. Use `Ctrl` or `Shift` to select several. The documents can be dragged onto a
  folder; a double-click opens the document.
- **Right-click** a document › "Open folder on the left" shows its folder in the left column.
- **"Clean up…"** has the AI re-assess documents in the target folders whose correspondent is
  missing or cannot be right (e.g. your own name). The number of documents is shown first; you
  can cancel at any time.
- From the middle column: right-click the "Correspondent" field › "Show all documents of …".

So that PDFSM does not take you for the correspondent, enter your name under **Settings ›
Personal data**.

## Tax report

**Tools › Tax report...** shows, for each tax year and category, the number of documents and the
gross, net and deductible totals. It is based on all sorted documents that have a tax year
saved. It counts what the metadata say when you file the document in a target folder: tax year,
amounts, category and Deductible.

Whether a document is deductible is chosen before filing, in the field **"Deductible"** (yes,
partly or no). The field shows the value already noted on the document. The AI does not fill it
in, and PDFSM does not take it over from the last document of the same sender: you decide for
each document yourself. "Save metadata" notes it on the document.

- **"Deductible total"** only contains documents marked as deductible.
- **"Partly deductible total"** gives the gross amount of the documents marked as "partly"
  deductible. PDFSM does not know the deductible share; that is why these documents are not
  included in "Deductible total".
- **"Export as CSV"** saves the table as a CSV file, e.g. for your tax return. With the German
  interface the amounts are written with a comma (`1190,00`) so that a German Excel reads them
  as numbers, with the English interface with a point.

Next: [Stacking, splitting and pages](04-stapeln-trennen.md)
