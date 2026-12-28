# Stacking, splitting and pages

Select files in "Sort". Depending on your selection, the toolbar lets you rotate left
or right, convert to PDF or automatically straighten photos during conversion.

To print a PDF in the preview, press `Ctrl+P` (Mac `Cmd+P`) or right-click and choose
"Print…". Use the tile menu to print multiple selected files. PDFSM asks before handing
other formats to the operating system.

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

- **Which file contains the front pages?** The one scanned first is preselected: the one with
  the lower number in its name (`scan_0052` before `scan_0053`), otherwise the file created
  first. If that is wrong, choose the other one. As the name of the new file, the window
  suggests the name of the front-pages file with `_combined` added.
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
  whether the single PDFs should. You can have the answer remembered with "Do not ask again"
  and change it later under **Settings › General › Original after converting and splitting**.
  `Ctrl+Z` brings back an original that was cleared away.
- If you only took out single pages, the original still contains all pages. PDFSM then asks
  every time, even if "Move to the Recycle Bin" is remembered, and this question has no "Do not
  ask again": otherwise the remaining pages would only be left in the Recycle Bin. If "Keep" is
  remembered, the original stays without a question.
- E-invoices cannot be split, merged or stacked, and their pages cannot be edited or rotated
  either: a notice gives the reason and the file stays as it is (see
  [Sorting and naming](03-sortieren.md)).

## Editing pages

**Right-click a tile › "Edit pages…"** shows all pages of the PDF as small images. Use it to
delete, rotate and reorder single pages:

1. Click a page, or several with `Ctrl` or `Shift`.
2. "Delete" (or `Del`) marks the pages for deletion; a second click takes that back.
   "90° counterclockwise" and "90° clockwise" rotate them.
3. Change the order by dragging, with "Move forward" and "Move back" or with `Ctrl+←` and
   `Ctrl+→`.
4. "Mark blank pages" looks for almost white pages, e.g. blank reverse sides, and marks them for
   deletion. Have a look at them before you save.
5. Only "Save" changes the file.

PDFSM makes a backup copy first; `Ctrl+Z` brings back the previous state.

## Editing a PDF with LibreOffice

To change text on a page, black something out or insert something, PDFSM opens the PDF in the
free program LibreOffice Draw.

1. **Right-click a tile › "Edit PDF (LibreOffice)…"**. A notice explains the steps, then the PDF
   opens in LibreOffice Draw.
2. Change the page there.
3. In LibreOffice, choose **"File > Export as PDF…"**, keep the suggested folder and file name,
   and confirm overwriting.

PDFSM then replaces the PDF with the new version and writes the metadata back; `Ctrl+Z` brings
back the previous version. LibreOffice works on a copy: your PDF stays unchanged until you
export. If you save under a different name or in a different folder, you get a separate file
there without the metadata.

- Scanned pages are images: you can draw or write on top of them, but you cannot change the
  scanned text itself.
- If the text is no longer searchable afterwards, the status bar says so; then use
  **right-click › "Redo OCR"**.
- Signed PDFs stay unchanged; the edited version is placed next to them.
- If LibreOffice is missing, a notice explains where to get the free download.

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
copy is made first. Signed, encrypted and PDF/A files and e-invoices are left untouched.

You set this under **Settings › Search › Improve scanned PDFs** at "Write text layer:". There,
"Show changed PDFs / undo…" lists all changed PDFs; single changes can be taken back.

Text that the AI deciphered from handwriting can also go into the PDF as a text layer: after
**right-click › "Decipher handwriting with AI (image recognition)"**, the "Handwriting
deciphered" window has the box "Also embed as a text layer in the PDF". It is ticked at first,
and PDFSM remembers your choice. "Use as text" writes the layer, with the same safeguards as
above; `Ctrl+Z` takes it back. The single words are not placed exactly where they are in the
image: searching and copying work, precise highlighting does not.

## Converting images and Office files

Images, Word and Excel files and text files appear as tiles on the left as well. A right-click
turns them into a PDF; it is created next to the file.

- **"Convert to PDF"** on an image creates a searchable PDF (with text recognition). The image
  is placed on an A4 page, portrait or landscape depending on the image, fitted with a 1 cm
  margin. The image itself is not downscaled or recalculated. A scan that is already A4 size
  and a perspective-corrected photo of an A4 letter stay without a margin.
- **Photos of documents:** "Convert to PDF and correct perspective automatically" detects the
  sheet in the photo, straightens it and adjusts the tones; if the detection is uncertain, the
  perspective correction window opens. With "Convert to PDF and correct perspective by hand"
  you set the four corners of the sheet yourself. Choose the tones under **Settings › General ›
  Correct perspective of photos (right-click on an image)**.
- **Several images selected:** "Convert to separate PDFs (… images)" makes a PDF of its own from
  each image, "Merge into one PDF (… images)" a joint one, in the order of the view. Perspective
  correction is then in the submenu "Correct perspective of photos (… images)".
- **Check the result:** For book pages, check the gutter too. PDFSM shows the PDF before
  clearing away the images. If the preview fails, PDFSM keeps the images. After cleanup,
  press `Ctrl+Z` once to restore the images and again to undo the conversion. PDFSM keeps
  any PDFs you have edited since conversion.
- **Word, Excel and text files:** "Convert to PDF"; for Word and Excel there is also "Convert to
  PDF/A (long-term archive)".
- Afterwards PDFSM asks whether the original should go to the Recycle Bin. The answer can be
  remembered as with splitting.
- **XRechnung as an XML file:** Here the entry is called "Save view as PDF". The XML file stays
  as the original, without a question (see [Sorting and naming](03-sortieren.md)).
- **Mails (`.eml`, `.msg`):** Here, too, the entry is called "Save view as PDF", and the mail file stays
  where it is without a question (see [Scan folder and target folders](02-ordner.md)).

Next: [Search, mails and chat](05-suche-chat.md)
