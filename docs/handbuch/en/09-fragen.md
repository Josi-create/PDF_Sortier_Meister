# Frequently asked questions and problems

## Windows warns during installation

The program is not signed yet. In the blue window "Windows protected your PC", click "More info"
and then "Run anyway".

## The first start takes long

On the first start, Windows often checks every program file; this can take up to a minute. If the
splash screen is still there after about 5 seconds, it shows at the bottom left "First start:
Windows is checking the program. This can take up to a minute." Just wait; the next starts are
faster. The hint only appears on Windows.

## A scan has no text

When you click a scan, PDFSM reads up to five pages that still lack text. Document search
can process the remaining image pages in the background. In Settings, check that text
recognition is enabled and look at "Max. image pages per PDF:". If the number of remaining
image pages exceeds that limit, automatic text recognition skips the document. The default
is 1,000. Set it to 0 to remove the limit.

Text recognition on clicking has a time limit of three minutes per file. If it takes longer,
PDFSM carries on with the text recognised so far, and the middle column says e.g. "Text
recognition took too long, suggestions without pages 3 to 5". Waiting for the AI's answer does
not count towards this limit.

## The first analysis with Ollama takes long

On the first call after start, Ollama loads the model into memory. This takes one to two minutes,
afterwards it is faster. After five minutes without a request Ollama removes the model from
memory again; the next call then takes that long once more. Without a suitable graphics card,
each document takes half a minute to several minutes; a yellow bar at the top says so on the
first analysis. See [AI providers](06-ki.md).

## The model is missing or Ollama is not running

Double-clicking the AI indicator at the bottom right of the status bar ("LLM: …") opens the
"Background analysis" window. It says what is missing and offers a button to fix it ("Start
Ollama" or use an installed model).

If the model choice does not list all installed models and you moved Ollama's model folder, the
environment variable `OLLAMA_MODELS` helps; see [AI providers](06-ki.md).

## Moved or renamed something by mistake

`Ctrl+Z` undoes it. Deleted files are in the Recycle Bin. Where there is no Recycle Bin (e.g. on
some network drives), PDFSM asks first whether to delete permanently.

## PaperPort files (.max)

PDF Sortmeister does not show the old PaperPort files with the extension `.max`. If you still
have some, convert them to PDF in PaperPort first.

Support for `.max` is not being built proactively, because probably hardly anyone still has such
files. If you need it, open an issue on GitHub: on request (and for a coffee) the developer will
gladly add it.

## Where is my data?

Configuration, learning history, search index and logs are stored on Windows in
`%APPDATA%\PDF_Sortier_Meister`, on macOS in
`~/Library/Application Support/PDF_Sortier_Meister`. On Linux, the default is
`~/.local/share/PDF_Sortier_Meister`. If you set `XDG_DATA_HOME`, look for the
`PDF_Sortier_Meister` folder there. They are deliberately kept when you
uninstall; to remove everything, delete this folder afterwards.

## Reporting a problem

Please report problems and wishes as an issue on GitHub:
<https://github.com/Josi-create/PDF_Sortier_Meister/issues>

The log file `logs\pdf_sortier_meister.log` in the data folder helps a lot (see "Where is my
data?"). The full path is also shown in the "Background analysis" window, in the line "Log
file:"; it opens with a double-click on the AI indicator at the bottom right of the status bar.
The last 30 to 50 lines are usually enough. The file contains file names, so have a quick look
at the lines before you post them publicly. Parts of API keys that start with `sk-` (OpenAI,
OpenRouter, Anthropic) are only written as `sk-***`.

If the program takes long to start, the log shows for every start after how many seconds the
program parts were loaded and the main window was built and visible (lines "Start: …").

If the window does not respond for more than 10 seconds ("Not responding"), PDFSM writes to the
log by itself where in the program it currently is, and afterwards how long the standstill
lasted. If the program was closed in the meantime, the entry is in the log after the next
start. So for a freeze the log file helps in particular.

## Support

PDF Sortmeister is free software (GPL-3.0). **Help › Support the project ...** shows how you can
support the work with a coffee. Nothing gets unlocked by it.
