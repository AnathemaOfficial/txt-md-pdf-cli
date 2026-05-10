# txt-md-pdf-cli

Fast local CLI to convert `.txt`, `.md`, and `.markdown` files to PDF.

No login. No upload. No external dependency. Your files stay on your machine.

## Why

Most web converters ask you to upload files, create an account, or work one document at a time. This tool is built for local batches:

```powershell
python .\txtmdpdf.py . -o .\pdfs --recursive --overwrite
```

Run it from the folder that contains your notes or docs, and it creates PDFs directly.

## Features

- Convert `.txt`, `.md`, and `.markdown`.
- Convert a single file or a full folder.
- Recursive folder conversion.
- One PDF per input file.
- Handles duplicate names like `sample.md` and `sample.txt`.
- Supports `A4` and `Letter`.
- Works without installing PDF libraries.
- Includes a small test suite.

## Quick Start

Clone the repository, then run from the project folder:

```powershell
python .\txtmdpdf.py .\examples\sample.md
```

Convert one file to an exact output path:

```powershell
python .\txtmdpdf.py .\notes.md -o .\notes.pdf --overwrite
```

Convert every supported file in the current folder:

```powershell
python .\txtmdpdf.py . -o .\pdfs --overwrite
```

Convert a folder recursively:

```powershell
python .\txtmdpdf.py .\documents -o .\pdfs --recursive --overwrite
```

## Use from Any Folder

If the script lives somewhere else, call it by full path:

```powershell
python "G:\SYF PROJECT\txt-md-pdf-cli\txtmdpdf.py" . -o .\pdfs --recursive --overwrite
```

The `.` means "use the folder I am currently in".

## Install Locally

From the project folder:

```powershell
python -m pip install -e .
```

Then use:

```powershell
txtmdpdf . -o .\pdfs --recursive --overwrite
```

## Options

- `-o, --output`: PDF output path for one file, or output folder for multiple files.
- `-r, --recursive`: search subfolders.
- `--overwrite`: replace existing PDFs.
- `--page-size a4|letter`: choose page format.
- `--margin 54`: set PDF margin in points. 72 points = 1 inch.
- `--no-title`: do not add the source filename as a title.

## Markdown Support

This tool targets clean text documents, not full publishing workflows. It supports common Markdown:

- headings
- paragraphs
- lists
- quotes
- horizontal rules
- fenced code blocks
- simple inline cleanup for links, code, bold, and italic markers

Images, complex tables, footnotes, and embedded HTML are not rendered.

## Tests

From the project folder:

```powershell
python -B -m unittest discover -s .\tests -t .
```

From the parent workspace folder:

```powershell
python -B -m unittest discover -s .\txt-md-pdf-cli\tests -t .\txt-md-pdf-cli
```

## Roadmap

- Desktop GUI with folder picker.
- Optional merged PDF output.
- Better Markdown rendering.
- Packaged Windows release.

## License

MIT
