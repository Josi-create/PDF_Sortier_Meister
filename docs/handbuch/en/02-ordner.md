# Scan folder and target folders

## Scan folder

The scan folder is the inbox: this is where the scanner puts new PDFs. PDFSM shows it on the left
like a file manager.

- **Change the scan folder:** **File › Open scan folder...** (`Ctrl+O`) or the "Scan folder"
  button in the toolbar.
- **Favorites:** Right-click a folder in the folder tree or a subfolder row › "★ Add to
  favorites", or right-click the path line › "Add the current folder to the favorites". The
  folder then appears in the favorites bar above the path line; one click opens it.
  Right-clicking a favorite offers "Remove", "Rename (display name)", "Move left" and "Move
  right". The folder from "New scans are saved in:" (see "Scan now") is at the very front by
  itself. If you change it, the new one replaces the old entry; favorites you added or renamed
  yourself stay. If you remove it, it only comes back the next time this folder changes.
- **Go straight to a folder:** Click the path bar, type a path such as `F:\Scans` or
  `~/Documents` and press `Enter`. If the path is invalid, the current folder stays open.
  Click the folder icon on the right to browse for a folder.
- **Search folders:** Click the magnifying glass at the right of the path line, or an empty part of
  the line, to open a search field. Type part of a folder name; PDFSM searches below the open
  folder and the target folders. Clicking a result opens the folder on the left, `Esc` closes the
  field.
- **Subfolders** are listed as rows above the tiles; a double-click opens them. The row
  ".. parent folder" takes you one level up (`Alt+↑`). The back arrow on the left of this row
  goes back to the folder that was open before (`Alt+←`); without a previous folder it is greyed
  out.
- **Delete an empty subfolder:** right-click the row › "🗑️ Delete folder (to the Recycle
  Bin)", as in the folder tree on the right. This only works for folders that contain nothing at
  all; otherwise the entry is greyed out. After a confirmation the folder goes to the Recycle
  Bin, and `Ctrl+Z` brings it back, also after deleting in the folder tree.
- **Tile size and order:** Above the tiles you find the folder name, the count and two
  selection boxes: one for the tile size (Small, Medium or Large as in Explorer), one for the
  order of the files. If the left column is narrow, the two selection boxes move to a second
  line below the folder name. Small and medium tiles show a large preview on hover.
- **New scans** appear as tiles by themselves. `F5` refreshes the view manually.
- **Start from Explorer (Windows):** right-click a folder or a PDF › "Open PDF Sortmeister
  here".

Sort incoming scans by correspondent or category in either direction. Files without a
matching value come last. Your selection stays intact.

## Opening ZIP files

If there is a ZIP file in the scan folder, e.g. a downloaded photo archive, it appears among the
subfolders as a row of its own with the 🗜 symbol and the number of files inside, e.g. "ZIP · 12
files". PDFSM never changes the ZIP file itself.

- **Open:** A double-click or right-click › "🗜 Open" opens the ZIP file like a folder. PDFs,
  images and Office files inside appear as tiles, subfolders in the ZIP as folder rows. You sort
  them away as usual. The row ".. parent folder" takes you back to the folder of the ZIP file.
- **What is left out:** Other file types stay hidden; the status bar gives their number. PDFSM
  does not open a ZIP file inside the ZIP file by itself. If the ZIP file is protected with a
  password, PDFSM tells you so; then extract it with the file manager.
- **Where the files are:** PDFSM only extracts into a working folder, which it deletes again when
  you quit. Whatever you sort away is then in the target folder and still contained in the ZIP
  file as well. If you quit the program while a ZIP file is open, the next start begins in the
  folder of the ZIP file.
- **Convert images:** PDFs created from images in the ZIP appear next to the ZIP file.
- **Extract everything:** Right-click the row › "Extract all to …" creates a folder with the
  ZIP file's name next to it (with "(1)" appended if that already exists), extracts everything
  into it and opens it.
- **Protection:** PDFSM skips entries whose path would lead out of the folder. Very large or
  suspiciously highly compressed contents stop the extraction with a message. If extracting takes
  longer, a window shows the progress; you can cancel it there.

## Archiving email with PDF Sortier Meister

1. **Save a message.** Drag a message from Outlook or Thunderbird into a local folder or save
   it there as an `.eml` or `.msg` file. PDFSM needs no mailbox access. In a synced folder such
   as `Archive/00_Inbox`, make sure the files have finished downloading. Scans, messages and
   downloads can share the same inbox.
2. **Open the inbox.** Select the folder as your scan folder. If you prefer separate inboxes,
   open “Scanner inbox” and “Email inbox” in turn and choose **“★ Add to favorites”** for each.
   Use the favorites bar to switch between them.
