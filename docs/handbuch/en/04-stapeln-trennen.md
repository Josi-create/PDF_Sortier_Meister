# Stacking, splitting and pages

## Stacking PDFs

As in PaperPort: if you drag one PDF onto another, PDFSM puts it **in front**, like a sheet on a
pile. The dragged PDF becomes page 1, the target PDF keeps its name and location. `Ctrl+Z` undoes
the stacking.

You can also select several PDFs and join them into a new file with **right-click › "Merge PDFs
(…)…"**. PDFSM asks for the name of the new file first.

### Front and back pages from two scans

If the feeder of your scanner reads only one side per sheet, you scan sheets printed on both
sides in two passes: all front pages first, then the pile turned over. That gives two PDFs, one
with pages 1, 3, 5 and one with 6, 4, 2. Select exactly these two PDFs and choose
**right-click › "Combine front and back pages…"**. The window shows the pages in the new order
and asks:

- **Which file contains the front pages?** The older of the two is preselected.
- **"Back pages were scanned in reverse order":** the box is ticked, which is the usual case for
  a pile that was turned over. Untick it if the back pages were scanned in the same order as the
  front pages.

"Combine" creates a new PDF in the same folder; the two scans are not changed. Afterwards PDFSM
asks, as after merging, whether the two single PDFs should go to the Recycle Bin (`Ctrl+Z` brings
them back). If the file with the back pages has fewer pages, the last sheets stay without a back
page. If it has more pages than the one with the front pages, nothing can be combined. Signed
and encrypted PDFs are not used.

## Splitting a PDF

- **Right-click a tile › "Split PDF...":** in the window, choose "Save all … pages separately"
  or "Extract specific pages:" and enter the pages, separated by commas or as a range, e.g.
  `1,3,5-7`. The new files are created in the same folder.
- **Right-click › "AI-assisted splitting...":** the AI splits a scanned pile with several
  documents at the document boundaries. A window shows the proposal: each row becomes a PDF of
  its own, pages and file name can be changed. "Split document …" divides a row, "Merge with the
  document before" removes a boundary again. Nothing is split until you click "Split".
- After splitting, PDFSM asks whether the original should go to the Recycle Bin; after merging,
  whether the single PDFs should. You can have the answer remembered with "Do not ask again" and change it later under
  **Settings › General › Original after converting and splitting**. `Ctrl+Z` brings back an
  original that was cleared away.

## Editing pages

**Right-click a tile › "Edit pages…"** shows all pages of the PDF as small images. Use it to
delete, rotate and reorder single pages:

1. Click a page, or several with `Ctrl` or `Shift`.
2. "Delete" (or `Del`) marks the pages for deletion; a second click takes that back.
   "90° counterclockwise" and "90° clockwise" rotate them.
3. Change the order by dragging or with "Move forward" and "Move back".
4. "Mark blank pages" looks for almost white pages, e.g. blank reverse sides, and marks them for
   deletion. Have a look at them before you save.
5. Only "Save" changes the file.

PDFSM makes a backup copy first; `Ctrl+Z` brings back the previous state.

## Rotating and straightening pages

- **Right-click a tile › "Rotate"** rotates the whole PDF by 90° counterclockwise, 90° clockwise
  or 180°. If several PDFs are selected, it applies to all of them. Rotate single pages under
  "Edit pages…".
- **Right-click › "Rotate" › "Straighten (scanned at an angle)"** measures pages that were fed
  in at an angle and straightens them.
- Both can be undone with `Ctrl+Z`.
- For new scans both can happen automatically: pages that are upside down or sideways are saved
  the right way up, skewed pages are straightened. The scanned image is not recalculated; a
  backup copy is made first. Switch this on and off under **Settings › Search › Improve scanned
  PDFs**.

## Text layer

Scanned PDFs without text can get the recognised text as an **invisible layer**. Then Explorer,
Acrobat and other programs find the text too. The scanned image stays unchanged, and a backup
copy is made first. Signed, encrypted and PDF/A files are left untouched.

You set this under **Settings › Search › Improve scanned PDFs** at "Write text layer:". There,
"Show changed PDFs / undo…" lists all changed PDFs; single changes can be taken back.

Next: [Search, mails and chat](05-suche-chat.md)
