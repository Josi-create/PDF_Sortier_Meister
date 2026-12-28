# Search, mails and chat

On Linux, systemd schedules indexing for your user account. PDFSM checks idle time on GNOME and KDE and also supports xprintidle on X11. Without idle information, indexing starts at the scheduled time. Keep the AppImage in place. Without systemd, start indexing manually.

## Turning on document search

In the setup wizard, full-text search is already switched on at the first setup, for the scan
and target folders. You can switch it on and off there and under **Settings › Search**. That is
also where you choose the folders and drives to be searched. **Tools › Add folder to search index...**
adds further folders.

Searched are:

- PDFs, including scans. Document search can recognise text on image pages in the background.
  It reuses the text when you move or rename the file. If text is missing from a long scan,
  check the [text recognition settings](09-fragen.md).
- Word, Excel and OpenDocument (`doc`, `docx`, `xls`, `xlsx`, `odt`) and Markdown.
- XRechnung XML files, once you have filed them with PDFSM or saved details for them. They count
  as type "Office".
- **Mails:** Thunderbird, on the Mac also Apple Mail, plus saved `.eml` and `.msg` files (e.g.
  from Outlook).

With scheduling enabled, the index is refreshed **once a day in the background**. If the
computer was off at the scheduled time, PDFSM catches up later when idle. In the "Search" tab,
"Index now" reads the priority folders (e.g. freshly scanned PDFs) immediately, "Start full run"
all configured folders, drives and mailboxes.

## The "Search" tab

`Ctrl+Shift+F` opens the **"Search"** tab next to "Sort". Results show the match highlighted and
with its page; the preview jumps to the matching page. You can filter by type, folder, period and
the PDFSM metadata (tax year, category, correspondent, tag, amount). If at least one document
has a location in the "Original" field, there is also the filter "Original:", and the result
line names the location. The "Sort by:" choice orders by relevance, date or the date in the
file name. If deadline detection is switched on, there is also the filter
"Deadline in the next 30 days" (see [Sorting and naming](03-sortieren.md)).

Search syntax:

| Input | finds |
|---|---|
| `invoice utilities` | all words |
| `"exact phrase"` | exactly this phrase |
| `invoice*` | words starting like this |
| `electricity OR gas` | either word |
| `(electricity OR gas) instalment` | instalment and one of the words in brackets |
| `invoice NOT reminder` | the first without the second |
| `NEAR(notice period, 10)` | both words, at most 10 words apart |
| `heating taxyear:2025 category:Utilities` | heating, only tax year 2025 and category Utilities |

The German operators `ODER` and `NICHT` work as well. Umlauts do not matter. File names, folders
and the subjects of mails are searched too, and for e-invoices also the invoice number,
recipient, IBAN and line items from the invoice data. The "?" next to the search field shows
this help in the program.

**Fields in the search text:** Instead of opening the filters you can narrow the search while
typing. Available are `taxyear:`, `category:`, `correspondent:`, `tag:`, `type:` (pdf, mail, office,
md), `year:2024` and `date:2024-03` (year, month or day of the file or mail); the German names
(`steuerjahr:`, `kategorie:`, `korrespondent:`, `schlagwort:`, `typ:`, `jahr:`, `datum:`) work as
well. Upper and lower case do not matter, two words go in quotation marks:
`correspondent:"Stadtwerke Musterstadt"`. `correspondent:stadtwerke` also finds every sender whose
name contains the word. A field in the search text takes precedence over the same filter in the
interface; the filter controls themselves do not change. An unknown field stays normal search
text. This works wherever you search: in the "Search" tab, in the field at the top, in saved
searches, in the browser interface, in the chat and for AI assistants.

**Saved searches:** "Save search…" remembers the search text and all filters under a name. The
"Saved searches …" selection next to it sets both again and searches right away. Use "⋯" to
rename or delete the selected search.

**The buttons above the result:** Above the view of the selected result there are "Open", "Show
in folder", "Show in Explorer" (on the Mac "Show in Finder") and "Copy path". Right-clicking a
result offers the same. "Show in folder" opens the result's folder on the left in the program
and selects the file. For mails there is no such button; for files that cannot be sorted (e.g.
Markdown) it is greyed out.

