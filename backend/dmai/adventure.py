"""Carrega aventuras em PDF e converte para texto que o modelo consegue ler."""

import argparse
from pathlib import Path

import pymupdf
import pymupdf4llm

DEFAULT_PDF_PATH = Path("a_most_potent_brew/892902-A_Most_Potent_Brew.pdf")
DEFAULT_OUTPUT_PATH = Path("a_most_potent_brew/adventure.txt")
OUTPUT_FORMATS = ("txt", "md")


def extract_plain_text_from_pdf(pdf_path: Path) -> str:
    page_texts = []
    with pymupdf.open(pdf_path) as document:
        for page_number, page in enumerate(document, start=1):
            page_texts.append(f"===== PAGE {page_number} =====\n{page.get_text()}")
    return "\n".join(page_texts)


def extract_markdown_from_pdf(pdf_path: Path) -> str:
    return pymupdf4llm.to_markdown(str(pdf_path), use_ocr=False)


def extract_from_pdf(pdf_path: Path, output_format: str) -> str:
    if output_format == "md":
        return extract_markdown_from_pdf(pdf_path)
    return extract_plain_text_from_pdf(pdf_path)


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--pdf", type=Path, default=DEFAULT_PDF_PATH, help="PDF da aventura"
    )
    parser.add_argument(
        "--format",
        choices=OUTPUT_FORMATS,
        default="txt",
        help="txt (texto puro) ou md (Markdown com estrutura)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="arquivo de saída (padrão: adventure.<formato> ao lado dos PDFs)",
    )
    parser.add_argument(
        "--preview",
        type=int,
        default=0,
        help="mostra os primeiros N caracteres do texto",
    )


def run(args: argparse.Namespace) -> int:
    output_path = args.out or DEFAULT_OUTPUT_PATH.with_suffix(f".{args.format}")
    full_text = extract_from_pdf(args.pdf, args.format)
    output_path.write_text(full_text, encoding="utf-8")
    print(f"Texto salvo em {output_path} ({len(full_text)} caracteres)")
    if args.preview > 0:
        print(full_text[: args.preview])
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    add_arguments(parser)
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
