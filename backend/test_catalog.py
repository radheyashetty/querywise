import pytest

from backend.catalog import Table, describe
from backend.schema_reader import read_schema


def test_exported_relationships_without_literals():
    tables = read_schema("""
        CREATE TABLE school.courses (id bigint PRIMARY KEY);
        CREATE TABLE school.students (
            course_id bigint, note text DEFAULT 'private', CHECK (note <> 'secret')
        );
        ALTER TABLE ONLY school.students ADD CONSTRAINT course_fk
            FOREIGN KEY (course_id) REFERENCES school.courses(id);
    """)
    data = describe([Table(**table) for table in tables])
    assert data[1]["table"] == "school.students"
    assert "REFERENCES school.courses" in data[1]["keys"][0]
    assert "private" not in str(data)
    assert "secret" not in str(data)


def test_ignore_no_schema_changes_silently():
    with pytest.raises(ValueError):
        read_schema("CREATE TABLE a(id int); ALTER TABLE a DROP COLUMN id")
