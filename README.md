# QuizPilot — Online Quiz Portal

A Flask + SQLite project built to match the Online Quiz Portal examination brief.

## Features
- Student and teacher login with session-based page protection.
- Account locks after three incorrect password attempts.
- Student quiz list with question count, total marks and Attempted status.
- One attempt per student per quiz (enforced by a database UNIQUE constraint).
- All questions are compulsory.
- Automatic scoring: +4 correct, -1 wrong, 0 unanswered; final score is never below 0.
- Grades: A >= 80%, B >= 60%, C >= 40%, otherwise Fail.
- Student attempt history and teacher-wide results dashboard.
- Separate Python backend and Jinja HTML templates.

## Demo login
- Student: `student` / `student123`
- Teacher: `teacher` / `teacher123`

The demo accounts are for local testing only. Change them before real deployment.

## Run in VS Code (Windows)
1. Install Python 3.10+ and VS Code.
2. Extract this ZIP and open the `online_quiz_portal` folder in VS Code.
3. Open Terminal → New Terminal.
4. Create a virtual environment:
   ```powershell
   py -m venv .venv
   ```
5. Activate it:
   ```powershell
   .venv\Scripts\Activate.ps1
   ```
   If PowerShell blocks activation, use Command Prompt and run:
   ```bat
   .venv\Scripts\activate.bat
   ```
6. Install Flask:
   ```powershell
   python -m pip install -r requirements.txt
   ```
7. Start the website:
   ```powershell
   python app.py
   ```
8. Open `http://127.0.0.1:5000` in Chrome.

The SQLite database and sample quizzes are created automatically the first time the app starts.

## Test the requirements
1. Sign in as `student` and complete a quiz.
2. Check that the result shows score, percentage and grade.
3. Return to the student dashboard: that quiz should say Attempted.
4. Try opening the same quiz URL again: it must refuse a second attempt.
5. Sign out and sign in as `teacher`; see all submitted results.
6. Try signing in with a wrong password three times to see account lockout.
7. Sign out and confirm protected pages return to the login screen.

## Scoring example
For 5 questions: 3 correct and 2 wrong = (3 × 4) - (2 × 1) = 10 marks.
Total marks = 5 × 4 = 20. Percentage = 10 / 20 × 100 = 50%, Grade C.

## GitHub upload
Create a new GitHub repository, then in the project terminal:
```bash
git init
git add .
git commit -m "Create Online Quiz Portal"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/YOUR-REPOSITORY.git
git push -u origin main
```
Replace the remote URL with your own repository URL. Do not upload `.env`, secrets or a real database containing private student records.

## Important
This is a college demonstration project using Flask's development server. Before public deployment, use a strong secret key from an environment variable, HTTPS, CSRF protection, rate limiting, secure password policy and a production WSGI server. The demo lockout is permanent until the user record is reset by an administrator.
