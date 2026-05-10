#!/usr/bin/env python3
"""Small CLI to convert .txt and .md files to simple PDF documents."""

from __future__ import annotations

import argparse
import re
import sys
import textwrap
from dataclasses import dataclass
from pathlib import Path


SUPPORTED_EXTENSIONS = {".txt", ".md", ".markdown"}
PAGE_SIZES = {
    "a4": (595, 842),
    "letter": (612, 792),
}


@dataclass(frozen=True)
class Style:
    font: str
    size: int
    leading: int
    before: int = 0
    after: int = 0
    indent: int = 0
    char_factor: float = 0.52


@dataclass(frozen=True)
class Block:
    text: str
    style: str


STYLES = {
    "title": Style("F2", 22, 27, before=0, after=14, char_factor=0.54),
    "h1": Style("F2", 20, 25, before=8, after=8, char_factor=0.54),
    "h2": Style("F2", 17, 22, before=8, after=7, char_factor=0.54),
    "h3": Style("F2", 15, 20, before=7, after=6, char_factor=0.54),
    "h4": Style("F2", 13, 18, before=6, after=5, char_factor=0.54),
    "paragraph": Style("F1", 11, 15, before=0, after=5),
    "quote": Style("F3", 11, 15, before=2, after=6, indent=18),
    "bullet": Style("F1", 11, 15, before=0, after=3, indent=16),
    "code": Style("F4", 9, 13, before=3, after=6, indent=12, char_factor=0.60),
    "blank": Style("F1", 11, 9),
    "rule": Style("F1", 11, 12, before=5, after=8),
}


