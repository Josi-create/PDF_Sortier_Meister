# Getting started

PDF Sortmeister (PDFSM for short) sorts scanned PDFs into your own folders, gives them
meaningful names and finds them again later. Your PDFs stay in ordinary folders, including OneDrive.
If you use cloud AI, the provider may receive excerpts from your documents. See the
[AI chapter](06-ki.md) for details.

## Installation

- **Windows:** Download `PDF_Sortier_Meister_Setup.exe` from the release page on GitHub and run
  it. Windows shows a warning on first start ("Windows protected your PC") because the program
  is not signed yet: click "More info", then "Run anyway". If you prefer not to install
  anything, use the portable ZIP. The first start can take up to a minute (see
  [Frequently asked questions](09-fragen.md)).
- **macOS:** Download the matching DMG (Apple Silicon or Intel), open it and drag
  "PDF Sortier Meister" to "Applications".
- **Linux (x86-64, experimental):** Download `PDF_Sortier_Meister-x86_64.AppImage`.
  Allow the file to run as a program in its properties, then open it.
  For text recognition, install Tesseract and the language packs for your documents
  using your package manager. Windows and macOS packages already include Tesseract.
- **Update:** Simply install the new version over the old one. Settings and learning data are
  kept. **Help › Check for updates...** tells you whether a newer version exists.
- **What’s new:** On the first start after an update, the status bar at the bottom shows
  "New in v…" once, with the new version number. In the English interface, clicking it opens
  the release page in your browser. The ✕ next to it hides the notice. **Help › What’s new**
  does the same at any time. In the German interface, notice and menu item instead show a list
  of what has been added or changed since the version you used before, across skipped
  versions too and without internet.

## The setup wizard

On first start, a wizard guides you through the setup:

1. **Scan folder:** the folder where new scans arrive.
2. **Target folders:** the folders you sort into (e.g. `Taxes 2026`, `Insurance`).
3. **AI assistant (optional):** The wizard checks the graphics card and recommends a local model
   or a cloud provider. Sorting works without AI, too.
4. Depending on the provider: **set up Ollama**, choose a model for LM Studio or enter the
   **API key**. LM Studio is only offered if it is already running on the computer.
5. **Document search:** On the first setup, "Enable document search" is already ticked, and
   only the scan and target folders are ticked. Further folders and drives are listed below
   without a tick. If you do not want search, untick it.

You can run the wizard again at any time via **Tools › Setup wizard...**.

For a cloud provider, the wizard asks for your consent. Use "Copy link" to open the
provider’s address in the browser of your choice.

## The main window

At the top there are three tabs: **"Sort"**, **"Search"** (full-text search) and **"Chat"**
(questions to the AI; both see [Search, mails and chat](05-suche-chat.md)). The "Sort" tab has
three columns:

- **Left:** the files of the scan folder as tiles. Above them the tabs **"PDFs"** and
  **"Correspondents"**.
- **Middle:** the selected PDF: at the top its name and the folder it is in, plus the suggested
  file name, the metadata and the preview.
- **Right:** the target folders: "Suggested targets" as tiles at the top, the folder tree
  below.

**Help › Getting started** shows the short guide to this workflow again. **Help › Manual**
(`F1`) opens this manual. With **Help › Question about the program…** the chat answers questions
about using the program from the manual (see [Search, mails and chat](05-suche-chat.md)).
**Help › About PDF Sortmeister** also shows the preview image of the music video "Sort It,
Meister"; clicking it opens the video on YouTube in your browser.

## The workflow in three steps

1. Click a PDF on the left. The middle shows the preview and suggests a file name.
2. Adjust the name if needed.
3. Click the target folder on the right and confirm. The PDF is moved and renamed, and its
   metadata is kept with the document, all in one step. `Ctrl+Z` undoes it.

Tip for beginners: practise on a copy of a scan folder first. The program really moves and
renames files.

Next: [Scan folder and target folders](02-ordner.md)
