# Department CASPAM – Smart Quiz Management System

A Streamlit starter application for student management, course/syllabus tracking, question banks, randomized quiz paper generation, marks entry, and reports.

## Run on Windows

1. Install Python 3.10 or newer.
2. Extract this ZIP file.
3. Open Command Prompt in the extracted folder.
4. Run:

```bash
python -m venv .venv
.venv\\Scripts\\activate
pip install -r requirements.txt
streamlit run app.py
```

Your browser will open the app, usually at http://localhost:8501.

## Features
- SQLite database created automatically as `caspam_quiz.db`.
- Add/search/import students (CSV).
- Add courses and syllabus topics.
- Build a question bank with MCQ, short, long, and true/false questions.
- Generate one paper per registered student, or a common paper.
- Download individual PDFs or all generated papers as a ZIP.
- Enter marks and calculate percentage, grade, and pass/fail.
- Export student and result records to CSV.

## Important notes
- This is a local starter version. Data is stored in the SQLite file on the computer running Streamlit.
- Back up `caspam_quiz.db` regularly.
- For randomized papers, every paper is checked to ensure its selected questions add up exactly to the quiz total. If the question pool cannot satisfy that requirement, the affected paper is skipped and a warning is shown.
- Authentication, cloud hosting, institutional branding, and production deployment should be added before real department-wide use.
- Do not upload real student personal data to a public server without departmental approval and appropriate security controls.
