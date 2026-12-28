CREATE TABLE courses (
    id integer PRIMARY KEY,
    title text NOT NULL
);

CREATE TABLE grades (
    course_id integer NOT NULL REFERENCES courses(id),
    student_id integer NOT NULL,
    score numeric(5,2) NOT NULL CHECK (score BETWEEN 0 AND 100),
    graded_at date NOT NULL
);
