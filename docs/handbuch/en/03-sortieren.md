# Sorting and naming

## Name suggestion

PDFSM suggests a file name for the selected PDF. It uses the recognised **date** (e.g. 12.03.2026
or "March 2026"), the **category** (invoice, contract, insurance, bank, salary, tax …), the
**sender** and your previous renamings.

Example: `scan_0042.pdf` becomes `2026-03-12_Springfield Utilities_Electricity bill.pdf`.

**No text found:** If a PDF or an image has no readable text, such as a photo without a text
layer or an almost empty page, PDFSM does not ask the AI at all. Above the name field, a PDF
then shows "No text found – the AI was not asked, suggestions only from file name and date.",
an image shows "No text found – convert to PDF (with text recognition)?" with the button
"Convert to PDF". It creates a searchable PDF next to it; the image is kept.

## Renaming

- The suggested name is in the middle, in the "New file name" field. You can change it there;
  the line below shows what the file will be called. The arrow "Suggestions (…)" above it on the
  right unfolds more suggestions. Clicking a suggestion takes it over.
- `F2` (**Edit › Rename...**) opens the "Rename PDF" window: with the current name, the
  suggestions to click, the field for the new name and a preview. PDFSM adds the `.pdf`
  extension itself.
- You set your own **file name pattern** with placeholders such as
  `{datum}_{kontakt}_{betreff}` (date, contact, subject) under **Settings › File names**; "Edit
  patterns…" next to the expanded suggestions previews the name for the selected PDF.
  Drag fields into the pattern and check the preview for missing information. More in the chapter [Settings](07-einstellungen.md).
- **Let the AI name several PDFs:** select at least two PDFs, right-click one of them ›
  "Auto-rename selected (N) (LLM)" and confirm. An AI provider must be set up for this. PDFSM
  takes the suggestions it has already fetched in the background and only asks the AI for the
  remaining files. The window stays usable meanwhile, and "Cancel" stops the run at once.
  Files that have been moved or deleted in the meantime are skipped. If the AI provider reports
  an error twice in a row, the run stops and gives the reason. At the end you see how many files
  were renamed, skipped, failed or not processed. Word, Excel and image files stay as they are.

### Review PDF names in a folder

Choose **Edit › Rename files in folder…** and select a folder. PDFSM analyses the PDFs
directly in that folder locally. Pick a category and correspondent per row or edit
"New file name" directly. Leave only the PDFs you want checked. Click "Rename" and
confirm the count. `Ctrl+Z` undoes the renames together.

## Moving

- For a single PDF, check the "New file name" field and click the target folder.
  If the name has changed, the confirmation dialog shows both names. Confirm to move
  the PDF and save its metadata.
- **Folder numbers in the name** are added when you move the file. To use them, add
  the "Folder numbers" or "Folder path" block to your file name pattern in
  [Settings](07-einstellungen.md). Even without these blocks, PDFSM uses the name
  from the "New file name" field when moving the PDF.
- If **several files** are selected, a confirmation shows the new names first. "Move and rename"
  gives each file its name and keeps the metadata with the document. With "Move only" the names
  stay as they are and nothing is kept with the document; tax year, amount and category still go
  into the tax report and the search.
- **Location of the paper originals for all:** The same confirmation has "Set location of the
  originals for all:" below the list, with a field that suggests the location you used last.
  With the tick, the location is kept with every PDF, even with "Move only"; for XRechnungen
  (XML files) it is stored in the search index. For Word, Excel and image files the window
  says how many of them get no location.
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

**File a selection.** Select at least two PDFs. Right-click a selected tile and choose
"Rename PDFs and file as suggested (N)…". Check destinations, name conflicts and
duplicates in the preview. Confirm uncertain destinations individually.

## Metadata kept with the document

Below the file name, the middle column has the fields Date, Tax year, Category, Correspondent,
Net amount, Gross amount, Currency, VAT rate, IBAN, Unit (the flat or point of consumption the
document belongs to), Deductible, Original, Tags, Summary and Note. PDFSM **keeps them with the
document**: as metadata of the file (XMP, an ISO standard). What is on the pages stays
unchanged. The data survives copying and moving. In addition it goes into the search index.
E-invoices are an exception (see below): for them the data is kept in the search index only.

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
  find it. A note cannot be saved for Word, Excel and image files; PDFSM says so in the status
  bar. In that case convert the file to a PDF first.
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

Even in a new archive, PDFSM suggests local topics as tags. Click a suggestion to add it
to the field.

### Follow-up

Enter a date such as `2027-01-15` under "Follow-up" and optionally add a note. PDFSM may
suggest a deadline it detected. Click "Save metadata". To remove the follow-up and its
note, clear the date and save again.

In Search, tick "Follow-up due by" and select a date. Earlier dates are included.
At startup, the status bar flags follow-ups due in the active search index.

## Setting one field for many documents

You can enter the tax year, the category, a tag or the location of the original for many PDFs
at once, e.g. the tax year for all receipts in a folder.

1. Select several files: on the tiles with `Ctrl` or `Shift`, and in the same way in the
   "Search" tab (see [Search, mails and chat](05-suche-chat.md)).
2. Right-click one of the selected files › "Set field for all (N)…"; N is the number of selected
   PDFs. If there is no PDF among them, the entry is greyed out.