**Selecting several results:** A `Ctrl`-click adds a result or takes it out again, a
`Shift`-click selects everything from the result shown to the one you click. The view stays on
the result shown. A plain click or the arrow keys clear the selection. A right-click inside the
selection offers "Set field for all (N)…": it sets the tax year, the category, a tag or the
location of the original for all selected PDFs (see [Sorting and naming](03-sortieren.md)).

**The search field at the top:** The toolbar has the field "Search:"; `Ctrl+F`
(**View › Document search...**) puts the cursor into it. If you type there, you land in the
"Search" tab and keep typing at the top. The field at the top and the large search field in the
tab always show the same text.

**From search to chat:** Next to "Search" there is the button "Ask in chat". It switches to the
chat and takes the search text into the input field. If the search text looks like a question (a
question mark at the end or a whole sentence with "How", "When", "Which" …), "Ask this question
in the chat" appears below: one click asks the question in the chat right away. Questions from
the search apply to the whole collection, not to a PDF that happens to be selected.

**Move results together.** Under "Move…", choose "Selected results…" or "All search results…".
Choose a destination and check the count and folder before confirming. The report lists
files left behind because of name conflicts or locks.

## Mails and their attachments

Mails appear in the result list of the "Search" tab as well. A mail that lies in the scan folder
as an `.eml` or `.msg` file is shown there as a tile (see [Scan folder and target folders](02-ordner.md)).

- **"Open mail"** opens the mail in your mail program. Depending on the format, choose
  **"Save as .eml…"** or **"Save as .msg…"** to keep a copy with your receipts.
- If a mail has a PDF attachment, it carries the sign **"📎 PDF"** in the result list.
- Below the view of the mail there is a line with the number and names of all attachments.
- **"Put PDF attachments into the scan folder":** If the mail has PDF attachments, this button is
  in the button row above the mail and next to the line with the attachments, and in the
  right-click menu of the mail. It copies the PDF attachments into the scan folder; there you sort
  them like a new scan. Pictures and other attachments stay in the mail.

## Chat about your own documents

The **"Chat"** tab at the top, next to "Sort" and "Search", answers questions with the AI you
have set up: the conversation on the left, on the right the preview of the document it is
about. `Ctrl+J` (**View › Chat ("Chat" tab)**) opens it from anywhere and puts the cursor in the
input field. Coming from "Sort", the selected PDF becomes the reference; coming from "Search",
the highlighted hit, if it is a PDF. Ask in plain words, e.g. "How much did I pay for
electricity in 2025?". The chat searches the same index, cites with page numbers, and the
sources are clickable: the preview on the right jumps to the passage.

- The selected PDF is the reference: contract, meter and customer numbers from it bring in linked
  documents (statement, contract, mails).
- The top of the chat says which document the preview is showing and which folder it is in.
- If an answer points to a target folder, "Move to …" moves the PDF there in one click.
- Models with tool calls search and read the collection themselves and show their steps.
- To search the entire collection again, click ✕ next to the reference document.
- Check which file a suggestion below the answer refers to. "Rename to …" changes the file
  name immediately. "Apply metadata" writes the details shown into the PDF. You can undo
  the rename with Ctrl+Z.
- **Appointments to the calendar:** If you ask about a deadline, an appointment or a reminder
  from a letter, there is one button "📅 Add to calendar: <date> <title>" per appointment below
  the answer. One click opens the appointment in the computer's calendar app, with a reminder the
  day before, like the "Add to calendar" button next to the metadata (see [Sorting and
  naming](03-sortieren.md)). If a letter names several dates, there are several buttons. If the
  AI calculated the day instead of reading it, the button's tooltip says from what ("Calculated
  from: …"). Right-click the button › "Save as…" stores the appointment as an `.ics` file in a
  place of your choice. No appointment is created without a click. Such buttons only appear with
  models that use tool calls.
- The chat can use a different model than sorting.

- Press `↑` in the empty input field to recall your last question. Below the answer, check
  elapsed time, AI calls and the number of documents with excerpts. "Details" breaks down the times.