def clean_inline_markdown(text: str) -> str:
    """Remove common inline Markdown markers while preserving readable text."""
    text = re.sub(r"!\[([^\]]*)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = text.replace("**", "").replace("__", "")
    text = text.replace("`", "")
    text = re.sub(r"(?<!\w)[*_](.*?)[*_](?!\w)", r"\1", text)
    return text.strip()


def parse_markdown(content: str, title: str | None = None) -> list[Block]:
    blocks: list[Block] = []
    if title:
        blocks.append(Block(title, "title"))

    in_code = False
    code_lines: list[str] = []

    for raw_line in content.splitlines():
        line = raw_line.rstrip()

        if line.strip().startswith("```"):
            if in_code:
                blocks.append(Block("\n".join(code_lines), "code"))
                code_lines = []
                in_code = False
            else:
                in_code = True
            continue

        if in_code:
            code_lines.append(line)
            continue

        stripped = line.strip()
        if not stripped:
            blocks.append(Block("", "blank"))
            continue

        if re.fullmatch(r"[-*_]{3,}", stripped):
            blocks.append(Block("", "rule"))
            continue

        heading = re.match(r"^(#{1,6})\s+(.+)$", stripped)
        if heading:
            level = min(len(heading.group(1)), 4)
            blocks.append(Block(clean_inline_markdown(heading.group(2)), f"h{level}"))
            continue

        quote = re.match(r"^>\s?(.*)$", stripped)
        if quote:
            blocks.append(Block(clean_inline_markdown(quote.group(1)), "quote"))
            continue

        bullet = re.match(r"^\s*([-*+])\s+(.+)$", line)
        if bullet:
            blocks.append(Block(f"- {clean_inline_markdown(bullet.group(2))}", "bullet"))
            continue

        numbered = re.match(r"^\s*(\d+[.)])\s+(.+)$", line)
        if numbered:
            blocks.append(
                Block(f"{numbered.group(1)} {clean_inline_markdown(numbered.group(2))}", "bullet")
            )
            continue

        blocks.append(Block(clean_inline_markdown(stripped), "paragraph"))

    if in_code and code_lines:
        blocks.append(Block("\n".join(code_lines), "code"))

    return collapse_paragraphs(blocks)


def parse_text(content: str, title: str | None = None) -> list[Block]:
    blocks: list[Block] = []
    if title:
        blocks.append(Block(title, "title"))

    for raw_line in content.splitlines():
        line = raw_line.rstrip()
        blocks.append(Block(line, "paragraph" if line.strip() else "blank"))

    return blocks


def collapse_paragraphs(blocks: list[Block]) -> list[Block]:
    collapsed: list[Block] = []
    paragraph_parts: list[str] = []

    def flush_paragraph() -> None:
        if paragraph_parts:
            collapsed.append(Block(" ".join(paragraph_parts), "paragraph"))
            paragraph_parts.clear()

    for block in blocks:
        if block.style == "paragraph" and block.text:
            paragraph_parts.append(block.text)
            continue
        flush_paragraph()
        collapsed.append(block)

    flush_paragraph()
    return collapsed


def pdf_literal(text: str) -> bytes:
    raw = text.encode("cp1252", errors="replace")
    escaped = bytearray()
    for byte in raw:
        if byte in (40, 41, 92):
            escaped.extend(b"\\" + bytes([byte]))
        elif byte in (9, 10, 13):
            escaped.append(32)
        elif byte < 32 or byte > 126:
            escaped.extend(f"\\{byte:03o}".encode("ascii"))
        else:
            escaped.append(byte)
    return b"(" + bytes(escaped) + b")"


def wrap_block_text(text: str, style: Style, usable_width: int) -> list[str]:
    width = max(12, int((usable_width - style.indent) / (style.size * style.char_factor)))
    if "\n" not in text:
        return textwrap.wrap(text, width=width, break_long_words=True) or [""]

    wrapped: list[str] = []
    for line in text.splitlines():
        if not line:
            wrapped.append("")
            continue
        wrapped.extend(
            textwrap.wrap(
                line,
                width=width,
                break_long_words=True,
                replace_whitespace=False,
                drop_whitespace=False,
            )
        )
    return wrapped or [""]


def render_pdf(
    blocks: list[Block],
    output_path: Path,
    *,
    page_size: str = "a4",
    margin: int = 54,
) -> None:
    page_width, page_height = PAGE_SIZES[page_size]
    usable_width = page_width - (margin * 2)
    pages: list[bytes] = []
    commands: list[bytes] = []
    y = page_height - margin

    def finish_page() -> None:
        nonlocal commands
        if commands:
            pages.append(b"\n".join(commands) + b"\n")
            commands = []

    def ensure_space(height: int) -> None:
        nonlocal y
        if y - height < margin:
            finish_page()
            y = page_height - margin

    def draw_text(text: str, x: int, y_pos: int, style: Style) -> None:
        commands.append(
            b"BT /"
            + style.font.encode("ascii")
            + b" "
            + str(style.size).encode("ascii")
            + b" Tf "
            + str(x).encode("ascii")
            + b" "
            + str(y_pos).encode("ascii")
            + b" Td "
            + pdf_literal(text)
            + b" Tj ET"
        )

    for block in blocks:
        style = STYLES[block.style]
        if block.style == "blank":
            ensure_space(style.leading)
            y -= style.leading
            continue

        if block.style == "rule":
            ensure_space(style.leading + style.before + style.after)
            y -= style.before
            commands.append(
                f"q 0.6 w {margin} {y} m {page_width - margin} {y} l S Q".encode("ascii")
            )
            y -= style.after
            continue

        lines = wrap_block_text(block.text, style, usable_width)
        block_height = style.before + (len(lines) * style.leading) + style.after
        ensure_space(block_height)
        y -= style.before

        x = margin + style.indent
        for line in lines:
            draw_text(line, x, y, style)
            y -= style.leading
        y -= style.after

    finish_page()
    if not pages:
        pages.append(b"")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(build_pdf_bytes(pages, page_width, page_height))


def build_pdf_bytes(pages: list[bytes], page_width: int, page_height: int) -> bytes:
    objects: list[bytes] = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"",  # pages tree placeholder
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Oblique /Encoding /WinAnsiEncoding >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>",
    ]

    page_object_ids: list[int] = []
    for content in pages:
        content_id = len(objects) + 2
        page_id = len(objects) + 1
        page_object_ids.append(page_id)
        objects.append(
            (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {page_width} {page_height}] "
                f"/Resources << /Font << /F1 3 0 R /F2 4 0 R /F3 5 0 R /F4 6 0 R >> >> "
                f"/Contents {content_id} 0 R >>"
            ).encode("ascii")
        )
        objects.append(b"<< /Length " + str(len(content)).encode("ascii") + b" >>\nstream\n" + content + b"endstream")

    kids = b" ".join(f"{page_id} 0 R".encode("ascii") for page_id in page_object_ids)
    objects[1] = b"<< /Type /Pages /Kids [" + kids + b"] /Count " + str(len(page_object_ids)).encode("ascii") + b" >>"

    output = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for index, obj in enumerate(objects, start=1):
        offsets.append(len(output))
        output.extend(f"{index} 0 obj\n".encode("ascii"))
        output.extend(obj)
        output.extend(b"\nendobj\n")

    xref_offset = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(output)


