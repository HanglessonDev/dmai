"""Limpeza mecânica de texto extraído de PDFs. Não reordena conteúdo."""

import argparse
import re
from pathlib import Path

DEFAULT_INPUT_PATH = Path("a_most_potent_brew/adventure.md")
DEFAULT_OUTPUT_PATH = Path("a_most_potent_brew/adventure_clean.md")

HEADING_PATTERN = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
HTML_COMMENT_PATTERN = re.compile(r"<!--.*?-->", re.DOTALL)
PICTURE_TEXT_PATTERN = re.compile(
    r"<!--\s*Start of picture text\s*-->.*?<!--\s*End of picture text\s*-->",
    re.DOTALL,
)
GLUED_OF_PATTERN = re.compile(r"\bof([A-Za-z]+)\b")
LEGIT_WORDS_STARTING_WITH_OF = {"oft", "often", "oftentimes", "ofttimes"}
TERMINAL_PUNCTUATION = (".", "!", "?", ":", ";", '"', "”", "’", "'", ")", "*")
NEVER_MERGE_PREFIXES = ("#", "|", "```")


def normalize_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = "\n".join(line.rstrip() for line in text.split("\n"))
    return re.sub(r"^•\s+", "- ", text, flags=re.MULTILINE)


def remove_comments_and_picture_text(text: str) -> str:
    text = PICTURE_TEXT_PATTERN.sub("", text)
    return HTML_COMMENT_PATTERN.sub("", text)


def drop_sections(text: str, headings_to_drop: list[str]) -> str:
    target_titles = {heading.strip().lower() for heading in headings_to_drop}
    kept_lines = []
    skipping_level = None  # nível do título da seção que está sendo removida
    for line in text.split("\n"):
        heading_match = HEADING_PATTERN.match(line)
        if heading_match:
            level = len(heading_match.group(1))
            title = heading_match.group(2).strip().lower()
            if skipping_level is not None and level <= skipping_level:
                skipping_level = None
            if skipping_level is None and title in target_titles:
                skipping_level = level
                continue
        if skipping_level is None:
            kept_lines.append(line)
    return "\n".join(kept_lines)


def drop_matching_lines(text: str, patterns: list[str]) -> str:
    compiled_patterns = [re.compile(pattern, re.IGNORECASE) for pattern in patterns]
    kept_lines = [
        line
        for line in text.split("\n")
        if not any(pattern.search(line) for pattern in compiled_patterns)
    ]
    return "\n".join(kept_lines)


def fix_glued_of(text: str) -> tuple[str, list[str]]:
    fixed_words = []

    def split_word(match: re.Match) -> str:
        whole_word = match.group(0)
        if whole_word.startswith("off") or whole_word in LEGIT_WORDS_STARTING_WITH_OF:
            return whole_word
        fixed_words.append(whole_word)
        return f"of {match.group(1)}"

    return GLUED_OF_PATTERN.sub(split_word, text), fixed_words


def join_broken_blocks(text: str) -> tuple[str, int]:
    blocks = [block.strip() for block in re.split(r"\n\s*\n", text) if block.strip()]
    merged_blocks = []
    join_count = 0
    for block in blocks:
        continuation = re.sub(r"^[-•]\s+", "", block)
        can_merge = (
            merged_blocks
            and continuation[:1].islower()
            and not merged_blocks[-1].startswith(NEVER_MERGE_PREFIXES)
            and not block.startswith(NEVER_MERGE_PREFIXES)
            and not merged_blocks[-1].endswith(TERMINAL_PUNCTUATION)
        )
        if can_merge:
            merged_blocks[-1] = f"{merged_blocks[-1]} {continuation}"
            join_count += 1
        else:
            merged_blocks.append(block)
    return "\n\n".join(merged_blocks) + "\n", join_count


def clean_text(
    text: str, drop_headings: list[str], drop_line_patterns: list[str]
) -> tuple[str, dict]:
    text = normalize_text(text)
    text = remove_comments_and_picture_text(text)
    text = drop_sections(text, drop_headings)
    text = drop_matching_lines(text, drop_line_patterns)
    text, fixed_words = fix_glued_of(text)
    text, join_count = join_broken_blocks(text)
    return text, {"fixed_words": fixed_words, "joined_blocks": join_count}


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--in", dest="input_path", type=Path, default=DEFAULT_INPUT_PATH, help="arquivo .md de entrada")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUTPUT_PATH, help="arquivo limpo de saída")
    parser.add_argument(
        "--drop-heading",
        action="append",
        default=[],
        metavar="TITULO",
        help="remove a seção cujo título seja exatamente TITULO (repetível)",
    )
    parser.add_argument(
        "--drop-line",
        action="append",
        default=[],
        metavar="REGEX",
        help="remove as linhas que casem com REGEX (repetível)",
    )


def run(args: argparse.Namespace) -> int:
    original_text = args.input_path.read_text(encoding="utf-8")
    cleaned_text, report = clean_text(original_text, args.drop_heading, args.drop_line)
    args.out.write_text(cleaned_text, encoding="utf-8")
    print(f"Limpo: {len(original_text)} -> {len(cleaned_text)} caracteres. Salvo em {args.out}")
    print(f"Blocos unidos: {report['joined_blocks']}")
    print(f"Palavras coladas corrigidas ({len(report['fixed_words'])}): {', '.join(report['fixed_words'])}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    add_arguments(parser)
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