3. **Review the suggestion.** Click the “✉ E-mail” tile to preview the sender, recipients,
   date, subject, text and attachments. Double-click to open your mail app. Check the file name
   and target folder. Change either if needed or create a new folder. PDFSM learns from your
   choice when you confirm the filing operation.
4. **Find the message again.** Include the archive folder in the search scope. Once indexed,
   words from the message body can find it in [search and chat](05-suche-chat.md).

For local AI, choose **Ollama** with a local model running on your computer in
[AI settings](06-ki.md). Suggestions can also use attachment names and up to 1,500 characters
of readable text from the first page of each of the first three PDF attachments, up to 10 MB
each. This step does not run OCR on image scans. If you use a cloud provider, these excerpts
may also be sent to that service.

**Original and attachments.** Filing keeps the message and all attachments intact. Right-click
and select **“Put PDF attachments into the scan folder”** to save extra copies beside the message.
PDFSM adds a number if a name is taken. **“Save view as PDF”** saves the header, text and
attachment list without embedding the attachments. PDFSM displays HTML as plain text.

**Duplicates.** With duplicate warnings enabled, PDFSM marks identical files. “Possible email
copy” flags similar exports such as EML and MSG versions of the same message. Hover over the
notice to see the paths. Check both messages and their attachments before deleting anything.
The notice itself never deletes files.

## Scan now

The **"Scan now"** button in the toolbar starts your scanning program. You set it under
**Settings › General › Scanning**; the "Suggestions" button lists the scanning programs found on
the computer. The field "New scans are saved in:" holds the folder your scanning program saves
to. If it is empty, PDFSM asks for it the first time you use "Scan now". If another folder is open
on the left, PDFSM asks whether to switch to the scan folder; "Always switch automatically from now
on" turns this question off. When the new scan appears there, it is selected and shown right away.

Scanning itself happens in the scanning program. Any program that saves PDFs into a folder
works.

## Target folders

Target folders are the folders you sort into. They are in the folder tree on the right. Clicking
a folder moves the selected PDF there.

- **Add:** **File › Add target folder...**, the "+ Target folder" button in the toolbar or
  "+ Add" above the folder tree.
