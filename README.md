# MentorConnect — Student–Mentor Matching & Progress Tracking Platform

Complete runnable full-stack college mini-project using **HTML5, CSS3, JavaScript, Python Flask, MySQL, and Chart.js** with strict **Role-Based Access Control (RBAC)**.

## How to Run in VS Code
1. Open the extracted `MentorConnect` folder in VS Code.
2. Create and activate a virtual environment:
   ```bash
   python3 -m venv venv
   source venv/bin/activate   # macOS/Linux
   # venv\Scripts\activate    # Windows
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Copy `.env.example` to `.env` and fill in your MySQL password.
5. Import `schema.sql` into MySQL:
   ```bash
   mysql -u root -p < schema.sql
   ```
6. Seed demo accounts:
   ```bash
   python seed.py
   ```
7. Start the Flask server:
   ```bash
   python app.py
   ```
8. Open `http://127.0.0.1:5000` in your browser.

## Demo Login Credentials
- **Admin:** `admin@mentorconnect.edu` / `admin123`
- **Mentor:** `mentor@mentorconnect.edu` / `mentor123`
- **Student:** `student@mentorconnect.edu` / `student123`