def detect_encoding(path: Path) -> str:
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "cp1252"):
        try:
            raw.decode(encoding)
            return encoding
        except UnicodeDecodeError:
            continue
    return "utf-8"


def read_text_file(path: Path) -> str:
    return path.read_text(encoding=detect_encoding(path), errors="replace")


def collect_inputs(paths: list[Path], recursive: bool) -> list[Path]:
    files: list[Path] = []
    for path in paths:
        if path.is_dir():
            pattern = "**/*" if recursive else "*"
            files.extend(
                item
                for item in path.glob(pattern)
                if item.is_file() and item.suffix.lower() in SUPPORTED_EXTENSIONS
            )
        elif path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS:
            files.append(path)
        else:
            print(f"Ignore: {path} (format non supporte ou introuvable)", file=sys.stderr)
    return sorted(dict.fromkeys(files))


def output_for(input_path: Path, output: Path | None, multiple: bool) -> Path:
    if output is None:
        return input_path.with_suffix(".pdf")
    if multiple or output.suffix.lower() != ".pdf":
        return output / f"{input_path.stem}.pdf"
    return output


def unique_output_for(input_path: Path, output_path: Path, used_outputs: set[Path]) -> Path:
    output_path = output_path.resolve()
    if output_path not in used_outputs:
        used_outputs.add(output_path)
        return output_path

    extension_label = input_path.suffix.lower().lstrip(".") or "file"
    candidate = output_path.with_name(f"{output_path.stem}-{extension_label}{output_path.suffix}")
    counter = 2
    while candidate in used_outputs:
        candidate = output_path.with_name(
            f"{output_path.stem}-{extension_label}-{counter}{output_path.suffix}"
        )
        counter += 1

    used_outputs.add(candidate)
    return candidate


def convert_file(
    input_path: Path,
    output_path: Path,
    *,
    overwrite: bool,
    page_size: str,
    margin: int,
    include_title: bool,
) -> None:
    if output_path.exists() and not overwrite:
        raise FileExistsError(f"{output_path} existe deja. Ajoutez --overwrite pour le remplacer.")

    content = read_text_file(input_path)
    title = input_path.stem if include_title else None
    if input_path.suffix.lower() in {".md", ".markdown"}:
        blocks = parse_markdown(content, title=title)
    else:
        blocks = parse_text(content, title=title)
    render_pdf(blocks, output_path, page_size=page_size, margin=margin)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="txtmdpdf",
        description="Convertit des fichiers .txt et .md en PDF simples, sans dependance externe.",
    )
    parser.add_argument("inputs", nargs="+", type=Path, help="Fichier(s) ou dossier(s) a convertir.")
    parser.add_argument("-o", "--output", type=Path, help="PDF cible ou dossier de sortie.")
    parser.add_argument("-r", "--recursive", action="store_true", help="Parcourt les dossiers recursivement.")
    parser.add_argument("--overwrite", action="store_true", help="Remplace les PDF existants.")
    parser.add_argument("--page-size", choices=sorted(PAGE_SIZES), default="a4", help="Format de page.")
    parser.add_argument("--margin", type=int, default=54, help="Marge en points PDF. 72 points = 1 pouce.")
    parser.add_argument("--no-title", action="store_true", help="N'ajoute pas le nom du fichier comme titre.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    input_paths = [path.resolve() for path in args.inputs]
    files = collect_inputs(input_paths, args.recursive)
    if not files:
        print("Aucun fichier .txt ou .md a convertir.", file=sys.stderr)
        return 1

    multiple = len(files) > 1
    converted = 0
    used_outputs: set[Path] = set()
    for file_path in files:
        try:
            target = output_for(file_path, args.output.resolve() if args.output else None, multiple)
            target = unique_output_for(file_path, target, used_outputs)
            convert_file(
                file_path,
                target,
                overwrite=args.overwrite,
                page_size=args.page_size,
                margin=args.margin,
                include_title=not args.no_title,
            )
        except Exception as exc:
            print(f"Echec: {file_path} -> {exc}", file=sys.stderr)
            continue

        converted += 1
        print(f"OK: {file_path} -> {target}")

    return 0 if converted else 1


if __name__ == "__main__":
    raise SystemExit(main())
