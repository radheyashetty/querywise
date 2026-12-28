import pytest
from sqlglot.errors import SqlglotError

from backend.catalog import Table
from backend.schema_reader import read_schema
from backend.validation import check_expression, check_query

tables = [Table(**t) for t in read_schema("""
    CREATE TABLE school.courses(id int PRIMARY KEY, title text);
    CREATE TABLE school.marks(id int, course_id int, score numeric);
""")]


@pytest.mark.parametrize("sql", [
    "SELECT title FROM school.courses",
    "SELECT c.title, AVG(m.score) FROM school.courses c JOIN school.marks m ON c.id=m.course_id GROUP BY c.title",
    "WITH a AS (SELECT score FROM school.marks) SELECT MAX(score) FROM a",
    "SELECT COUNT(*) FROM school.marks",
    "SELECT score, RANK() OVER (ORDER BY score DESC) FROM school.marks",
])
def test_accept_preview(sql):
    assert check_query(sql, tables).endswith(";")


@pytest.mark.parametrize("sql", [
    "SELECT salary FROM school.marks",
    "SELECT m.salary FROM school.marks m",
    "SELECT * FROM other.marks",
    "SELECT * FROM school.marks; SELECT 1",
    "DELETE FROM school.marks",
    "SELECT * INTO a FROM school.marks",
    "SELECT * FROM school.marks FOR UPDATE",
    "SELECT custom_fn(score) FROM school.marks",
    "WITH x AS (DELETE FROM school.marks RETURNING *) SELECT * FROM x",
    "SELECT id FROM school.marks m JOIN school.courses c ON m.course_id=c.id",
])
def test_reject_invalid_preview(sql):
    with pytest.raises((ValueError, SqlglotError)):
        check_query(sql, tables)


def test_metric_choices():
    check_expression("AVG(marks.score)", tables)
    with pytest.raises((ValueError, SqlglotError)):
        check_expression("SUM(marks.fees)", tables)


def test_choice_labels_match_the_calculation():
    from backend.validation import option_label

    courses = [Table(**t) for t in read_schema(
        "CREATE TABLE campus.grades(student_id int, graded_at date)"
    )]
    count = check_expression("COUNT(campus.grades.student_id)", courses)
    assert option_label(count, "Enrollment") == "Rows with a non-null student_id"
    distinct = check_expression("COUNT(DISTINCT grades.student_id)", courses)
    assert option_label(distinct, "Class size") == "Distinct student_id values"
    period = check_expression("grades.graded_at >= CURRENT_DATE - INTERVAL '6 months'", courses)
    assert option_label(period, "Semester") == "Last 6 months by graded_at"