- Select PDF sources and choose "Move PDFs…" to file them together. Right-click the preview
  and choose "Show in Sort" to open the displayed PDF in "Sort".
- Try “Wie viel habe ich für Strom bezahlt?” (How much did I pay for electricity?). For simple
  German questions without a date range, PDFSM can add unambiguous euro invoice totals locally
  from the search index. Check sources and watch for subtotals. Invoices do not prove payment.

**Continue in an AI assistant.** To continue in Claude, ChatGPT or Hermes, choose
"Send directly to another AI …" for a draft or "Cancel and switch …" during a request.
"↗ Continue in another AI app …" below the reply also copies your request, chat
history and file paths to the clipboard. Review the content before pasting it into the
assistant and submitting it. PDFSM does not send an email when you click the button.

## Question about the program

The chat also answers questions about how to use the program, e.g. "How do I split a PDF?". The
answer is then based on this manual and not on your documents.

1. Choose **Help › Question about the program…**. The chat opens, and above the input field it
   says "Question about the program: the answer comes from the manual."
2. Type your question and send it.
3. Below the answer, "In the manual:" lists the chapter and section it comes from. Clicking it
   opens the manual at that place.
4. The ✕ in the line above the input field ends this. After that, questions are about your
   documents again.

- Without AI set up, the chat shows the matching passage of the manual as text.
- If the manual has nothing on the question, the chat says so and offers "Open the manual".
- If you ask about a setting or the answer points to one, "Show in settings: …" appears below
  it. Clicking it opens the settings at the right tab and outlines the place in red.
- Each question stands on its own; here the chat does not refer to earlier questions.
- The selected PDF plays no part in this. It is the reference again once you have ended with ✕.

## Searching one archive on several computers

1. Sync your archive folder to each computer with Nextcloud. Make sure the files you
   want to search have been downloaded in full.
2. On each computer, select the local archive folder under **Settings › Search**.
   Wait for indexing to finish and search for a distinctive word from a document.
3. After moving documents, let them sync before editing them on another computer.
   Search results may differ until the next indexing run.

Each computer builds its own search index. Keep the database and training data on
that computer. Syncing the document folder leaves learned assignments and the file
naming pattern separate on each computer.

### Search and share mappings across computers

In **Settings → Search → Network folder…**, enter the full path of a Windows share, a mounted Linux directory such as /mnt/Archive or a local Nextcloud folder. Keep synchronized files available offline. Enable search, save and run a full index. An unreachable share is skipped. Old results may remain visible until the next successful run.

Maintain a local index per computer. Do not synchronize databases or profile folders. Under **Advanced → Share learned mappings between computers**, review the details and export to a new JSON file. Once synchronized, import on the second computer. Only folder names and keywords are shared, excluding document text and credentials. Import immediately adds suggestions for matching destination folder names. Keep names unique. Use separate files for simultaneous exports. Transfer is manual.

## Browser interface

Optionally the same search is available in the browser at `http://localhost:18425`. It can only
be reached from this computer and can start at sign-in.

## AI assistants (MCP)

Programs such as Claude Code, Claude Desktop or Hermes Agent can search the index directly. Set it
up under **Settings › Search › AI assistants (MCP)**: for Claude Code, Claude Desktop and Hermes
Agent it shows whether they are installed and set up, with a button to set them up.
“Copy setup prompt – ChatGPT and other AI apps” copies the same instructions for all
assistants, including the local service path. Paste the text into a chat with your chosen
assistant and send it. If the client cannot configure the service itself, it should explain
the next steps. Check the connection with a search and restart the assistant if needed. All tools are
read-only; none of them moves or changes anything. With a result, the assistant also sees the
note you gave the document.

## One address, many folders

Search for `"Lindenstraße 8"` in quotes to match the phrase across indexed folders. Our sample archive returns 24 documents, including three unsorted scans. Your results depend on the files you index.

Try this request with an assistant connected through MCP.

> Search PDFSM for “Lindenstraße 8”. Group the results by year and topic. Cite the file and page for each item. Flag possible duplicates and uncertain matches. Do not move files.

Check the sources in the preview. Cloud assistants may send results and document text to their provider.

Next: [AI providers](06-ki.md)
