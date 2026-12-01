from pydantic import BaseModel, Field
from fastapi import FastAPI, HTTPException, status
import sqlite3
from fastapi.responses import FileResponse
from pathlib import Path

app = FastAPI(
    title="Talabalar boshqaruv API",
    description="Talabalar ro'yxati va o'zlashtirish ko'rsatkichlarini yuritish tizimi",
    version="1.0.0"
)

class Student(BaseModel):
    id: int
    name: str = Field(min_length=2)
    group: str = Field(min_length=2)
    grade: float = Field(ge=0, le=100)

class StudentUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2)
    group: str | None = Field(default=None, min_length=2)
    grade: float | None = Field(default=None, ge=0, le=100)

def get_db_connection():
    conn = sqlite3.connect("students.db")
    conn.row_factory = sqlite3.Row
    return conn


def create_table():
    conn = get_db_connection()
    

    conn.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            group_name TEXT NOT NULL,
            grade REAL NOT NULL
        )
    """)

    conn.commit()
    conn.close()


create_table()

@app.get("/dashboard")
def dashboard():
    return FileResponse(
        Path(__file__).parent / "dashboard.html"
    )

@app.get("/")
def home():
    return {
        "message": "Talabalar API tizimiga xush kelibsiz!"
    }



@app.get("/students")
def get_students():
    conn = get_db_connection()
    students = conn.execute("SELECT * FROM students").fetchall()
    conn.close()

    return [dict(student) for student in students]

@app.get("/students/statistics")
def get_statistics():
    conn = get_db_connection()

    statistics = conn.execute("""
        SELECT
            COUNT(*) AS total_students,
            AVG(grade) AS average_grade,
            MAX(grade) AS highest_grade,
            MIN(grade) AS lowest_grade,
            SUM(CASE WHEN grade >= 86 THEN 1 ELSE 0 END) AS excellent_students
        FROM students
    """).fetchone()

    conn.close()

    return {
        "total_students": statistics["total_students"],
        "average_grade": round(statistics["average_grade"], 2) if statistics["average_grade"] is not None else 0,
        "highest_grade": statistics["highest_grade"] if statistics["highest_grade"] is not None else 0,
        "lowest_grade": statistics["lowest_grade"] if statistics["lowest_grade"] is not None else 0,
        "excellent_students": statistics["excellent_students"]
    }

@app.get("/students/group/{group_name}")
def get_students_by_group(group_name: str):
    conn = get_db_connection()

    students = conn.execute(
        "SELECT * FROM students WHERE group_name = ?",
        (group_name,)
    ).fetchall()

    conn.close()

    if not students:
        raise HTTPException(
            status_code=404,
            detail="Bu guruhda talabalar topilmadi!"
        )

    return [dict(student) for student in students]

@app.get("/students/statistics/group/{group_name}")
def get_group_statistics(group_name: str):
    conn = get_db_connection()

    statistics = conn.execute("""
        SELECT
            COUNT(*) AS total_students,
            AVG(grade) AS average_grade,
            MAX(grade) AS highest_grade,
            MIN(grade) AS lowest_grade
        FROM students
        WHERE group_name = ?
    """, (group_name,)).fetchone()

    conn.close()

    if statistics["total_students"] == 0:
        raise HTTPException(
            status_code=404,
            detail="Bu guruhda talabalar topilmadi!"
        )

    return {
        "group": group_name,
        "total_students": statistics["total_students"],
        "average_grade": round(statistics["average_grade"], 2),
        "highest_grade": statistics["highest_grade"],
        "lowest_grade": statistics["lowest_grade"]
    }

@app.get("/students/sort")
def sort_students(order: str = "desc"):
    if order not in ["asc", "desc"]:
        raise HTTPException(
            status_code=400,
            detail="Saralash turi asc yoki desc bo'lishi kerak!"
        )

    conn = get_db_connection()

    students = conn.execute(
        f"SELECT * FROM students ORDER BY grade {order.upper()}"
    ).fetchall()

    conn.close()

    return [dict(student) for student in students]

@app.get("/students/search/{name}")
def search_student(name: str):
    conn = get_db_connection()

    students = conn.execute(
        "SELECT * FROM students WHERE name LIKE ?",
        (f"%{name}%",)
    ).fetchall()

    conn.close()

    if not students:
        raise HTTPException(
            status_code=404,
            detail="Bunday ismli talaba topilmadi!"
        )

    return [dict(student) for student in students]


@app.post("/students", status_code=status.HTTP_201_CREATED)
def add_student(student: Student):
    student.name = student.name.strip()
    student.group = student.group.strip()

    if len(student.name) < 2:
        raise HTTPException(
            status_code=422,
            detail="Ism kamida 2 ta belgidan iborat bo'lishi kerak!"
    )

    if len(student.group) < 2:
        raise HTTPException(
            status_code=422,
            detail="Guruh nomi kamida 2 ta belgidan iborat bo'lishi kerak!"
    )
    conn = get_db_connection()
    existing = conn.execute(
        "SELECT id FROM students WHERE id = ?",
        (student.id,)
    ).fetchone()

    if existing:
        conn.close()
        raise HTTPException(
            status_code=409,
            detail="Bu ID raqamli talaba allaqachon mavjud!"
        )

    conn.execute(
        "INSERT INTO students (id, name, group_name, grade) VALUES (?, ?, ?, ?)",
        (
            student.id,
            student.name,
            student.group,
            student.grade
        )
    )

    conn.commit()
    conn.close()

    return {
        "message": "Talaba muvaffaqiyatli qo'shildi!",
        "student": student.model_dump()
    }


@app.get("/students/{student_id}")
def get_student(student_id: int):
    conn = get_db_connection()

    student = conn.execute(
        "SELECT * FROM students WHERE id = ?",
        (student_id,)
    ).fetchone()

    conn.close()

    if student is None:
        raise HTTPException(
        status_code=404,
        detail="Talaba topilmadi!"
    )

    return dict(student)


@app.put("/students/{student_id}")
def update_student(student_id: int, updated_data: StudentUpdate):
    conn = get_db_connection()

    student = conn.execute(
        "SELECT * FROM students WHERE id = ?",
        (student_id,)
    ).fetchone()

    if student is None:
        conn.close()
        raise HTTPException(status_code=404, detail="Talaba topilmadi!")

    data = updated_data.model_dump(exclude_unset=True)

    name = data.get("name", student["name"])
    group_name = data.get("group", student["group_name"])
    grade = data.get("grade", student["grade"])


    if not isinstance(name, str) or len(name.strip()) < 2:
        conn.close()
        raise HTTPException(status_code=422, detail="Ism kamida 2 ta belgidan iborat bo'lishi kerak!")

    if not isinstance(group_name, str) or len(group_name.strip()) < 2:
        conn.close()
        raise HTTPException(status_code=422, detail="Guruh nomi kamida 2 ta belgidan iborat bo'lishi kerak!")
    
    if not isinstance(grade, (int, float)) or isinstance(grade, bool) or not 0 <= grade <= 100:
        conn.close()
        raise HTTPException(
            status_code=422,
            detail="Baho 0 dan 100 gacha bo'lishi kerak!"
        )

    name = name.strip()
    group_name = group_name.strip()

    conn.execute(
        "UPDATE students SET name = ?, group_name = ?, grade = ? WHERE id = ?",
        (name, group_name, grade, student_id)
    )

    conn.commit()
    conn.close()

    return {
        "message": "Talaba ma'lumotlari yangilandi!",
        "student": {
            "id": student_id,
            "name": name,
            "group": group_name,
            "grade": grade
        }
    }
@app.delete("/students/{student_id}")
def delete_student(student_id: int):
    conn = get_db_connection()

    student = conn.execute(
        "SELECT * FROM students WHERE id = ?",
        (student_id,)
    ).fetchone()

    if student is None:
        conn.close()
        raise HTTPException(status_code=404, detail="Talaba topilmadi!")

    conn.execute(
        "DELETE FROM students WHERE id = ?",
        (student_id,)
    )

    conn.commit()
    conn.close()

    return {
        "message": "Talaba muvaffaqiyatli o'chirildi!"
    }