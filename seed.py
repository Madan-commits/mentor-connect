from datetime import datetime, timedelta
import pymysql
from werkzeug.security import generate_password_hash
from config import Config


def run_seed():
    conn = pymysql.connect(
        host=Config.DB_HOST,
        port=int(Config.DB_PORT),
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
        database=Config.DB_NAME,
        autocommit=True,
    )
    with conn.cursor() as cur:
        # 1. Skills
        skills = [
            ("Python", "Backend"),
            ("Flask", "Backend"),
            ("MySQL", "Database"),
            ("Java", "Backend"),
            ("Cloud Computing", "Cloud"),
            ("HTML/CSS", "Frontend"),
            ("JavaScript", "Frontend"),
            ("React", "Frontend"),
            ("Machine Learning", "AI/DS"),
            ("Data Science", "AI/DS"),
            ("UI/UX", "Design"),
        ]
        for name, cat in skills:
            cur.execute("INSERT IGNORE INTO skills (name, category) VALUES (%s, %s)", (name, cat))

        # 2. Admin + Professors (Mentors) + Active & Inactive Students
        now = datetime.now()
        demo_users = [
            ("Admin User", "admin@mentorconnect.edu", "admin123", "admin", 30, now),

            # Engineering College Professors (Mentors)
            ("Dr. Rajesh Kulkarni", "rajesh.kulkarni@mentorconnect.edu", "mentor123", "mentor", 28, now),
            ("Prof. Ananya Deshmukh", "ananya.deshmukh@mentorconnect.edu", "mentor123", "mentor", 25, now),
            ("Dr. Srinivas Rao", "srinivas.rao@mentorconnect.edu", "mentor123", "mentor", 22, now),
            ("Prof. Kavitha Nair", "kavitha.nair@mentorconnect.edu", "mentor123", "mentor", 19, now),

            # Active Engineering Students
            ("Aarav Sharma", "aarav.sharma@mentorconnect.edu", "student123", "student", 16, now),
            ("Diya Reddy", "diya.reddy@mentorconnect.edu", "student123", "student", 21, now),
            ("Rohan Joshi", "rohan.joshi@mentorconnect.edu", "student123", "student", 12, now),
            ("Sneha Patil", "sneha.patil@mentorconnect.edu", "student123", "student", 8, now),
            ("Vikram Gowda", "vikram.gowda@mentorconnect.edu", "student123", "student", 14, now),
            ("Meera Iyer", "meera.iyer@mentorconnect.edu", "student123", "student", 6, now),

            # Inactive Students (7+ days since last login — triggers Inactive Student Alert)
            ("Karthik Bhat", "karthik.bhat@mentorconnect.edu", "student123", "student", 0, now - timedelta(days=12)),
            ("Anjali Menon", "anjali.menon@mentorconnect.edu", "student123", "student", 0, now - timedelta(days=9)),
        ]
        for full_name, email, pw, role, streak, last_login in demo_users:
            cur.execute("SELECT id FROM users WHERE email = %s", (email,))
            if not cur.fetchone():
                cur.execute(
                    "INSERT INTO users (full_name, email, password_hash, role, streak_days, last_login) "
                    "VALUES (%s, %s, %s, %s, %s, %s)",
                    (full_name, email, generate_password_hash(pw), role, streak, last_login),
                )
            else:
                cur.execute(
                    "UPDATE users SET streak_days = %s, last_login = %s WHERE email = %s",
                    (streak, last_login, email),
                )

        def uid(email):
            cur.execute("SELECT id FROM users WHERE email = %s", (email,))
            return cur.fetchone()[0]

        def sid(name):
            cur.execute("SELECT id FROM skills WHERE name = %s", (name,))
            return cur.fetchone()[0]

        # Mentor IDs
        rajesh_id = uid("rajesh.kulkarni@mentorconnect.edu")
        ananya_id = uid("ananya.deshmukh@mentorconnect.edu")
        srinivas_id = uid("srinivas.rao@mentorconnect.edu")
        kavitha_id = uid("kavitha.nair@mentorconnect.edu")

        # Student IDs
        aarav_id = uid("aarav.sharma@mentorconnect.edu")
        diya_id = uid("diya.reddy@mentorconnect.edu")
        rohan_id = uid("rohan.joshi@mentorconnect.edu")
        sneha_id = uid("sneha.patil@mentorconnect.edu")
        vikram_id = uid("vikram.gowda@mentorconnect.edu")
        meera_id = uid("meera.iyer@mentorconnect.edu")
        karthik_id = uid("karthik.bhat@mentorconnect.edu")
        anjali_id = uid("anjali.menon@mentorconnect.edu")

        # 3. Mentor Profiles (Professors)
        mentors_data = [
            (rajesh_id, "Full Stack, Flask, MySQL, System Design", "Web Development, Databases, APIs", "Full Stack Engineer", 14, "Professor, Dept. of CSE"),
            (ananya_id, "Machine Learning, Python, Data Science", "AI, Deep Learning, Data Analytics", "ML Engineer", 10, "Associate Professor, AI & ML"),
            (srinivas_id, "Java, Cloud Computing, Microservices", "Cloud, Distributed Systems, DevOps", "Cloud Architect", 16, "Professor, Dept. of ISE"),
            (kavitha_id, "HTML/CSS, JavaScript, React, UI/UX", "Frontend, Web Design, Accessibility", "Frontend Developer", 8, "Assistant Professor, Dept. of CSE"),
        ]
        for mid, exp, intr, focus, yrs, title in mentors_data:
            cur.execute(
                "INSERT IGNORE INTO mentor_profiles "
                "(user_id, expertise_areas, interests, career_focus, years_experience, company_title) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (mid, exp, intr, focus, yrs, title),
            )

        # 4. Student Profiles
        students_data = [
            (aarav_id, "Web Development, APIs, Databases", "Intermediate", "Full Stack Engineer", 86),
            (diya_id, "AI, Machine Learning, Data Analytics", "Advanced", "ML Engineer", 91),
            (rohan_id, "Cloud, DevOps, Distributed Systems", "Intermediate", "Cloud Architect", 74),
            (sneha_id, "Web Design, Frontend, Accessibility", "Beginner", "Frontend Developer", 62),
            (vikram_id, "Web Development, Databases, Backend", "Intermediate", "Backend Engineer", 79),
            (meera_id, "AI, Data Analytics, Python", "Beginner", "Data Scientist", 54),
            # Inactive students (low progress)
            (karthik_id, "Web Development, Databases, APIs", "Beginner", "Full Stack Engineer", 18),
            (anjali_id, "AI, Data Analytics, Python", "Beginner", "ML Engineer", 22),
        ]
        for stid, intr, lvl, goal, pct in students_data:
            cur.execute(
                "INSERT IGNORE INTO student_profiles "
                "(user_id, interests, learning_level, career_goal, progress_percent) "
                "VALUES (%s, %s, %s, %s, %s)",
                (stid, intr, lvl, goal, pct),
            )

        # 5. Skills Mapping
        mentor_skills = {
            rajesh_id: ["Python", "Flask", "MySQL", "JavaScript"],
            ananya_id: ["Python", "Machine Learning", "Data Science"],
            srinivas_id: ["Java", "Cloud Computing", "MySQL"],
            kavitha_id: ["HTML/CSS", "JavaScript", "React", "UI/UX"],
        }
        for mid, sks in mentor_skills.items():
            for sk in sks:
                cur.execute("INSERT IGNORE INTO mentor_skills (mentor_id, skill_id) VALUES (%s, %s)", (mid, sid(sk)))

        student_skills = {
            aarav_id: ["Python", "Flask", "MySQL", "JavaScript"],
            diya_id: ["Python", "Machine Learning", "Data Science"],
            rohan_id: ["Java", "Cloud Computing"],
            sneha_id: ["HTML/CSS", "JavaScript", "React"],
            vikram_id: ["Python", "Flask", "MySQL"],
            meera_id: ["Python", "Data Science"],
            karthik_id: ["Python", "MySQL"],
            anjali_id: ["Python", "Machine Learning"],
        }
        for stid, sks in student_skills.items():
            for sk in sks:
                cur.execute("INSERT IGNORE INTO student_skills (student_id, skill_id) VALUES (%s, %s)", (stid, sid(sk)))

        # 6. Active Mentorship Connections
        connections = [
            (aarav_id, rajesh_id),
            (vikram_id, rajesh_id),
            (karthik_id, rajesh_id),   # Inactive under Dr. Rajesh Kulkarni
            (diya_id, ananya_id),
            (meera_id, ananya_id),
            (anjali_id, ananya_id),    # Inactive under Prof. Ananya Deshmukh
            (rohan_id, srinivas_id),
        ]
        for stid, mid in connections:
            cur.execute(
                "INSERT IGNORE INTO mentorship_connections (student_id, mentor_id, status) "
                "VALUES (%s, %s, 'Active')",
                (stid, mid),
            )

        # 7. Sample Pending Request (from Sneha to Prof. Kavitha)
        cur.execute("SELECT COUNT(*) FROM mentor_requests WHERE student_id = %s AND mentor_id = %s", (sneha_id, kavitha_id))
        if cur.fetchone()[0] == 0:
            cur.execute(
                "INSERT INTO mentor_requests (student_id, mentor_id, message, status) "
                "VALUES (%s, %s, 'Ma\\'am, I would love your guidance on my React frontend mini-project.', 'Pending')",
                (sneha_id, kavitha_id),
            )

        # 8. Sample Tasks (including overdue tasks for inactive students)
        cur.execute("SELECT COUNT(*) FROM tasks WHERE mentor_id = %s AND student_id = %s", (rajesh_id, aarav_id))
        if cur.fetchone()[0] == 0:
            cur.execute(
                "INSERT INTO tasks (mentor_id, student_id, title, description, deadline, status) "
                "VALUES (%s, %s, 'Build REST API with Flask & MySQL', 'Implement RBAC endpoints and push to GitHub.', '2026-12-28', 'Submitted')",
                (rajesh_id, aarav_id),
            )
            cur.execute(
                "INSERT INTO tasks (mentor_id, student_id, title, description, deadline, status) "
                "VALUES (%s, %s, 'Design Normalized ER Diagram', 'Submit schema.sql with foreign keys.', '2026-12-20', 'Completed')",
                (rajesh_id, aarav_id),
            )

        cur.execute("SELECT COUNT(*) FROM tasks WHERE mentor_id = %s AND student_id = %s", (ananya_id, diya_id))
        if cur.fetchone()[0] == 0:
            cur.execute(
                "INSERT INTO tasks (mentor_id, student_id, title, description, deadline, status) "
                "VALUES (%s, %s, 'Train Classification Model', 'Evaluate accuracy and submit Jupyter notebook link.', '2026-12-29', 'Completed')",
                (ananya_id, diya_id),
            )

        cur.execute("SELECT COUNT(*) FROM tasks WHERE student_id = %s", (karthik_id,))
        if cur.fetchone()[0] == 0:
            cur.execute(
                "INSERT INTO tasks (mentor_id, student_id, title, description, deadline, status) "
                "VALUES (%s, %s, 'Create Flask Login Module', 'Submit working auth routes.', %s, 'Overdue')",
                (rajesh_id, karthik_id, (now - timedelta(days=5)).strftime("%Y-%m-%d")),
            )

        cur.execute("SELECT COUNT(*) FROM tasks WHERE student_id = %s", (anjali_id,))
        if cur.fetchone()[0] == 0:
            cur.execute(
                "INSERT INTO tasks (mentor_id, student_id, title, description, deadline, status) "
                "VALUES (%s, %s, 'Data Preprocessing Notebook', 'Clean dataset and push to GitHub.', %s, 'Overdue')",
                (ananya_id, anjali_id, (now - timedelta(days=3)).strftime("%Y-%m-%d")),
            )

        # 9. Sample Proof of Work Submissions
        cur.execute("SELECT COUNT(*) FROM proof_of_work WHERE student_id = %s", (aarav_id,))
        if cur.fetchone()[0] == 0:
            cur.execute(
                "INSERT INTO proof_of_work (student_id, title, github_url, live_url, description, status) "
                "VALUES (%s, 'MentorConnect Flask Backend', 'https://github.com/aarav-sharma/mentorconnect-api', "
                "'https://mentorconnect-demo.onrender.com', 'Completed RBAC routes and MySQL connection pool.', 'Submitted')",
                (aarav_id,),
            )

        cur.execute("SELECT COUNT(*) FROM proof_of_work WHERE student_id = %s", (diya_id,))
        if cur.fetchone()[0] == 0:
            cur.execute(
                "INSERT INTO proof_of_work (student_id, title, github_url, live_url, description, status, mentor_feedback) "
                "VALUES (%s, 'Student Performance Predictor', 'https://github.com/diya-reddy/ml-predictor', "
                "'', 'Random Forest model achieving 92%% accuracy on test set.', 'Approved', 'Great feature engineering and clean code!')",
                (diya_id,),
            )

        print("Indian engineering college demo data (including inactive students) seeded successfully!")
    conn.close()


if __name__ == "__main__":
    run_seed()