- **Suggestions:** PDFSM reads the content of the PDF and shows matching folders above the folder
  tree under "Suggested targets" as tiles. Existing folders have a green border, new ones a dashed blue border. Clicking a tile moves the PDF there. PDFSM
  learns from each of your decisions. If it finds a year in the document, it offers e.g.
  `Taxes 2026/Receipts` next to `Taxes 2025/Receipts`. If this folder does not exist yet, it is
  shown as "➕ new:" and only created after a confirmation (can be switched off with "Suggest
  new folders" under **Settings › General**). The year only changes in the target folder and
  below it; a folder above it such as `Archive 2015` stays as it is. If the target folder itself
  is a year folder such as `Taxes 2025`, creating `Taxes 2026/Receipts` also adds `Taxes 2026`
  to the target folders right away.
- **Suggestions from the start:** If PDFSM has not learned anything for a document yet, e.g. right
  after setting it up with an archive that is already filled, it suggests up to two folders where
  similar documents are already stored ("Similar documents are stored there (…)"). This also
  works without AI. If the document belongs to another year, PDFSM takes the matching year
  folder if it exists. These suggestions come after the learned ones and those of the AI. If
  there is no suggestion at all, it says "No suggestions yet. They appear once you file
  documents."
- **Subfolders of a suggestion:** right-click a suggestion tile › "Subfolders" lists the
  subfolders of this target. Clicking one of them moves the selected file straight there. At the
  bottom, "New subfolder…" creates a folder and puts the selected file into it. If nothing is
  selected on the left, the subfolders are greyed out; creating one still works.
- **Show a suggestion in the folder tree:** right-click a suggestion tile › "Show in the tree".
  The folder tree jumps to this folder and expands it, even if it is deeply nested. This way you
  see its subfolders and can drag the PDF into one of them.
- **Divider lines:** The line between the suggestions and the folder tree can be dragged. When
  you release it, it snaps to a whole row of tiles. The line between the left column and the
  middle snaps so that whole tile columns fit on the left.
- **Search folders:** In the field "Search folders (e.g. Cert*) or enter a path" above the folder
  tree, type part of a folder name. A full path works too, and so does a network path such as
  `\\server\share\…`. Below it you can click through its subfolders; if it is not yet under your
  target folders, the line with ➕ adds it. PDFSM checks a network path in the background after
  you pause typing for a second; meanwhile it says "Checking network path …", and the window
  stays usable. A NAS that first has to wake up gets up to 15 seconds. If it does not answer, it
  says "Network drive unreachable".
- **Network drives:** The scan folder and target folders may be on a network drive (`Z:\`) or a
  share (`\\server\share`); you add them like any other folder. If the drive is not responding,
  PDFSM waits only briefly instead of freezing. The target folder stays in the list and is shown
  greyed out with "⚠ … (unreachable)" at the end of the folder tree. As soon as the drive
  responds again, PDFSM loads it by itself.
- **Recycle bin and system folders:** Folders such as `$RECYCLE.BIN` or `System Volume
  Information`, on macOS `.Trash`, and hidden folders are not shown anywhere: not in the
  suggestions, the folder tree, the subfolders above the tiles or the folder search. Search does
  not index files from there. This also applies if a whole drive is set as a target folder.

## Last moved to

After moving, the status bar at the bottom shows **"Last moved to: …"** with the target folder
and the folder above it, e.g. "Taxes 2025 › Receipts". The note briefly lights up yellow when it
changes.

- **One click** on the note opens the folder on the left and selects the moved files.
- **Earlier targets** are shown by right-clicking the note or under **View › Last moved to**.
- The note also remembers copies and whole folders that you moved or copied.
- The list is kept until you quit the program.

## Managing files

- **Multiple selection** with `Shift`- or `Ctrl`-click, select all with `Ctrl+A`, clear the
  selection with `Esc`.
- **Drag and drop:** PDFs can be dragged onto a target folder.
- **Delete:** `Del` moves the selected files to the Recycle Bin.
- **Right-click a PDF tile:** The menu has five groups, separated by lines. At the top, viewing
  options include "Open PDF", the file location and "Copy path". The location command
  is "Show in Explorer" on Windows, "Show in Finder" on macOS and "Show in file manager"
  on Linux. Next come the file actions ("Rename...", "Move to...",
  "Create copy"), then everything that changes the pages (merging, splitting, "Edit pages…",
  "Edit PDF (LibreOffice)…", "Rotate"; see [Stacking, splitting and pages](04-stapeln-trennen.md)), then text recognition
  ("Redo OCR", "Repeat OCR with …", "Decipher handwriting with AI (image recognition)") and, at
  the very bottom, deleting. If several files are selected, the file group also has
  "Auto-rename selected (N) (LLM)" and "Set field for all (N)…" (see [Sorting and
  naming](03-sortieren.md)). For a password-protected PDF, "Remove password protection…" is at
  the very top: PDFSM asks for the password and saves a copy without protection next to the
  original.
- **Undo:** `Ctrl+Z` takes back the last action, e.g. moving, renaming or stacking.

**Edit › Trash history** shows which files PDFSM removed, when and from which folder.
Choose 1 to 365 days or all entries. The status stays unknown if the operating system
cannot report it.

## Duplicate files

PDFSM recognises files with exactly the same content, even if their names differ.

- **Twice in the same folder:** the tiles show the strip "Duplicate of …".
- **Already in another folder:** the tile shows a yellow sign of two offset sheets at the top
  left. Point at the tile with the mouse and the tooltip names the location. This way you see it
  before you check target and name. The sign appears shortly after the folder is opened. It
  needs document search (see [Search, mails and chat](05-suche-chat.md)); without a search index
  there is no sign.
- **When filing:** if the content already exists in another folder, the "File already exists"
  window asks first. "File anyway" files it, "Move new file to Recycle Bin" discards it; the
  existing file stays where it is.
- **Cleaning up:** **Tools › Find duplicate files …** finds identical files in the open folder
  and its subfolders.
- **Across the whole archive:** **Tools › Find duplicates across the entire archive …** finds
  identical files in all folders of the search index, e.g. copies in two different target
  folders. Individual EML and MSG files are included. Mailboxes are excluded.
  Without document search the entry is greyed out. Files
  changed since the last index run are missing from the list. The checksums the list compares
  are added by every full index run in the step "Completing checksums"; an older index therefore
  finds all duplicate PDFs only after a full run. Files that are only online in the cloud are
  not downloaded for this.
- **Second scan of the same sheet:** In the window for the whole archive, the identical files
  are followed by the section "Probably duplicates (second scan)". It lists PDFs that are not
  exactly identical but whose text in the search index matches by at least 90 %, with the
  percentage for each group. Only PDFs with the same number of pages and enough text are
  compared; nothing is read again for this. "Tick all but the oldest in each group" leaves these
  files out: look at them first (double-click shows the file in the file manager) and tick them
  yourself.
- In both windows, tick the files that should go to the Recycle Bin; "Tick all but the oldest in
  each group" does this in one go. At least one file of each group stays. Before deleting, PDFSM
  checks every ticked file once more; `Ctrl+Z` brings them back.
- **Switching off:** under **Settings › General › Display**, "Notice about duplicate files"
  switches off the strip, the sign and the question.

Next: [Sorting and naming](03-sortieren.md)
