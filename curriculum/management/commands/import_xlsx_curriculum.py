import html
import os
import posixpath
import re
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from pathlib import Path, PurePosixPath
from typing import Dict, List, Match, Optional, Tuple
from zipfile import ZipFile

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q


LESSON_HEADERS = {
    "track": ("track",),
    "grade": ("grade",),
    "domain": ("domain",),
    "standard": ("standard",),
    "skill_title": ("skilltitle", "skill title"),
    "lesson_title": ("lessontitle", "lesson title"),
    "lesson_order": ("lessonorder", "lesson order"),
    "objective": ("objective (1 sentence)", "objective"),
    "explanation": ("explanation (5-10 sentences)", "explanation (5–10 sentences)", "explanation"),
    "worked_1": ("workedexample1 (step-by-step)", "workedexample1"),
    "worked_2": ("workedexample2 (step-by-step)", "workedexample2"),
    "worked_3": ("workedexample3 (step-by-step)", "workedexample3"),
    "notes": ("notes (optional)", "notes"),
}

QUESTION_HEADERS = {
    "standard": ("standard",),
    "section": ("section", "irrational"),
    "question_set": ("questionset", "question set"),
    "question_number": ("questionnumber", "question number"),
    "question": ("question",),
    "choice_a": ("choicea", "choice a"),
    "choice_b": ("choiceb", "choice b"),
    "choice_c": ("choicec", "choice c"),
    "choice_d": ("choiced", "choice d"),
    "correct_answer": ("correctanswer", "correct answer"),
    "explanation": ("explanation",),
    "hint_1": ("hint1", "hint 1"),
    "hint_2": ("hint2", "hint 2"),
    "correct_feedback": ("correct feedback",),
    "incorrect_feedback": ("incorrect feedback",),
}

REQUIRED_LESSON_ORDER_STANDARDS = {"3.01.01", "3.01.02", "3.01.03"}
REQUIRED_LESSON_FIELDS = {"grade", "domain", "standard", "skill_title"}
REQUIRED_QUESTION_FIELDS = {"standard", "section", "question_set", "question", "correct_answer"}
EXCEL_SERIAL_EPOCH = date(1899, 12, 30)