3. In the "Set field for all" window, choose at "Field:": "Tax year", "Category", "Add tag" or
   "Location of the original". At "Value:" type the value or pick it from the list. For the tax
   year, last year is prefilled.
4. "Set for N documents" writes the value; the button gives the number of PDFs.

- Tax year, category and location replace what is already kept with the document. A tag is
  added, the existing ones stay; separate several with commas.
- The value is kept with the document (for e-invoices in the search index only) and found by
  the search right away.
- PDFs that already have the value stay unchanged; the status bar gives their number.
- Word, Excel and image files, XRechnung XML files and mails in the selection stay unchanged:
  only PDFs carry these details.
- A single `Ctrl+Z` restores the previous state for all of them. Files that were moved or
  renamed in the meantime stay as they are; a notice lists them.

## Applying details from folder names

If you have already sorted your files by hand, e.g. `Taxes 2025/Plumber_Meyer/scan001.pdf`, PDFSM
turns the folder names into details of the documents: the tax year plus a category or a
correspondent.

1. Right-click a folder, in the folder tree on the right or on the row of a subfolder on the left
   › "🏷️ Apply details from folder names…". PDFSM looks through the folder and its subfolders.
2. The "Apply details from folder names" window shows one row for each folder with PDFs: the number
   of PDFs, the tax year, the type ("Category" or "Correspondent") and the name for it. You can
   change tax year, type and name. Untick the folders you want to leave out.
3. "Apply (N PDFs)" enters the details; N is the number of PDFs in the ticked folders.

- **Only empty fields** are filled. Whatever is already kept with the document or in the search
  index stays.
- **Tax year:** It comes from the name of the folder or of the nearest folder above it that names
  a year. If there are two years ("2023-2024"), the field stays empty. PDFSM detects years from
  2000 on by itself; type in older ones.
- **Category or correspondent:** If the folder name contains a correspondent PDFSM already knows,
  it suggests that one, otherwise the folder name without the year as the category.
- **E-invoices** stay unchanged; for them the details are kept in the search index only. PDFSM
  leaves out files that are not PDFs.
- With many PDFs, writing takes a while; a window shows the progress. "Cancel" stops it, and what
  has been entered by then stays. Files that are only online in the cloud are downloaded for this.
- If a file cannot be written, for example because another program has it open, PDFSM names it at
  the end. The others are processed all the same.
- A single `Ctrl+Z` takes back all the details applied. If you have changed one of them in the
  meantime, your change stays.

## E-invoices

An e-invoice (ZUGFeRD, Factur-X or XRechnung inside a PDF) is a PDF that also carries the
invoice data as an embedded XML file. PDFSM recognises such PDFs: the tile shows "E-invoice" at
the bottom left.

- **The file stays unchanged.** When you file it, it is only renamed and moved. Category, tax
  year, note and the other details are then kept in the search index only, not in the file. If
  you pass the file on, these details do not travel with it.
- **Fields from the invoice:** PDFSM fills Correspondent, Date, Net amount, Gross amount,
  Currency, VAT rate and IBAN from the embedded invoice instead of estimating them by text
  recognition or AI. What you saved yourself takes precedence. Above the fields there is a line
  about this that starts with "E-invoice" and the invoice number.
- **Checking the totals:** If line items, VAT and totals of the invoice differ by one cent or
  more, or the invoice states no currency, this line says "Note:" with the difference. This is
  an arithmetic check, not a formal validation of the e-invoice.
- **Blocked:** For an e-invoice, PDFSM refuses splitting, merging, stacking, "Combine front and
  back pages…", "Edit pages…", rotating, straightening and "Edit PDF (LibreOffice)…" with a
  notice. The automatic text layer skips it as well.
- **Search:** The "Search" tab also finds e-invoices by invoice number, recipient, IBAN and
  line items.

Keep the file you received. Sending the file to your tax adviser preserves the embedded
invoice data. A printout does not contain the XML data.

### XRechnung as an XML file

Some e-invoices come without any PDF, only as an XML file. If such an XRechnung is in the scan
folder, it gets a tile marked "XML". PDFSM recognises both syntaxes, UBL and CII. Other XML
files do not appear.

- **Reading:** Clicking the tile shows a readable view in the preview, with sender, recipient,
  line items, totals and payment details. It shows what the file says and does not confirm that
  the invoice is valid.
- **Fields:** Correspondent, date, amounts and IBAN come from the XML file, with the same check
  of the totals as above.
- **Filing:** As with a PDF, by clicking the target folder. The file is only renamed and moved,
  its content stays unchanged.
- **Note and details:** The note, "Save metadata" and "Rename + save metadata" work as with a PDF.
  What you save is kept in the search index only, not in the XML file; it goes along when you file
  the document. Renaming keeps the extension `.xml`. `F2` is for PDFs only. If several files are
  selected, "Rename + save metadata" includes the XML files; Word, Excel and image files stay
  unchanged.
- **View as PDF:** Right-click the tile › "Save view as PDF" puts a PDF next to it whose name
  ends in "(view)". It is for reading only. The XML file is the original, so PDFSM does not
  offer to clear it away afterwards.
- **Search:** Once you have filed the file or saved details for it, the "Search" tab finds it by
  invoice number, sender and line items.

Keep the XML file and pass that on, not the view.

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
