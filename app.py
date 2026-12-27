

import os
import json
import re
from datetime import datetime, timezone
from functools import wraps

from bson import ObjectId
from flask import (
    Flask, render_template, request,
    redirect, url_for, flash, session
)
from pymongo import MongoClient
from werkzeug.security import (
    generate_password_hash, check_password_hash
)
from werkzeug.utils import secure_filename
from dotenv import load_dotenv
from pypdf import PdfReader
from google import genai
from google.genai import types
# Load environment variables
load_dotenv()

# Flask application
app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY")

# MongoDB connection
client = MongoClient(
    os.getenv("MONGO_URI", "mongodb://localhost:27017/"),
    serverSelectionTimeoutMS=5000
)

db = client[os.getenv("MONGO_DB", "ai_career_coach")]

users = db.users
resumes = db.resumes
interviews = db.interviews

# Gemini connection
api_key = os.getenv("GEMINI_API_KEY")

ai = genai.Client(api_key=api_key) if api_key else None


# Check login
def login_required(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        if "user_id" not in session:
            flash("Please login first.", "warning")
            return redirect(url_for("login"))

        return function(*args, **kwargs)

    return wrapper


# Send prompt to AI
def ask_ai(prompt):

    if not ai:
        raise RuntimeError("Gemini API key missing in .env")

    response = ai.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=(
                "You are an expert career coach. "
                "Give honest and helpful feedback."
            ),
            temperature=0.4,
        ),
    )

    return response.text


# Convert AI response into JSON
def parse_ai_json(text):

    text = text.strip()

    text = re.sub(
        r"^```(?:json)?\s*|\s*```$",
        "",
        text,
        flags=re.MULTILINE
    )

    return json.loads(text)


# Home page
@app.route("/")
def index():

    return render_template("index.html")


# Register page
@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or len(password) < 8:

            flash(
                "Please enter valid details. Password minimum 8 characters.",
                "danger"
            )

        elif users.find_one({"email": email}):

            flash("Email already registered.", "danger")

        else:

            users.insert_one({
                "name": name,
                "email": email,
                "password": generate_password_hash(password),
                "created_at": datetime.now(timezone.utc)
            })

            flash("Registration successful. Please login.", "success")

            return redirect(url_for("login"))

    return render_template("register.html")


# Login page
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = users.find_one({"email": email})

        if user and check_password_hash(
            user["password"], password
        ):

            session.clear()
            session["user_id"] = str(user["_id"])
            session["name"] = user["name"]

            return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "danger")

    return render_template("login.html")


# Logout
@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("index"))


# Student dashboard
@app.route("/dashboard")
@login_required
def dashboard():

    uid = ObjectId(session["user_id"])

    resume_list = list(
        resumes.find({"user_id": uid})
        .sort("created_at", -1)
        .limit(5)
    )

    interview_list = list(
        interviews.find({"user_id": uid})
        .sort("created_at", -1)
        .limit(5)
    )

    return render_template(
        "dashboard.html",
        resumes=resume_list,
        interviews=interview_list
    )


# Resume analyzer
@app.route("/resume", methods=["GET", "POST"])
@login_required
def resume():

    if request.method == "POST":

        file = request.files.get("resume")

        job_description = request.form.get(
            "job_description", ""
        ).strip()

        if not file or not file.filename.lower().endswith(".pdf"):

            flash("Please upload a PDF resume.", "danger")
            return redirect(url_for("resume"))

        try:

            reader = PdfReader(file)

            resume_text = "\n".join(
                page.extract_text() or ""
                for page in reader.pages
            ).strip()

            if not resume_text:

                flash("Could not extract text from PDF.", "danger")
                return redirect(url_for("resume"))

            prompt = f"""
            Analyze this candidate resume.

            Job description:
            {job_description or "Not provided"}

            Resume:
            {resume_text[:12000]}

            Return ONLY valid JSON with these keys:

            {{
                "score": 80,
                "summary": "Resume summary",
                "skills": ["Python", "HTML"],
                "missing_skills": ["Docker"],
                "strengths": ["Good projects"],
                "improvements": ["Add experience"],
                "ats_tips": ["Use relevant keywords"],
                "job_match": 75
            }}

            Score must be between 0 and 100.
            Do not invent candidate information.
            """

            result = parse_ai_json(ask_ai(prompt))

            resumes.insert_one({

                "user_id": ObjectId(session["user_id"]),
                "filename": secure_filename(file.filename),
                "resume_text": resume_text[:12000],
                "job_description": job_description,
                "analysis": result,
                "created_at": datetime.now(timezone.utc)

            })

            return render_template(
                "resume_result.html",
                result=result,
                filename=secure_filename(file.filename)
            )

        except Exception as error:

            app.logger.exception("Resume analysis failed")
            flash(f"Resume analysis failed: {error}", "danger")

    return render_template("resume.html")


