# AI Career Coach

AI-powered web app that analyses resumes and runs mock interviews.

Live demo: https://ai-career-coach-jinw.onrender.com

## Features

- User registration and login
- Resume upload (PDF) with AI analysis
- AI-generated mock interview questions and feedback
- Results saved per user

## Tech stack

- Python, Flask
- MongoDB Atlas
- Google Gemini API
- HTML/CSS/JavaScript
- Deployed on Render with gunicorn

## Run locally


git clone https://github.com/Abhii807/ai-career-coach.git
cd ai-career-coach
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env


Fill in .env:


FLASK_SECRET_KEY=
MONGO_URI=
MONGO_DB=
GEMINI_API_KEY=


Then run:

python app.py


Open http://127.0.0.1:5000

## Author

*Abhishek Kumar Gautam*
GitHub: [@Abhii807](https://github.com/Abhii807)