MAIN_NS = {"main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
WORKBOOK_REL_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
PACKAGE_REL_NS = "{http://schemas.openxmlformats.org/package/2006/relationships}Relationship"


def norm(value) -> str:
    text = str(value or "")
    text = text.replace("\ufeff", "").replace("\u200b", "").replace("\u200c", "").replace("\u200d", "")
    text = text.replace("\u00a0", " ")
    return text.strip()


def console_safe(value) -> str:
    return norm(value).encode("unicode_escape", "backslashreplace").decode("ascii")


def to_int(value):
    value = norm(value)
    if not value:
        return None
    try:
        return int(value)
    except ValueError:
        try:
            return int(float(value))
        except ValueError:
            return None


def standard_domain_sort_hint(standard_code: str):
    parts = norm(standard_code).split(".")
    if len(parts) < 2:
        return None
    token = parts[1].strip()
    if not token.isdigit():
        return None
    return int(token)


def looks_like_prompt_text(value: str) -> bool:
    text = norm(value)
    if not text:
        return False
    if to_int(text) is not None:
        return False
    return " " in text


def normalize_choice_value(value) -> str:
    text = norm(value)
    if not text:
        return ""
    text = text.lstrip("'")
    if len(text) >= 2 and text[0] == text[-1] and text[0] in {"'", '"'}:
        text = text[1:-1]

    compact = text.replace(",", "")
    try:
        numeric = float(compact)
    except ValueError:
        return text

    if numeric.is_integer():
        whole = int(numeric)
        if 20000 <= whole <= 60000:
            parsed = EXCEL_SERIAL_EPOCH + timedelta(days=whole)
            return f"{parsed.month}/{parsed.day}"
        return str(whole)
    return format(numeric, "g")


def normalize_header(value: str) -> str:
    text = norm(value).lower()
    text = text.replace("\u2013", "-").replace("\u2014", "-")
    text = text.replace("\u00e2\u20ac\u201c", "-").replace("\u00e2\u20ac\u201d", "-")
    text = re.sub(r"\s+", " ", text)
    return text


def header_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", normalize_header(value))


def alias_to_field_map(definition: Dict[str, Tuple[str, ...]]) -> Dict[str, str]:
    field_map = {}
    for field_name, aliases in definition.items():
        for alias in aliases:
            field_map[header_key(alias)] = field_name
    return field_map


def contains_required_headers(
    headers: List[str],
    aliases: Dict[str, str],
    required_fields=None,

) -> bool:
    normalized = {header_key(h) for h in headers if norm(h)}
    matched_fields = {aliases[key] for key in normalized if key in aliases}
    required = set(aliases.values()) if required_fields is None else set(required_fields)
    return required.issubset(matched_fields)


def remap_row_fields(row: dict, aliases: Dict[str, str]) -> dict:
    mapped = {}
    for source_key, value in row.items():
        target_key = aliases.get(header_key(source_key))
        if target_key:
            mapped[target_key] = value
    return mapped


def missing_required(row: dict, required: List[str]) -> List[str]:
    return [key for key in required if not norm(row.get(key))]


def forward_fill_context(rows: List[dict], carry_fields: Tuple[str, ...]) -> List[dict]:
    last_seen = {}
    filled = []

    for row in rows:
        current = dict(row)
        for field in carry_fields:
            value = norm(current.get(field))
            if value:
                last_seen[field] = current.get(field)
            elif field in last_seen:
                current[field] = last_seen[field]
        filled.append(current)

    return filled


def html_paragraph(text: str) -> str:
    if not text:
        return ""
    safe = html.escape(text).replace("\n", "<br>")
    return f"<p>{safe}</p>"


def build_lesson_content(row: dict) -> str:
    objective = norm(row.get("objective"))
    explanation = norm(row.get("explanation"))
    worked_1 = norm(row.get("worked_1"))
    worked_2 = norm(row.get("worked_2"))
    worked_3 = norm(row.get("worked_3"))
    notes = norm(row.get("notes"))

    parts = []
    if objective:
        parts.append("<h3>Objective</h3>")
        parts.append(html_paragraph(objective))
    if explanation:
        parts.append("<h3>Explanation</h3>")
        parts.append(html_paragraph(explanation))

    def clean_example_text(text: str) -> str:
        if not text:
            return ""
        return re.sub(r"^\s*(worked\s+)?example\s*\d*\s*[:\.\-\)\s]+\s*", "", text, flags=re.IGNORECASE)

    def strip_aligned_notes(text: str) -> str:
        if not text:
            return ""
        lines = [ln.strip() for ln in text.splitlines()]
        kept = [ln for ln in lines if ln and not ln.lower().startswith("aligned")]
        return "\n".join(kept)

    notes = strip_aligned_notes(notes)

    examples = [clean_example_text(w) for w in (worked_1, worked_2, worked_3) if w]
    if examples:
        parts.append("<h3>Examples</h3>")
        for example in examples:
            parts.append(html_paragraph(example))

    if notes:
        parts.append("<h3>Notes</h3>")
        parts.append(html_paragraph(notes))

    return "\n".join(parts)


def skillset_title_for(standard_code: str, section: str, question_set: str) -> str:
    def title_case_section(text: str) -> str:
        def fix_word(match: Match) -> str:
            word = match.group(0)
            if word.isupper() and len(word) <= 3:
                return word
            return word[:1].upper() + word[1:].lower()

        return re.sub(r"[A-Za-z]+(?:'[A-Za-z]+)?", fix_word, text)

    base = norm(section) or standard_code
    base = re.sub(r"\s+(practice|test)\s*$", "", base, flags=re.IGNORECASE)
    base = title_case_section(base)

    qset = norm(question_set).lower()
    if qset in {"graded", "practice"}:
        suffix = "Practice"
    elif qset in {"test", "exam", "assessment"}:
        suffix = "Test"
    else:
        suffix = (norm(question_set).title() or "Practice")
    return " ".join(part for part in (base, suffix) if part)


def skillset_qset_marker(question_set: str) -> str:
    normalized = norm(question_set).lower() or "graded"
    return f"[import_qset:{normalized}]"


def is_assessment_qset(question_set: str) -> bool:
    return norm(question_set).lower() in {"test", "exam", "assessment"}


def resolve_correct_letter(correct_raw: str, choices: Dict[str, str]) -> str:
    def canonical(value: str) -> str:
        text = norm(value)
        text = text.lstrip("'")
        if len(text) >= 2 and text[0] == text[-1] and text[0] in {"'", '"'}:
            text = text[1:-1]
        text = text.replace("\u2212", "-")
        text = re.sub(r"\s+", "", text)
        return text.casefold()

    if not correct_raw:
        return ""
    upper = correct_raw.upper()
    if upper in choices:
        return upper
    target = canonical(correct_raw)
    if not target:
        return ""
    for letter, text in choices.items():
        if canonical(text) == target:
            return letter
    return ""


def column_index_from_reference(reference: str) -> int:
    letters = "".join(ch for ch in reference if ch.isalpha()).upper()
    if not letters:
        return -1
    total = 0
    for letter in letters:
        total = total * 26 + (ord(letter) - ord("A") + 1)
    return total - 1


def cell_text(cell: ET.Element, shared_strings: List[str]) -> str:
    cell_type = cell.attrib.get("t")

    if cell_type == "s":
        value_node = cell.find("main:v", MAIN_NS)
        if value_node is None or value_node.text is None:
            return ""
        idx = to_int(value_node.text)
        if idx is None or idx < 0 or idx >= len(shared_strings):
            return ""
        return shared_strings[idx]

    if cell_type == "inlineStr":
        inline_node = cell.find("main:is", MAIN_NS)
        if inline_node is None:
            return ""
        return "".join((t.text or "") for t in inline_node.findall(".//main:t", MAIN_NS))

    value_node = cell.find("main:v", MAIN_NS)
    if value_node is not None and value_node.text is not None:
        return value_node.text

    return ""


def load_shared_strings(zip_file: ZipFile) -> List[str]:
    path = "xl/sharedStrings.xml"
    if path not in zip_file.namelist():
        return []

    root = ET.fromstring(zip_file.read(path))
    values = []
    for si in root.findall("main:si", MAIN_NS):
        values.append("".join((t.text or "") for t in si.findall(".//main:t", MAIN_NS)))
    return values


def iter_sheet_rows(zip_file: ZipFile, sheet_path: str, shared_strings: List[str]):
    root = ET.fromstring(zip_file.read(sheet_path))
    for row_node in root.findall("main:sheetData/main:row", MAIN_NS):
        row_number = to_int(row_node.attrib.get("r")) or 0
        values_by_index = {}
        fallback_index = 0

        for cell in row_node.findall("main:c", MAIN_NS):
            reference = cell.attrib.get("r", "")
            index = column_index_from_reference(reference)
            if index < 0:
                index = fallback_index
            fallback_index = index + 1
            values_by_index[index] = cell_text(cell, shared_strings)

        if not values_by_index:
            continue
        yield row_number, values_by_index


def read_workbook_sheets(xlsx_path: Path):
    if not xlsx_path.exists():
        raise CommandError(f"Workbook not found: {xlsx_path}")

    sheets = []
    with ZipFile(xlsx_path) as zip_file:
        workbook_root = ET.fromstring(zip_file.read("xl/workbook.xml"))
        rel_root = ET.fromstring(zip_file.read("xl/_rels/workbook.xml.rels"))
        rel_map = {node.attrib["Id"]: node.attrib["Target"] for node in rel_root.findall(PACKAGE_REL_NS)}
        shared_strings = load_shared_strings(zip_file)

        for sheet in workbook_root.findall("main:sheets/main:sheet", MAIN_NS):
            sheet_name = norm(sheet.attrib.get("name"))
            relation_id = sheet.attrib.get(WORKBOOK_REL_NS)
            target = rel_map.get(relation_id, "")
            if not target:
                continue

            normalized_target = posixpath.normpath(str(PurePosixPath("xl") / target))
            if normalized_target not in zip_file.namelist():
                continue

            headers = []
            rows = []
            for row_number, values_by_index in iter_sheet_rows(zip_file, normalized_target, shared_strings):
                if row_number == 1:
                    max_index = max(values_by_index)
                    headers = [norm(values_by_index.get(idx, "")) for idx in range(max_index + 1)]
                    while headers and not headers[-1]:
                        headers.pop()
                    continue

                if not headers:
                    continue
                row = {}
                for idx, header in enumerate(headers):
                    if not header:
                        continue
                    row[header] = norm(values_by_index.get(idx, ""))

                if any(norm(v) for v in row.values()):
                    rows.append(row)

            sheets.append({
                "name": sheet_name,
                "headers": headers,
                "rows": rows,
            })
    return sheets


def score_candidate(path: Path) -> Tuple[int, float]:
    name = path.name.lower()
    preferred = 0
    if "math_content" in name:
        preferred += 5
    if "math" in name:
        preferred += 2
    if "content" in name:
        preferred += 2
    if "lesson" in name:
        preferred += 1
    try:
        mtime = path.stat().st_mtime
    except OSError:
        mtime = 0.0
    return preferred, mtime


def discover_xlsx_file(project_root: Path, explicit_path: Optional[str], search_roots: Optional[List[str]]):
    if explicit_path:
        path = Path(explicit_path).expanduser()
        if not path.is_absolute():
            path = (Path.cwd() / path).resolve()
        if not path.exists():
            raise CommandError(f"--xlsx file does not exist: {path}")
        if path.suffix.lower() != ".xlsx":
            raise CommandError(f"--xlsx must point to a .xlsx file: {path}")
        return path

    candidates = []
    seen = set()
    roots = []

    if search_roots:
        roots.extend(Path(root).expanduser() for root in search_roots)
    else:
        roots.extend([Path.cwd(), project_root, project_root.parent])

    skip_dirs = {".git", "__pycache__", ".venv", "venv", "node_modules"}
    for root in roots:
        root = root.resolve()
        if not root.exists() or not root.is_dir():
            continue
        if str(root) in seen:
            continue
        seen.add(str(root))

        for current_root, dir_names, file_names in os.walk(root):
            dir_names[:] = [name for name in dir_names if name not in skip_dirs]
            for file_name in file_names:
                if file_name.lower().endswith(".xlsx"):
                    candidates.append(Path(current_root) / file_name)

    if not candidates:
        raise CommandError("No .xlsx file found. Provide --xlsx PATH or place a workbook under this project directory.")

    if len(candidates) == 1:
        return candidates[0].resolve()

    candidates.sort(key=score_candidate, reverse=True)
    return candidates[0].resolve()


class Command(BaseCommand):
    help = "Import lessons and question banks from a local .xlsx workbook."

    def add_arguments(self, parser):
        parser.add_argument(
            "--xlsx",
            help="Optional path to workbook. If omitted, the command recursively searches for a .xlsx file.",
        )
        parser.add_argument(
            "--search-root",
            action="append",
            help="Optional directory to search recursively. Can be provided multiple times.",
        )
        parser.add_argument(
            "--include-old-sheets",
            action="store_true",
            help="Include worksheet names containing 'old'. By default they are skipped.",
        )
        parser.add_argument(
            "--prune",
            action="store_true",
            help="Legacy full prune: equivalent to --prune-lessons plus --prune-questions, and also removes stale imported skill sets/tests.",
        )
        parser.add_argument(
            "--prune-lessons",
            action="store_true",
            help="Delete existing lessons for imported standards when absent from the workbook.",
        )
        parser.add_argument(
            "--prune-questions",
            action="store_true",
            help="Delete existing practice/assessment question rows for imported standards when absent from the workbook, without deleting standards, lessons, skill sets, or tests.",
        )
        parser.add_argument(
            "--prune-standards",
            action="store_true",
            help="Delete standards/domains not present in workbook for grades included in workbook.",
        )

    @transaction.atomic
    def handle(self, *args, **kwargs):
        project_root = Path(__file__).resolve().parents[3]
        xlsx_path = discover_xlsx_file(
            project_root=project_root,
            explicit_path=kwargs.get("xlsx"),
            search_roots=kwargs.get("search_root"),
        )
        include_old_sheets = bool(kwargs.get("include_old_sheets"))
        prune = bool(kwargs.get("prune"))
        prune_lessons = prune or bool(kwargs.get("prune_lessons"))
        prune_questions = prune or bool(kwargs.get("prune_questions"))
        prune_standards = bool(kwargs.get("prune_standards"))

        self.stdout.write(f"Using workbook: {xlsx_path}")
        if not prune_lessons and not prune_questions:
            self.stdout.write("Prune is OFF: existing DB content not present in this workbook will be preserved.")
        if prune_lessons:
            self.stdout.write(self.style.WARNING("Prune-lessons is ON for imported standards."))
        if prune_questions:
            self.stdout.write(self.style.WARNING("Prune-questions is ON for imported standards."))
        if prune:
            self.stdout.write(self.style.WARNING("Legacy full prune is ON: stale imported skill sets/tests will also be removed."))
        if prune_standards:
            self.stdout.write(self.style.WARNING("Prune-standards is ON for grades found in workbook."))

        lesson_aliases = alias_to_field_map(LESSON_HEADERS)
        question_aliases = alias_to_field_map(QUESTION_HEADERS)
        sheets = read_workbook_sheets(xlsx_path)

        lesson_sheet = None
        question_sheets = []

        for sheet in sheets:
            headers = sheet.get("headers", [])
            name = sheet.get("name", "")
            if contains_required_headers(headers, lesson_aliases, REQUIRED_LESSON_FIELDS):
                lesson_sheet = sheet
                continue
            if contains_required_headers(headers, question_aliases, REQUIRED_QUESTION_FIELDS):
                if (not include_old_sheets) and ("old" in name.lower()):
                    self.stdout.write(self.style.WARNING(f"Skipping old question sheet: {name}"))
                    continue
                question_sheets.append(sheet)

        if not lesson_sheet:
            raise CommandError("No worksheet with required lesson headers was found.")
        if not question_sheets:
            raise CommandError("No worksheet with required question headers was found.")

        lessons_rows = [remap_row_fields(row, lesson_aliases) for row in lesson_sheet["rows"]]
        lessons_rows = forward_fill_context(
            lessons_rows,
            carry_fields=("track", "grade", "domain", "standard", "skill_title"),
        )
        workbook_codes_by_grade = {}
        for row in lessons_rows:
            standard_code = norm(row.get("standard"))
            grade_level = to_int(row.get("grade"))
            if not standard_code or grade_level is None:
                continue
            workbook_codes_by_grade.setdefault(grade_level, set()).add(standard_code)

        question_rows = []
        for sheet in question_sheets:
            mapped = [remap_row_fields(row, question_aliases) for row in sheet["rows"]]
            mapped = forward_fill_context(
                mapped,
                carry_fields=("standard",),
            )
            question_rows.extend(mapped)

        question_codes_by_grade = {}
        assessment_row_counts_by_standard = {}
        assessment_sections_by_standard = {}
        for row in question_rows:
            standard_code = norm(row.get("standard"))
            if not standard_code:
                continue
            grade_token = standard_code.split(".", 1)[0]
            grade_level = to_int(grade_token)
            if grade_level is None:
                continue
            question_codes_by_grade.setdefault(grade_level, set()).add(standard_code)
            if is_assessment_qset(row.get("question_set")):
                assessment_row_counts_by_standard[standard_code] = (
                    assessment_row_counts_by_standard.get(standard_code, 0) + 1
                )
                section = norm(row.get("section"))
                assessment_sections_by_standard.setdefault(standard_code, set()).add(section)

        self.stdout.write(
            f"Detected {len(lessons_rows)} lesson rows from '{lesson_sheet['name']}' "
            f"and {len(question_rows)} question rows from {len(question_sheets)} sheet(s)."
        )

        lesson_only_grades = sorted(
            grade_level
            for grade_level, codes in workbook_codes_by_grade.items()
            if codes and not question_codes_by_grade.get(grade_level)
        )
        if lesson_only_grades:
            self.stdout.write(self.style.WARNING(
                "Workbook has lessons but no question rows for grade(s): "
                + ", ".join(str(g) for g in lesson_only_grades)
            ))

        from assessments.models import Question as AssessmentQuestion
        from assessments.models import Test as AssessmentTest
        from curriculum.models import Grade, Domain, Standard, Lesson
        from practice.models import SkillSet, PracticeQuestion, Hint

        lesson_created = 0
        lesson_updated = 0
        standard_created = 0
        standard_updated = 0
        skipped_lessons = 0
        lesson_titles_by_standard = {}
        imported_standard_ids = set()
        standard_code_by_id = {}
        warned_missing_lesson_order = set()
        next_lesson_order_by_standard = {}

        for row in lessons_rows:
            standard_code = norm(row.get("standard"))
            if not standard_code:
                continue

            lesson_required = ["standard", "grade", "domain"]
            missing = missing_required(row, lesson_required)
            if missing:
                skipped_lessons += 1
                self.stdout.write(self.style.WARNING(
                    f"Skipping lesson row missing {', '.join(missing)} for standard {standard_code}."
                ))
                continue

            grade_level = to_int(row.get("grade"))
            if grade_level is None:
                skipped_lessons += 1
                self.stdout.write(self.style.WARNING(
                    f"Skipping lesson row with invalid grade for standard {standard_code}."
                ))
                continue

            domain_name = norm(row.get("domain"))
            skill_title = norm(row.get("skill_title"))
            lesson_title = norm(row.get("lesson_title")) or skill_title
            lesson_order = to_int(row.get("lesson_order"))

            requires_lesson_order = standard_code in REQUIRED_LESSON_ORDER_STANDARDS
            if requires_lesson_order and lesson_order is None:
                lesson_order = next_lesson_order_by_standard.get(standard_code, 1)
                if standard_code not in warned_missing_lesson_order:
                    self.stdout.write(self.style.WARNING(
                        f"Missing lesson_order for required standard {standard_code}; assigning sequential lesson order."
                    ))
                    warned_missing_lesson_order.add(standard_code)
            next_lesson_order_by_standard[standard_code] = max(
                next_lesson_order_by_standard.get(standard_code, 1),
                lesson_order + 1 if lesson_order is not None else 1,
            )

            if not domain_name or not (lesson_title or skill_title):
                skipped_lessons += 1
                self.stdout.write(self.style.WARNING(
                    f"Skipping lesson row missing title/domain for standard {standard_code}."
                ))
                continue

            grade_obj, _ = Grade.objects.get_or_create(level=grade_level)
            domain_obj, _ = Domain.objects.get_or_create(grade=grade_obj, name=domain_name)
            sort_hint = standard_domain_sort_hint(standard_code)
            if sort_hint is not None and domain_obj.sort_order != sort_hint:
                domain_obj.sort_order = sort_hint
                domain_obj.save(update_fields=["sort_order"])

            standard_obj, created = Standard.objects.update_or_create(
                code=standard_code,
                defaults={
                    "domain": domain_obj,
                    "description": skill_title or standard_code,
                },
            )
            standard_created += int(created)
            standard_updated += int(not created)
            imported_standard_ids.add(standard_obj.id)
            standard_code_by_id[standard_obj.id] = standard_code

            content = build_lesson_content(row)
            _, created = Lesson.objects.update_or_create(
                standard=standard_obj,
                title=lesson_title,
                defaults={"content": content},
            )
            lesson_created += int(created)
            lesson_updated += int(not created)
            lesson_titles_by_standard.setdefault(standard_code, set()).add(lesson_title)

        if prune_lessons:
            for standard_code, titles in lesson_titles_by_standard.items():
                standard_obj = Standard.objects.filter(code=standard_code).first()
                if not standard_obj:
                    continue
                Lesson.objects.filter(standard=standard_obj).exclude(title__in=titles).delete()

        question_created = 0
        question_updated = 0
        skipped_questions = 0
        assessment_created = 0
        assessment_updated = 0
        assessment_question_created = 0
        assessment_question_updated = 0
        assessment_question_skipped = 0
        skillset_cache = {}
        assessment_test_cache = {}
        seen_question_numbers = {}
        warned_autonumber_contexts = set()
        imported_orders_by_skillset = {}
        imported_skillset_ids_by_standard = {}
        imported_assessment_texts_by_test = {}
        imported_assessment_ids_by_standard = {}

        for row in question_rows:
            standard_code = norm(row.get("standard"))
            if not standard_code:
                continue

            question_required = ["standard", "section", "question_set", "question", "correct_answer"]
            missing = missing_required(row, question_required)
            if missing:
                skipped_questions += 1
                self.stdout.write(self.style.WARNING(
                    f"Skipping question row missing {', '.join(missing)} for standard {standard_code}."
                ))
                continue

            standard_obj = Standard.objects.filter(code=standard_code).first()
            if not standard_obj:
                skipped_questions += 1
                self.stdout.write(self.style.WARNING(
                    f"No Standard found for code {standard_code}; skipping question row."
                ))
                continue
            standard_code_by_id.setdefault(standard_obj.id, standard_code)

            section = norm(row.get("section"))
            qset = norm(row.get("question_set"))
            raw_qnum = norm(row.get("question_number"))
            qnum = to_int(raw_qnum)

            qgroup_key = (standard_obj.id, section, qset)
            used_numbers = seen_question_numbers.setdefault(qgroup_key, set())
            if qnum is None:
                qnum = 1
                while qnum in used_numbers:
                    qnum += 1
                warn_key = (standard_code, section, qset)
                if warn_key not in warned_autonumber_contexts:
                    reason = "missing" if not raw_qnum else "non-numeric"
                    self.stdout.write(self.style.WARNING(
                        f"{reason.capitalize()} question_number for {standard_code} / {section} / {qset}; "
                        f"assigning sequential numbers."
                    ))
                    warned_autonumber_contexts.add(warn_key)
            elif qnum in used_numbers:
                original = qnum
                while qnum in used_numbers:
                    qnum += 1
                self.stdout.write(self.style.WARNING(
                    f"Duplicate question_number {original} for {standard_code} / {section} / {qset}; "
                    f"reassigning to {qnum}."
                ))
            used_numbers.add(qnum)

            prompt = norm(row.get("question"))
            if raw_qnum and looks_like_prompt_text(raw_qnum) and (not prompt or len(prompt.split()) <= 3):
                prompt = raw_qnum

            choice_a = normalize_choice_value(row.get("choice_a"))
            choice_b = normalize_choice_value(row.get("choice_b"))
            choice_c = normalize_choice_value(row.get("choice_c"))
            choice_d = normalize_choice_value(row.get("choice_d"))
            correct_answer = normalize_choice_value(row.get("correct_answer"))
            explanation = norm(row.get("explanation"))

            choices = {"A": choice_a, "B": choice_b, "C": choice_c, "D": choice_d}
            correct_letter = resolve_correct_letter(correct_answer, choices)
            if not correct_letter:
                self.stdout.write(self.style.WARNING(
                    f"Could not map CorrectAnswer '{console_safe(correct_answer)}' to a choice for {standard_code} Q{qnum}."
                ))
                correct_letter = ""

            if is_assessment_qset(qset):
                if not correct_letter:
                    assessment_question_skipped += 1
                    continue

                split_assessment_tests = (
                    assessment_row_counts_by_standard.get(standard_code, 0) > 10
                    and len(assessment_sections_by_standard.get(standard_code, set())) > 1
                )
                test_key = (standard_obj.id, section if split_assessment_tests else "")
                test_obj = assessment_test_cache.get(test_key)
                if not test_obj:
                    if split_assessment_tests and section:
                        test_title = f"{standard_code} {skillset_title_for('', section, qset)}"
                    else:
                        test_title = f"{standard_code} Test"
                    test_obj = AssessmentTest.objects.filter(
                        title=test_title,
                        standards=standard_obj,
                    ).first()
                    if test_obj:
                        changed = False
                        if test_obj.test_type != "sectional":
                            test_obj.test_type = "sectional"
                            changed = True
                        if test_obj.grade_id != standard_obj.domain.grade_id:
                            test_obj.grade = standard_obj.domain.grade
                            changed = True
                        if changed:
                            test_obj.save(update_fields=["test_type", "grade"])
                        assessment_updated += 1
                    else:
                        test_obj = AssessmentTest.objects.create(
                            title=test_title,
                            test_type="sectional",
                            grade=standard_obj.domain.grade,
                        )
                        assessment_created += 1
                    test_obj.standards.add(standard_obj)
                    assessment_test_cache[test_key] = test_obj

                assessment_question_obj, created = AssessmentQuestion.objects.update_or_create(
                    test=test_obj,
                    text=prompt,
                    defaults={
                        "choice_a": choice_a,
                        "choice_b": choice_b,
                        "choice_c": choice_c,
                        "choice_d": choice_d,
                        "correct_answer": correct_letter,
                        "explanation": explanation,
                    },
                )
                assessment_question_created += int(created)
                assessment_question_updated += int(not created)
                imported_assessment_texts_by_test.setdefault(test_obj.id, set()).add(prompt)
                imported_assessment_ids_by_standard.setdefault(standard_obj.id, set()).add(test_obj.id)
                continue

            skillset_key = (standard_obj.id, section, qset)
            skillset = skillset_cache.get(skillset_key)
            if not skillset:
                title = skillset_title_for(standard_code, section, qset)
                marker = skillset_qset_marker(qset)
                skillset = SkillSet.objects.filter(
                    title=title,
                    related_standards=standard_obj,
                    description__contains=marker,
                ).first()
                if not skillset:
                    base_description = standard_obj.description or "Auto-imported from workbook"
                    skillset = SkillSet.objects.create(
                        title=title[:100],
                        description=f"{base_description} {marker}".strip(),
                    )
                elif marker not in norm(skillset.description):
                    base_description = norm(skillset.description) or standard_obj.description or "Auto-imported from workbook"
                    skillset.description = f"{base_description} {marker}".strip()
                    skillset.save(update_fields=["description"])
                skillset.related_standards.add(standard_obj)
                skillset_cache[skillset_key] = skillset
            imported_skillset_ids_by_standard.setdefault(standard_obj.id, set()).add(skillset.id)

            question_obj, created = PracticeQuestion.objects.update_or_create(
                skill_set=skillset,
                order=qnum,
                defaults={
                    "question_text": prompt,
                    "choice_a": choice_a,
                    "choice_b": choice_b,
                    "choice_c": choice_c,
                    "choice_d": choice_d,
                    "correct_answer": correct_letter,
                    "explanation": explanation,
                },
            )
            question_created += int(created)
            question_updated += int(not created)
            imported_orders_by_skillset.setdefault(skillset.id, set()).add(qnum)

            hint_texts = []
            if qset.lower() != "test":
                hint1 = norm(row.get("hint_1"))
                hint2 = norm(row.get("hint_2"))
                if hint1:
                    hint_texts.append(hint1)
                if hint2:
                    hint_texts.append(hint2)

            question_obj.hints.all().delete()
            for hint in hint_texts:
                Hint.objects.create(question=question_obj, text=hint)

        if prune_questions:
            for skillset_id, orders in imported_orders_by_skillset.items():
                PracticeQuestion.objects.filter(skill_set_id=skillset_id).exclude(order__in=orders).delete()

            for test_id, prompts in imported_assessment_texts_by_test.items():
                AssessmentQuestion.objects.filter(test_id=test_id).exclude(text__in=prompts).delete()

            for standard_id in imported_standard_ids:
                keep_ids = imported_skillset_ids_by_standard.get(standard_id, set())
                stale_qs = SkillSet.objects.filter(related_standards__id=standard_id).distinct()
                if keep_ids:
                    stale_qs = stale_qs.exclude(id__in=keep_ids)
                for stale_skillset in stale_qs:
                    PracticeQuestion.objects.filter(skill_set=stale_skillset).delete()
                    if prune:
                        stale_skillset.related_standards.remove(standard_id)
                        if not stale_skillset.related_standards.exists():
                            stale_skillset.delete()

            for standard_id in imported_standard_ids:
                keep_test_ids = imported_assessment_ids_by_standard.get(standard_id, set())
                standard_code = standard_code_by_id.get(standard_id, "")
                if not standard_code:
                    continue
                stale_tests = AssessmentTest.objects.filter(
                    standards__id=standard_id,
                    test_type="sectional",
                ).filter(
                    Q(title=f"{standard_code} Test") | Q(title__startswith=f"{standard_code} ")
                ).distinct()
                if keep_test_ids:
                    stale_tests = stale_tests.exclude(id__in=keep_test_ids)
                for stale_test in stale_tests:
                    AssessmentQuestion.objects.filter(test=stale_test).delete()
                    if prune:
                        stale_test.standards.remove(standard_id)
                        if not stale_test.standards.exists():
                            stale_test.delete()

        deleted_standards = 0
        deleted_domains = 0
        if prune_standards and workbook_codes_by_grade:
            for grade_level, keep_codes in workbook_codes_by_grade.items():
                stale_standards = Standard.objects.filter(domain__grade__level=grade_level).exclude(code__in=keep_codes)
                deleted_standards += stale_standards.count()
                stale_standards.delete()

                stale_domain_ids = list(
                    Domain.objects.filter(grade__level=grade_level, standards__isnull=True)
                    .values_list("id", flat=True)
                    .distinct()
                )
                deleted_domains += len(stale_domain_ids)
                if stale_domain_ids:
                    Domain.objects.filter(id__in=stale_domain_ids).delete()

            self.stdout.write(self.style.WARNING(
                f"Prune-standards removed {deleted_standards} standard(s) and {deleted_domains} empty domain(s)."
            ))

        self.stdout.write(self.style.SUCCESS(
            "Workbook import completed. "
            f"Standards created={standard_created}, updated={standard_updated}. "
            f"Lessons created={lesson_created}, updated={lesson_updated}, skipped={skipped_lessons}. "
            f"Practice questions created={question_created}, updated={question_updated}, skipped={skipped_questions}. "
            f"Assessments created={assessment_created}, updated={assessment_updated}. "
            f"Assessment questions created={assessment_question_created}, updated={assessment_question_updated}, "
            f"skipped={assessment_question_skipped}."
        ))
