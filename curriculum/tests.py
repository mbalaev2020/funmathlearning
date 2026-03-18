from pathlib import Path
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase

from assessments.models import Question, Test
from curriculum.models import Domain, Grade, Lesson, Standard
from practice.models import PracticeQuestion, SkillSet


class ImportXlsxCurriculumCommandTests(TestCase):
    @patch("curriculum.management.commands.import_xlsx_curriculum.discover_xlsx_file")
    @patch("curriculum.management.commands.import_xlsx_curriculum.read_workbook_sheets")
    def test_prune_keeps_stale_skillsets_and_tests_but_removes_their_questions(self, mock_read_sheets, mock_discover):
        mock_discover.return_value = Path("Math_Content.xlsx")
        mock_read_sheets.return_value = [
            {
                "name": "Lessons",
                "headers": ["Grade", "Domain", "Standard", "Skill Title", "Lesson Title"],
                "rows": [
                    {
                        "grade": "3",
                        "domain": "Operations",
                        "standard": "3.01.01",
                        "skill_title": "Add within 100",
                        "lesson_title": "Adding within 100",
                    }
                ],
            },
            {
                "name": "Questions",
                "headers": [
                    "Standard",
                    "Section",
                    "Question Set",
                    "Question Number",
                    "Question",
                    "Choice A",
                    "Choice B",
                    "Choice C",
                    "Choice D",
                    "Correct Answer",
                    "Explanation",
                ],
                "rows": [
                    {
                        "standard": "3.01.01",
                        "section": "Core",
                        "question_set": "Practice",
                        "question_number": "1",
                        "question": "2 + 3 = ?",
                        "choice_a": "4",
                        "choice_b": "5",
                        "choice_c": "6",
                        "choice_d": "7",
                        "correct_answer": "5",
                        "explanation": "2 plus 3 equals 5.",
                    },
                    {
                        "standard": "3.01.01",
                        "section": "Core",
                        "question_set": "Test",
                        "question_number": "1",
                        "question": "4 + 1 = ?",
                        "choice_a": "4",
                        "choice_b": "5",
                        "choice_c": "6",
                        "choice_d": "7",
                        "correct_answer": "B",
                        "explanation": "4 plus 1 equals 5.",
                    },
                ],
            },
        ]

        grade = Grade.objects.create(level=3)
        domain = Domain.objects.create(grade=grade, name="Operations", slug="operations", sort_order=1)
        standard = Standard.objects.create(domain=domain, code="3.01.01", description="Addition standard")

        stale_skillset = SkillSet.objects.create(title="3.01.01 Old Practice", description="Old imported practice [practice]")
        stale_skillset.related_standards.add(standard)
        PracticeQuestion.objects.create(
            skill_set=stale_skillset,
            question_text="Old question",
            choice_a="1",
            choice_b="2",
            choice_c="3",
            choice_d="4",
            correct_answer="A",
            order=1,
        )

        stale_test = Test.objects.create(title="3.01.01 Old Test", test_type="sectional", grade=grade)
        stale_test.standards.add(standard)
        Question.objects.create(
            test=stale_test,
            text="Old assessment question",
            choice_a="1",
            choice_b="2",
            choice_c="3",
            choice_d="4",
            correct_answer="A",
        )

        call_command("import_xlsx_curriculum", "--xlsx", "Math_Content.xlsx", "--prune")

        self.assertTrue(Lesson.objects.filter(standard=standard, title="Adding within 100").exists())

        stale_skillset.refresh_from_db()
        stale_test.refresh_from_db()

        self.assertTrue(SkillSet.objects.filter(id=stale_skillset.id).exists())
        self.assertTrue(stale_skillset.related_standards.filter(id=standard.id).exists())
        self.assertEqual(PracticeQuestion.objects.filter(skill_set=stale_skillset).count(), 0)

        self.assertTrue(Test.objects.filter(id=stale_test.id).exists())
        self.assertTrue(stale_test.standards.filter(id=standard.id).exists())
        self.assertEqual(Question.objects.filter(test=stale_test).count(), 0)