# Generate interview questions
@app.route("/interview", methods=["GET", "POST"])
@login_required
def interview():

    if request.method == "POST":

        role = request.form.get("role", "").strip()

        level = request.form.get("level", "Entry level")

        kind = request.form.get("kind", "Mixed")

        if not role:

            flash("Please enter job role.", "danger")
            return redirect(url_for("interview"))

        try:

            prompt = f"""
            Generate 5 interview questions for:

            Job Role: {role}
            Experience: {level}
            Question Type: {kind}

            Return ONLY JSON:

            {{
                "questions": [
                    {{
                        "question": "What is Python?",
                        "type": "Technical",
                        "hint": "Explain basics"
                    }}
                ]
            }}
            """

            data = parse_ai_json(ask_ai(prompt))

            questions = data["questions"][:5]

            if len(questions) != 5:
                raise ValueError("AI did not generate five questions.")

            result = interviews.insert_one({

                "user_id": ObjectId(session["user_id"]),
                "role": role,
                "level": level,
                "kind": kind,
                "questions": questions,
                "created_at": datetime.now(timezone.utc)

            })

            return redirect(
                url_for(
                    "take_interview",
                    interview_id=str(result.inserted_id)
                )
            )

        except Exception as error:

            app.logger.exception("Question generation failed")
            flash(f"Interview error: {error}", "danger")

    return render_template("interview.html")


# Answer questions and evaluate
@app.route("/interview/<interview_id>", methods=["GET", "POST"])
@login_required
def take_interview(interview_id):

    try:
        oid = ObjectId(interview_id)
    except Exception:
        flash("Invalid interview ID.", "danger")
        return redirect(url_for("interview"))

    doc = interviews.find_one({

        "_id": oid,
        "user_id": ObjectId(session["user_id"])

    })

    if not doc:

        flash("Interview not found.", "danger")
        return redirect(url_for("interview"))

    if request.method == "POST":

        answers = [
            request.form.get(f"answer_{i}", "").strip()
            for i in range(len(doc["questions"]))
        ]

        if not any(answers):

            flash("Please answer at least one question.", "warning")

            return redirect(
                url_for("take_interview", interview_id=interview_id)
            )

        try:

            qa = []

            for question, answer in zip(doc["questions"], answers):

                qa.append({
                    "question": question["question"],
                    "answer": answer
                })

            prompt = f"""
            Evaluate this mock interview.

            Job Role: {doc['role']}

            Questions and answers:
            {json.dumps(qa, ensure_ascii=False)}

            Return ONLY valid JSON:

            {{
                "score": 75,
                "overall_feedback": "Good performance",
                "strengths": ["Clear explanation"],
                "improvements": ["Add practical examples"],
                "answers": [
                    {{
                        "question": "Question text",
                        "score": 8,
                        "feedback": "Good answer"
                    }}
                ]
            }}

            Each answer score must be 0 to 10.
            Overall score must be 0 to 100.
            Be constructive and fair.
            """

            evaluation = parse_ai_json(ask_ai(prompt))

            interviews.update_one(

                {"_id": oid},

                {
                    "$set": {
                        "answers": answers,
                        "evaluation": evaluation,
                        "completed_at": datetime.now(timezone.utc)
                    }
                }

            )

            return render_template(
                "interview_result.html",
                evaluation=evaluation,
                role=doc["role"]
            )

        except Exception as error:

            app.logger.exception("Interview evaluation failed")
            flash(f"Evaluation failed: {error}", "danger")

    return render_template(
        "take_interview.html",
        interview=doc
    )

# Test route - Check Flask working

@app.route("/test")
def test():
    return """
    <html>
        <body>
            <h1 style="color: green;">
                Flask is Working!
            </h1>
        </body>
    </html>
    """

# Run Flask server
if __name__ == "__main__":

    app.run(
        debug=os.getenv("FLASK_DEBUG", "false").lower() == "true"
    )



