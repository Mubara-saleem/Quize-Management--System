import streamlit as st
import sqlite3, pandas as pd, random, io, zipfile, hashlib
from datetime import date, datetime
from pathlib import Path

DB_PATH = Path(__file__).with_name("caspam_quiz.db")

st.set_page_config(page_title="CASPAM Smart Quiz Management", page_icon="🎓", layout="wide")

def db():
    con = sqlite3.connect(DB_PATH, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS students(
          id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, roll_no TEXT UNIQUE NOT NULL,
          reg_no TEXT, semester TEXT, program TEXT, email TEXT);
        CREATE TABLE IF NOT EXISTS courses(
          id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT UNIQUE NOT NULL, title TEXT NOT NULL,
          semester TEXT, instructor TEXT);
        CREATE TABLE IF NOT EXISTS topics(
          id INTEGER PRIMARY KEY AUTOINCREMENT, course_id INTEGER NOT NULL, chapter TEXT, topic TEXT,
          FOREIGN KEY(course_id) REFERENCES courses(id));
        CREATE TABLE IF NOT EXISTS questions(
          id INTEGER PRIMARY KEY AUTOINCREMENT, course_id INTEGER NOT NULL, topic_id INTEGER,
          qtype TEXT NOT NULL, question TEXT NOT NULL, option_a TEXT, option_b TEXT, option_c TEXT,
          option_d TEXT, answer TEXT, marks REAL NOT NULL, difficulty TEXT NOT NULL,
          FOREIGN KEY(course_id) REFERENCES courses(id));
        CREATE TABLE IF NOT EXISTS quizzes(
          id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, course_id INTEGER NOT NULL,
          quiz_date TEXT, duration INTEGER, total_marks REAL, passing_marks REAL, question_count INTEGER,
          paper_mode TEXT, syllabus_topics TEXT, created_at TEXT);
        CREATE TABLE IF NOT EXISTS papers(
          id INTEGER PRIMARY KEY AUTOINCREMENT, quiz_id INTEGER NOT NULL, student_id INTEGER NOT NULL,
          paper_code TEXT UNIQUE NOT NULL, question_ids TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS results(
          id INTEGER PRIMARY KEY AUTOINCREMENT, quiz_id INTEGER NOT NULL, student_id INTEGER NOT NULL,
          total_marks REAL NOT NULL, obtained_marks REAL NOT NULL, grade TEXT, status TEXT,
          UNIQUE(quiz_id, student_id));
        """)
init_db()

def read_df(sql, params=()):
    with db() as c:
        return pd.read_sql_query(sql, c, params=params)

def execute(sql, params=()):
    with db() as c:
        cur = c.execute(sql, params)
        c.commit()
        return cur.lastrowid

def options_df(df, label_col):
    return {str(row[label_col]): int(row["id"]) for _, row in df.iterrows()}

def course_label(course_id):
    df = read_df("SELECT code,title FROM courses WHERE id=?", (course_id,))
    return f"{df.iloc[0]['code']} — {df.iloc[0]['title']}" if len(df) else "Unknown course"

def grade_for(pct):
    if pct >= 80: return "A"
    if pct >= 70: return "B"
    if pct >= 60: return "C"
    if pct >= 50: return "D"
    return "F"

def make_pdf_bytes(quiz, student, questions, paper_code):
    # ReportLab is included in requirements.txt
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib import colors
    from reportlab.lib.units import mm
    buff = io.BytesIO()
    doc = SimpleDocTemplate(buff, pagesize=A4, rightMargin=18*mm, leftMargin=18*mm, topMargin=15*mm, bottomMargin=15*mm)
    styles = getSampleStyleSheet()
    story = [Paragraph("<b>DEPARTMENT CASPAM</b>", styles["Title"]),
             Paragraph("<b>SMART QUIZ MANAGEMENT SYSTEM</b>", styles["Heading2"]),
             Spacer(1, 8)]
    info = [
        ["Quiz", quiz["title"], "Paper ID", paper_code],
        ["Course", quiz["course"], "Date", quiz["quiz_date"]],
        ["Student", student["name"], "Roll No.", student["roll_no"]],
        ["Semester", student["semester"] or "-", "Duration", f'{quiz["duration"]} minutes'],
        ["Total Marks", str(quiz["total_marks"]), "Passing Marks", str(quiz["passing_marks"])]
    ]
    t = Table(info, colWidths=[24*mm, 55*mm, 24*mm, 55*mm])
    t.setStyle(TableStyle([("GRID",(0,0),(-1,-1),0.5,colors.grey),("BACKGROUND",(0,0),(0,-1),colors.whitesmoke),
                           ("BACKGROUND",(2,0),(2,-1),colors.whitesmoke),("VALIGN",(0,0),(-1,-1),"MIDDLE"),
                           ("FONTSIZE",(0,0),(-1,-1),8),("PADDING",(0,0),(-1,-1),6)]))
    story += [t, Spacer(1, 14), Paragraph("<b>Instructions:</b> Attempt all questions. Write your answers clearly.", styles["Normal"]), Spacer(1, 8)]
    for i, q in enumerate(questions, 1):
        story.append(Paragraph(f"<b>Q{i}. {q['question']}</b> &nbsp; ({q['marks']} marks)", styles["Normal"]))
        if q["qtype"] == "MCQ":
            for letter, key in zip(["A","B","C","D"],["option_a","option_b","option_c","option_d"]):
                if q[key]:
                    story.append(Paragraph(f"{letter}. {q[key]}", styles["Normal"]))
        elif q["qtype"] == "True/False":
            story.append(Paragraph("☐ True &nbsp;&nbsp;&nbsp; ☐ False", styles["Normal"]))
        else:
            for _ in range(3 if q["qtype"] == "Short" else 6):
                story.append(Paragraph("________________________________________________________________________________", styles["Normal"]))
        story.append(Spacer(1, 9))
    doc.build(story)
    return buff.getvalue()

st.markdown("""
<style>
.block-container {padding-top: 1.4rem;}
[data-testid="stMetric"] {background:#f2f6fc;padding:14px;border-radius:12px;border:1px solid #e3ebf5;}
h1,h2,h3 {color:#142d4e;}
</style>
""", unsafe_allow_html=True)

st.sidebar.title("🎓 DEPARTMENT CASPAM")
st.sidebar.caption("Smart Quiz Management System")
page = st.sidebar.radio("NAVIGATION", ["Dashboard","Students","Courses & Syllabus","Question Bank","Generate Quiz Papers","Quiz Records & Marks","Reports"])
st.sidebar.divider()
st.sidebar.caption("Local SQLite database • Data stays on this computer")

if page == "Dashboard":
    st.title("CASPAM Dashboard")
    students = read_df("SELECT * FROM students")
    courses = read_df("SELECT * FROM courses")
    quizzes = read_df("SELECT * FROM quizzes")
    papers = read_df("SELECT * FROM papers")
    results = read_df("SELECT * FROM results")
    avg = round(results["obtained_marks"].div(results["total_marks"]).mean()*100,1) if len(results) else 0
    cols = st.columns(4)
    for col, label, val in zip(cols, ["Registered Students","Courses","Quizzes Conducted","Papers Generated"],
                               [len(students),len(courses),len(quizzes),len(papers)]):
        col.metric(label, val)
    cols = st.columns(3)
    cols[0].metric("Average Result", f"{avg}%")
    cols[1].metric("Results Entered", len(results))
    cols[2].metric("Question Bank", len(read_df("SELECT * FROM questions")))
    st.subheader("Recent Quiz Records")
    recent = read_df("""SELECT q.id,q.title,c.code,q.quiz_date,q.total_marks,
                        (SELECT COUNT(*) FROM papers p WHERE p.quiz_id=q.id) papers
                        FROM quizzes q JOIN courses c ON c.id=q.course_id ORDER BY q.id DESC LIMIT 10""")
    st.dataframe(recent, use_container_width=True, hide_index=True)
    if len(results):
        st.subheader("Student performance distribution")
        st.bar_chart(results.assign(percentage=results.obtained_marks/results.total_marks*100)[["percentage"]])

elif page == "Students":
    st.title("Student Management")
    with st.expander("➕ Add a student", expanded=True):
        with st.form("add_student"):
            a,b,c = st.columns(3)
            name=a.text_input("Student name*")
            roll=b.text_input("Roll number*")
            reg=c.text_input("Registration number")
            d,e,f=st.columns(3)
            sem=d.text_input("Semester")
            program=e.text_input("Program / Class")
            email=f.text_input("Email (optional)")
            submitted=st.form_submit_button("Save student")
            if submitted:
                if not name.strip() or not roll.strip(): st.error("Student name and roll number are required.")
                else:
                    try:
                        execute("INSERT INTO students(name,roll_no,reg_no,semester,program,email) VALUES(?,?,?,?,?,?)",
                                (name.strip(),roll.strip(),reg.strip(),sem.strip(),program.strip(),email.strip()))
                        st.success("Student added.")
                    except sqlite3.IntegrityError: st.error("That roll number already exists.")
    st.subheader("Import students from CSV")
    file=st.file_uploader("CSV with columns: name, roll_no, reg_no, semester, program, email",type=["csv"],key="students_csv")
    if file and st.button("Import CSV"):
        df=pd.read_csv(file).fillna("")
        required={"name","roll_no"}
        if not required.issubset(df.columns): st.error("CSV must include name and roll_no columns.")
        else:
            count=0
            for _,r in df.iterrows():
                try:
                    execute("INSERT INTO students(name,roll_no,reg_no,semester,program,email) VALUES(?,?,?,?,?,?)",
                            (str(r.get("name","")),str(r.get("roll_no","")),str(r.get("reg_no","")),str(r.get("semester","")),str(r.get("program","")),str(r.get("email",""))))
                    count+=1
                except sqlite3.IntegrityError: pass
            st.success(f"Imported {count} students. Duplicate roll numbers were skipped.")
    df=read_df("SELECT * FROM students ORDER BY roll_no")
    st.subheader(f"Registered Students ({len(df)})")
    search=st.text_input("Search by name or roll number")
    if search: df=df[df.name.str.contains(search,case=False,na=False)|df.roll_no.str.contains(search,case=False,na=False)]
    st.dataframe(df, use_container_width=True, hide_index=True)
    if len(df):
        st.download_button("Download student list CSV",df.to_csv(index=False).encode(), "caspam_students.csv","text/csv")
        with st.expander("Edit or delete a student"):
            ids=read_df("SELECT id,name,roll_no FROM students")
            choice=st.selectbox("Select student",ids.id,index=0,format_func=lambda x: f"{ids[ids.id==x].iloc[0]['roll_no']} — {ids[ids.id==x].iloc[0]['name']}")
            row=read_df("SELECT * FROM students WHERE id=?",(choice,)).iloc[0]
            with st.form("edit_student"):
                n=st.text_input("Name",row["name"]); r=st.text_input("Roll number",row["roll_no"])
                rg=st.text_input("Registration number",row["reg_no"] or "")
                sm=st.text_input("Semester",row["semester"] or "")
                pr=st.text_input("Program",row["program"] or "")
                em=st.text_input("Email",row["email"] or "")
                x,y=st.columns(2)
                save=x.form_submit_button("Update")
                delete=y.form_submit_button("Delete")
                if save:
                    try:
                        execute("UPDATE students SET name=?,roll_no=?,reg_no=?,semester=?,program=?,email=? WHERE id=?",(n,r,rg,sm,pr,em,choice))
                        st.success("Student updated.")
                    except sqlite3.IntegrityError: st.error("Roll number already in use.")
                if delete:
                    execute("DELETE FROM students WHERE id=?",(choice,))
                    st.warning("Student deleted.")

elif page == "Courses & Syllabus":
    st.title("Courses & Syllabus")
    with st.expander("Add course",expanded=True):
        with st.form("course"):
            a,b=st.columns(2); code=a.text_input("Course code*"); title=b.text_input("Course title*")
            c,d=st.columns(2); sem=c.text_input("Semester"); instructor=d.text_input("Instructor")
            if st.form_submit_button("Save course"):
                if code and title:
                    try: execute("INSERT INTO courses(code,title,semester,instructor) VALUES(?,?,?,?)",(code,title,sem,instructor)); st.success("Course saved.")
                    except sqlite3.IntegrityError: st.error("Course code already exists.")
                else: st.error("Course code and title are required.")
    courses=read_df("SELECT * FROM courses")
    st.subheader("Course list")
    st.dataframe(courses,use_container_width=True,hide_index=True)
    if len(courses):
        cid=st.selectbox("Choose course for syllabus",courses.id,format_func=lambda x: f"{courses[courses.id==x].iloc[0]['code']} — {courses[courses.id==x].iloc[0]['title']}")
        with st.form("topic"):
            ch=st.text_input("Chapter number / name"); topic=st.text_input("Topic")
            if st.form_submit_button("Add syllabus topic"):
                if topic: execute("INSERT INTO topics(course_id,chapter,topic) VALUES(?,?,?)",(int(cid),ch,topic)); st.success("Topic added.")
        topics=read_df("SELECT * FROM topics WHERE course_id=?",(int(cid),))
        st.dataframe(topics,use_container_width=True,hide_index=True)
        if len(topics):
            tid=st.selectbox("Delete topic",topics.id,format_func=lambda x: topics[topics.id==x].iloc[0]["topic"])
            if st.button("Delete selected topic"): execute("DELETE FROM topics WHERE id=?",(int(tid),)); st.success("Topic deleted.")

elif page == "Question Bank":
    st.title("Question Bank")
    courses=read_df("SELECT * FROM courses")
    if not len(courses): st.info("Add a course first."); st.stop()
    cid=st.selectbox("Course",courses.id,format_func=lambda x:f"{courses[courses.id==x].iloc[0]['code']} — {courses[courses.id==x].iloc[0]['title']}")
    topics=read_df("SELECT * FROM topics WHERE course_id=?",(int(cid),))
    with st.form("question"):
        qtype=st.selectbox("Question type",["MCQ","Short","Long","True/False"])
        question=st.text_area("Question text*")
        if qtype=="MCQ":
            a,b=st.columns(2); oa=a.text_input("Option A"); ob=b.text_input("Option B")
            c,d=st.columns(2); oc=c.text_input("Option C"); od=d.text_input("Option D")
            answer=st.selectbox("Correct option",["A","B","C","D"])
        elif qtype=="True/False": oa=ob=oc=od=""; answer=st.selectbox("Correct answer",["True","False"])
        else: oa=ob=oc=od=""; answer=""
        t=st.selectbox("Syllabus topic", [0]+topics.id.tolist(),format_func=lambda x:"Not specified" if x==0 else topics[topics.id==x].iloc[0]["topic"])
        x,y=st.columns(2); marks=x.number_input("Marks",min_value=0.5,value=2.0,step=0.5); diff=y.selectbox("Difficulty",["Easy","Medium","Hard"])
        if st.form_submit_button("Add question"):
            if not question.strip(): st.error("Question text is required.")
            elif qtype=="MCQ" and not all([oa,ob,oc,od]): st.error("Enter all four MCQ options.")
            else:
                execute("""INSERT INTO questions(course_id,topic_id,qtype,question,option_a,option_b,option_c,option_d,answer,marks,difficulty)
                VALUES(?,?,?,?,?,?,?,?,?,?,?)""",(int(cid),int(t) if t else None,qtype,question,oa,ob,oc,od,answer,float(marks),diff))
                st.success("Question added.")
    qs=read_df("SELECT q.*,t.topic FROM questions q LEFT JOIN topics t ON t.id=q.topic_id WHERE q.course_id=? ORDER BY q.id DESC",(int(cid),))
    st.subheader(f"Saved Questions ({len(qs)})")
    st.dataframe(qs,use_container_width=True,hide_index=True)
    if len(qs): st.download_button("Export question bank CSV",qs.to_csv(index=False).encode(),"caspam_question_bank.csv","text/csv")

elif page == "Generate Quiz Papers":
    st.title("Automated Quiz Paper Generator")
    courses=read_df("SELECT * FROM courses")
    students=read_df("SELECT * FROM students")
    if not len(courses) or not len(students): st.warning("Add at least one course and one student before generating papers."); st.stop()
    cid=st.selectbox("Course",courses.id,format_func=lambda x:f"{courses[courses.id==x].iloc[0]['code']} — {courses[courses.id==x].iloc[0]['title']}")
    topics=read_df("SELECT * FROM topics WHERE course_id=?",(int(cid),))
    topic_ids=st.multiselect("Syllabus topics (leave empty to use all course questions)",topics.id.tolist(),format_func=lambda x:topics[topics.id==x].iloc[0]["topic"])
    with st.form("quiz_create"):
        title=st.text_input("Quiz title",f"Quiz {date.today().isoformat()}")
        a,b,c=st.columns(3)
        qdate=a.date_input("Quiz date",date.today()); duration=b.number_input("Duration (minutes)",min_value=5,value=30); total=c.number_input("Total marks",min_value=1.0,value=20.0)
        d,e=st.columns(2); passing=d.number_input("Passing marks",min_value=0.0,max_value=float(total),value=min(10.0,float(total))); count=e.number_input("Questions per paper",min_value=1,value=10)
        mode=st.radio("Paper generation mode",["Individual randomized papers","Same paper for everyone"],horizontal=True)
        diff=st.multiselect("Difficulty distribution allowed",["Easy","Medium","Hard"],default=["Easy","Medium","Hard"])
        submitted=st.form_submit_button("Generate quiz and papers")
    if submitted:
        if not diff: st.error("Select at least one difficulty level.")
        else:
            params=[int(cid)]
            sql="SELECT * FROM questions WHERE course_id=?"
            if topic_ids: sql+=f" AND topic_id IN ({','.join(['?']*len(topic_ids))})"; params+=topic_ids
            sql+=f" AND difficulty IN ({','.join(['?']*len(diff))})"; params+=diff
            pool=read_df(sql,tuple(params))
            if len(pool)<int(count): st.error(f"Not enough eligible questions. Need {int(count)}, but only {len(pool)} are available.")
            else:
                # Require the selected questions to add up to the configured total marks.
                quiz_id=execute("INSERT INTO quizzes(title,course_id,quiz_date,duration,total_marks,passing_marks,question_count,paper_mode,syllabus_topics,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (title,int(cid),str(qdate),int(duration),float(total),float(passing),int(count),mode,",".join(map(str,topic_ids)),datetime.now().isoformat(timespec="seconds")))
                made=0; warnings=[]
                students_for_papers=students.to_dict("records")
                common=None
                if mode=="Same paper for everyone":
                    common=pool.sample(n=int(count),replace=False,random_state=random.randint(1,999999)).to_dict("records")
                for stu in students_for_papers:
                    selected=common if common is not None else pool.sample(n=int(count),replace=False).to_dict("records")
                    marks=sum(float(q["marks"]) for q in selected)
                    if round(marks,2)!=round(float(total),2):
                        warnings.append(f"{stu['roll_no']}: selected questions total {marks:g}, not {total:g}")
                        continue
                    paper_code="CAS-"+hashlib.sha1(f"{quiz_id}-{stu['id']}-{random.random()}".encode()).hexdigest()[:8].upper()
                    execute("INSERT INTO papers(quiz_id,student_id,paper_code,question_ids) VALUES(?,?,?,?)",
                            (quiz_id,int(stu["id"]),paper_code,",".join(str(q["id"]) for q in selected)))
                    made+=1
                if made:
                    st.success(f"Quiz created. Generated {made} of {len(students_for_papers)} student papers.")
                if warnings:
                    st.warning("Some papers were not generated because the selected questions did not add up to the quiz total. Adjust question marks or question count. First examples: "+ "; ".join(warnings[:5]))
                if made<len(students_for_papers):
                    st.info("For reliable generation, create question sets whose marks sum exactly to the quiz total for the selected question count.")
    st.caption("The generator checks each student's paper mark total. It will not silently issue a paper with incorrect total marks.")

    # Download papers for selected existing quiz
    quizzes=read_df("SELECT q.*,c.code,c.title course FROM quizzes q JOIN courses c ON c.id=q.course_id ORDER BY q.id DESC")
    if len(quizzes):
        st.subheader("Download generated papers")
        qid=st.selectbox("Select quiz",quizzes.id,format_func=lambda x:quizzes[quizzes.id==x].iloc[0]["title"])
        qrow=quizzes[quizzes.id==qid].iloc[0].to_dict()
        ps=read_df("""SELECT p.*,s.name,s.roll_no,s.semester FROM papers p JOIN students s ON s.id=p.student_id WHERE p.quiz_id=? ORDER BY s.roll_no""",(int(qid),))
        st.write(f"Generated papers: **{len(ps)}**")
        if len(ps):
            zbuf=io.BytesIO()
            with zipfile.ZipFile(zbuf,"w",zipfile.ZIP_DEFLATED) as zf:
                for _,p in ps.iterrows():
                    ids=[int(x) for x in p.question_ids.split(",") if x]
                    qs=read_df(f"SELECT * FROM questions WHERE id IN ({','.join(['?']*len(ids))})",tuple(ids)) if ids else pd.DataFrame()
                    if len(qs):
                        qs["order"]=qs.id.map({qid:i for i,qid in enumerate(ids)})
                        qs=qs.sort_values("order")
                    pdf=make_pdf_bytes(qrow,p.to_dict(),qs.to_dict("records"),p.paper_code)
                    zf.writestr(f"{p.roll_no}_{p.paper_code}.pdf",pdf)
            st.download_button("⬇ Download all papers (ZIP)",zbuf.getvalue(),f"CASPAM_Quiz_{qid}_Papers.zip","application/zip")
            selected_paper=st.selectbox("Individual paper",ps.id,format_func=lambda x:ps[ps.id==x].iloc[0]["roll_no"]+" — "+ps[ps.id==x].iloc[0]["name"])
            p=ps[ps.id==selected_paper].iloc[0]
            ids=[int(x) for x in p.question_ids.split(",") if x]
            qs=read_df(f"SELECT * FROM questions WHERE id IN ({','.join(['?']*len(ids))})",tuple(ids))
            qs["order"]=qs.id.map({qid:i for i,qid in enumerate(ids)}); qs=qs.sort_values("order")
            pdf=make_pdf_bytes(qrow,p.to_dict(),qs.to_dict("records"),p.paper_code)
            st.download_button("Download selected student PDF",pdf,f"{p.roll_no}_{p.paper_code}.pdf","application/pdf")

elif page == "Quiz Records & Marks":
    st.title("Quiz Records & Marks Management")
    quizzes=read_df("SELECT q.*,c.code,c.title course FROM quizzes q JOIN courses c ON c.id=q.course_id ORDER BY q.id DESC")
    if not len(quizzes): st.info("No quizzes created yet."); st.stop()
    qid=st.selectbox("Select quiz",quizzes.id,format_func=lambda x:f"{quizzes[quizzes.id==x].iloc[0]['title']} — {quizzes[quizzes.id==x].iloc[0]['course']}")
    q=quizzes[quizzes.id==qid].iloc[0]
    st.write(f"**Course:** {q['course']}  | **Date:** {q['quiz_date']}  | **Total marks:** {q['total_marks']}")
    paper_count=read_df("SELECT COUNT(*) n FROM papers WHERE quiz_id=?",(int(qid),)).iloc[0]["n"]
    st.metric("Papers generated",int(paper_count))
    with st.form("marks_entry"):
        st.subheader("Enter or update student marks")
        enrolled=read_df("SELECT s.* FROM students s JOIN papers p ON p.student_id=s.id WHERE p.quiz_id=? ORDER BY s.roll_no",(int(qid),))
        if not len(enrolled): st.info("No generated papers for this quiz.")
        else:
            sid=st.selectbox("Student",enrolled.id,format_func=lambda x:f"{enrolled[enrolled.id==x].iloc[0]['roll_no']} — {enrolled[enrolled.id==x].iloc[0]['name']}")
            existing=read_df("SELECT * FROM results WHERE quiz_id=? AND student_id=?",(int(qid),int(sid)))
            default=float(existing.iloc[0]["obtained_marks"]) if len(existing) else 0.0
            obtained=st.number_input("Obtained marks",min_value=0.0,max_value=float(q.total_marks),value=min(default,float(q.total_marks)),step=0.5)
            save=st.form_submit_button("Save marks")
            if save:
                pct=(obtained/float(q.total_marks)*100) if q.total_marks else 0
                status="Pass" if obtained>=float(q.passing_marks) else "Fail"
                grade=grade_for(pct)
                execute("""INSERT INTO results(quiz_id,student_id,total_marks,obtained_marks,grade,status) VALUES(?,?,?,?,?,?)
                ON CONFLICT(quiz_id,student_id) DO UPDATE SET total_marks=excluded.total_marks,obtained_marks=excluded.obtained_marks,grade=excluded.grade,status=excluded.status""",
                (int(qid),int(sid),float(q.total_marks),float(obtained),grade,status))
                st.success("Marks saved.")
    records=read_df("""SELECT s.roll_no,s.name,r.total_marks,r.obtained_marks,
        ROUND(100.0*r.obtained_marks/r.total_marks,1) percentage,r.grade,r.status
        FROM results r JOIN students s ON s.id=r.student_id WHERE r.quiz_id=? ORDER BY s.roll_no""",(int(qid),))
    st.subheader("Student-wise quiz results")
    st.dataframe(records,use_container_width=True,hide_index=True)
    if len(records):
        st.download_button("Download results CSV",records.to_csv(index=False).encode(),f"quiz_{qid}_results.csv","text/csv")
        st.metric("Class average",f"{records.percentage.mean():.1f}%")
    st.subheader("Quiz syllabus")
    topic_ids=[int(x) for x in str(q.syllabus_topics or "").split(",") if x]
    if topic_ids:
        topics=read_df(f"SELECT chapter,topic FROM topics WHERE id IN ({','.join(['?']*len(topic_ids))})",tuple(topic_ids))
        st.dataframe(topics,use_container_width=True,hide_index=True)
    else: st.write("All course topics / no specific topics selected.")

elif page == "Reports":
    st.title("Reports & Exports")
    students=read_df("SELECT * FROM students")
    courses=read_df("SELECT * FROM courses")
    quizzes=read_df("SELECT q.title,c.code,q.quiz_date,q.total_marks FROM quizzes q JOIN courses c ON c.id=q.course_id")
    results=read_df("""SELECT q.title quiz,s.roll_no,s.name,r.total_marks,r.obtained_marks,
        ROUND(100.0*r.obtained_marks/r.total_marks,1) percentage,r.grade,r.status
        FROM results r JOIN students s ON s.id=r.student_id JOIN quizzes q ON q.id=r.quiz_id""")
    st.subheader("Overall academic records")
    a,b,c=st.columns(3); a.metric("Students",len(students)); b.metric("Courses",len(courses)); c.metric("Quizzes",len(quizzes))
    st.subheader("All quiz results")
    st.dataframe(results,use_container_width=True,hide_index=True)
    if len(results):
        st.download_button("Download all results (CSV)",results.to_csv(index=False).encode(),"CASPAM_All_Quiz_Results.csv","text/csv")
        st.download_button("Download all quiz records (CSV)",quizzes.to_csv(index=False).encode(),"CASPAM_Quiz_Records.csv","text/csv")
    st.subheader("Syllabus coverage by course")
    if len(courses):
        rows=[]
        for _,course in courses.iterrows():
            total=read_df("SELECT COUNT(*) n FROM topics WHERE course_id=?",(int(course.id),)).iloc[0]["n"]
            assessed=read_df("""SELECT COUNT(DISTINCT t.id) n FROM topics t JOIN questions q ON q.topic_id=t.id
                JOIN quizzes z ON z.course_id=q.course_id WHERE t.course_id=?""",(int(course.id),)).iloc[0]["n"]
            rows.append({"Course":course.title,"Topics":int(total),"Topics with quiz questions":int(assessed),
                         "Coverage":round(assessed/total*100,1) if total else 0})
        st.dataframe(pd.DataFrame(rows),use_container_width=True,hide_index=True)
