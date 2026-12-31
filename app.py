# import os
# import csv
# import io
# import sqlite3
# import tempfile
# import urllib.parse

# from pathlib import Path
# from dotenv import load_dotenv
# from flask import Flask, Response, render_template, request, redirect, url_for, session
# from google import genai
# from pydantic import BaseModel
# from werkzeug.security import generate_password_hash, check_password_hash

# from parser import clean_text, extract_text

# # Load environment variables
# BASE_DIR = Path(__file__).resolve().parent
# load_dotenv(BASE_DIR / ".env")

# # Get Gemini API key
# GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# if not GEMINI_API_KEY:
#     raise ValueError("Gemini API key not found in .env file!")

# # Initialize Gemini only once
# client = genai.Client(api_key=GEMINI_API_KEY)

# # Flask application
# app = Flask(__name__)
# app.secret_key = os.getenv("FLASK_SECRET_KEY", "change-this-secret")

# # LinkedIn jobs posted within 48 hours
# LINKEDIN_POSTED_WITHIN_SECONDS = 5* 60 * 60

# LAST_RESULTS = []

# # Structured JSON schema for Gemini AI output
# class JobRecommendation(BaseModel):
#     role: str
#     match_pct: int
#     matched_skills: list[str]
#     reason: str

# class ResumeAIAnalysis(BaseModel):
#     detected_skills: list[str]
#     recommended_skills_to_learn: list[str]
#     recommendations: list[JobRecommendation]

# def init_db():
#     conn = sqlite3.connect("users.db")
#     cursor = conn.cursor()
#     cursor.execute("""
#         CREATE TABLE IF NOT EXISTS users (
#             id INTEGER PRIMARY KEY AUTOINCREMENT,
#             email TEXT UNIQUE NOT NULL,
#             password TEXT NOT NULL
#         )
#     """)
#     conn.commit()
#     conn.close()

# init_db()

# def analyze_resume_with_ai(resume_text):
#     if client is None:
#         raise RuntimeError(
#             "GEMINI_API_KEY is missing. Add it to a .env file in the project folder."
#         )

#     prompt = f"""
#     You are an expert AI career advisor and technical recruiter.
#     Analyze the following resume text carefully.
#     1. Extract all technical, domain, and soft skills found in the resume.
#     2. Suggest 3 to 5 complementary skills the candidate should learn to strengthen their profile.
#     3. Recommend the top 4 real-world job roles best suited for this candidate based on their projects, skills, and education.
#        - For each role, provide a realistic match_pct (0 to 100), the key skills from their resume that qualify them, and a short 1-sentence reason why they fit.

#     Resume Text:
#     {resume_text}
#     """

#     response = client.models.generate_content(
#         model=os.environ.get("GEMINI_MODEL", "gemini-3.8-flash"),
#         contents=prompt,
#         config={
#             "response_mime_type": "application/json",
#             "response_schema": ResumeAIAnalysis,
#         },
#     )

#     analysis = ResumeAIAnalysis.model_validate_json(response.text)
#     recommendations = []

#     for job in analysis.recommendations[:4]:
#         top_skills = " ".join(job.matched_skills[:3])
#         search_query = f"{job.role} {top_skills}".strip()

#         linkedin_params = urllib.parse.urlencode({
#             "keywords": search_query,
#             "location": "India",
#             "f_TPR": f"r{LINKEDIN_POSTED_WITHIN_SECONDS}",
#             "sortBy": "DD"
#         })
#         linkedin_link = f"https://www.linkedin.com/jobs/search/?{linkedin_params}"

#         clean_role = job.role.replace("/", " ").replace("-", " ")
#         naukri_slug = "-".join(clean_role.lower().split())
#         naukri_params = urllib.parse.urlencode({"k": search_query})
#         naukri_link = f"https://www.naukri.com/{naukri_slug}-jobs?{naukri_params}"



#         recommendations.append({
#             "role": job.role,
#             "match_pct": job.match_pct,
#             "matched_skills": job.matched_skills,
#             "reason": job.reason,
#             "linkedin_url": linkedin_link,
#             "naukri_url": naukri_link
#         })

#     recommendations.sort(key=lambda x: x["match_pct"], reverse=True)
#     top_score = recommendations[0]["match_pct"] if recommendations else 0

#     return {
#         "final_score": top_score,
#         "matched_skills": analysis.detected_skills,
#         "missing_skills": analysis.recommended_skills_to_learn,
#         "recommended_jobs": recommendations
#     }

# @app.route("/")
# def home():
#     if "user" in session:
#         return redirect(url_for("dashboard"))
#     return redirect(url_for("login"))

# @app.route("/register", methods=["GET", "POST"])
# def register():
#     error = None
#     if request.method == "POST":
#         email = request.form.get("email", "").strip().lower()
#         password = request.form.get("password", "")
#         confirm_password = request.form.get("confirm_password", "")

#         if password != confirm_password:
#             error = "Passwords do not match!"
#         else:
#             hashed_pw = generate_password_hash(password)
#             try:
#                 conn = sqlite3.connect("users.db")
#                 cursor = conn.cursor()
#                 cursor.execute("INSERT INTO users (email, password) VALUES (?, ?)", (email, hashed_pw))
#                 conn.commit()
#                 conn.close()
#                 return redirect(url_for("login", registered="1"))
#             except sqlite3.IntegrityError:
#                 error = "This Email ID is already registered!"

#     return render_template("register.html", error=error)

# @app.route("/login", methods=["GET", "POST"])
# def login():
#     error = None
#     success = "Account created successfully! Please log in." if request.args.get("registered") else None

#     if request.method == "POST":
#         email = request.form.get("email", "").strip().lower()
#         password = request.form.get("password", "")

#         conn = sqlite3.connect("users.db")
#         cursor = conn.cursor()
#         cursor.execute("SELECT password FROM users WHERE email = ?", (email,))
#         row = cursor.fetchone()
#         conn.close()

#         if row and check_password_hash(row[0], password):
#             session["user"] = email
#             return redirect(url_for("dashboard"))
#         else:
#             error = "Invalid Email ID or Password!"

#     return render_template("login.html", error=error, success=success)

# @app.route("/dashboard", methods=["GET", "POST"])
# def dashboard():
#     if "user" not in session:
#         return redirect(url_for("login"))

#     global LAST_RESULTS
#     results = []
#     error = None

#     if request.method == "POST":
#         uploaded_files = request.files.getlist("resumes")

#         if not uploaded_files or not uploaded_files[0].filename:
#             error = "Please upload at least one resume."
#         else:
#             all_analyzed = []

#             for file in uploaded_files:
#                 if file and file.filename:
#                     suffix = "." + file.filename.split(".")[-1]
#                     with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
#                         file.save(tmp.name)
#                         tmp_path = tmp.name

#                     try:
#                         raw_text = extract_text(tmp_path)
#                     finally:
#                         if os.path.exists(tmp_path):
#                             os.remove(tmp_path)

#                     cleaned_resume = clean_text(raw_text)
#                     if not cleaned_resume:
#                         error = f"Could not extract readable text from {file.filename}."
#                         continue

#                     try:
#                         result = analyze_resume_with_ai(cleaned_resume)
#                     except Exception as exc:
#                         app.logger.exception("Resume analysis failed: %s", exc)
#                         error = (
#                             "Resume analysis failed. Check the Flask terminal for the exact "
#                             "Gemini/API error. Confirm that .env contains GEMINI_API_KEY and "
#                             "that the selected model is available to your API key."
#                         )
#                         continue

#                     result["candidate"] = file.filename
#                     all_analyzed.append(result)

#             all_analyzed.sort(key=lambda x: x["final_score"], reverse=True)
#             LAST_RESULTS = all_analyzed
#             results = all_analyzed
#             if not all_analyzed and not error:
#                 error = "No resumes could be analyzed. Please check the uploaded files."

#     return render_template(
#         "index.html",
#         user=session["user"],
#         results=results,
#         error=error,
#     )

# @app.route("/download_csv")
# def download_csv():
#     output = io.StringIO()
#     writer = csv.writer(output)
#     writer.writerow([
#         "Rank", "Candidate", "Top Role Fit (%)",
#         "AI-Detected Skills", "Recommended Skills to Learn", "AI-Recommended Jobs"
#     ])
#     for idx, r in enumerate(LAST_RESULTS, start=1):
#         jobs_str = ", ".join(
#             f"{j['role']} ({j['match_pct']}%)" if isinstance(j, dict) else str(j)
#             for j in r.get("recommended_jobs", [])
#         )
#         writer.writerow([
#             idx,
#             r["candidate"],
#             r["final_score"],
#             ", ".join(r.get("matched_skills", [])),
#             ", ".join(r.get("missing_skills", [])),
#             jobs_str
#         ])
#     return Response(
#         output.getvalue(),
#         mimetype="text/csv",
#         headers={"Content-Disposition": "attachment;filename=ai_resume_analysis.csv"},
#     )

# @app.route("/logout")
# def logout():
#     session.pop("user", None)
#     return redirect(url_for("login"))

# if __name__ == "__main__":
#     app.run(debug=True, use_reloader=False)


import os
import csv
import io
import sqlite3
import tempfile
import urllib.parse
import time
from google.genai import errors

from pathlib import Path
from dotenv import load_dotenv

from flask import (
    Flask,
    Response,
    render_template,
    request,
    redirect,
    url_for,
    session,
    jsonify
)

from google import genai
from pydantic import BaseModel
from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from parser import clean_text, extract_text


# ==========================================
# ENVIRONMENT CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not GEMINI_API_KEY:
    raise ValueError(
        "Gemini API key not found in .env file!"
    )

GEMINI_MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.5-flash-lite"
)

client = genai.Client(api_key=GEMINI_API_KEY)


# ==========================================
# FLASK CONFIGURATION
# ==========================================

app = Flask(__name__)

app.secret_key = os.getenv(
    "FLASK_SECRET_KEY",
    "change-this-secret"
)

# LinkedIn search filter: last 48 hours
LINKEDIN_POSTED_WITHIN_SECONDS = 48 * 60 * 60

LAST_RESULTS = []


# ==========================================
# AI RESPONSE SCHEMAS
# ==========================================

class JobRecommendation(BaseModel):
    role: str
    match_pct: int
    matched_skills: list[str]
    reason: str


class ResumeAIAnalysis(BaseModel):
    detected_skills: list[str]
    recommended_skills_to_learn: list[str]
    recommendations: list[JobRecommendation]


# Individual job matching schema
class SpecificJobMatch(BaseModel):
    job_title: str
    company: str
    location: str
    match_pct: int
    matched_skills: list[str]
    missing_skills: list[str]
    reason: str


# ==========================================
# DATABASE
# ==========================================

def init_db():

    conn = sqlite3.connect(BASE_DIR / "users.db")

    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()


init_db()


# ==========================================
# ORIGINAL RESUME ANALYSIS
# ==========================================

import time
from google.genai import errors

def analyze_resume_with_ai(resume_text):

    if not resume_text.strip():
        raise ValueError("Resume text is empty.")

    prompt = f"""
    You are an expert AI career advisor and technical recruiter.

    Analyze the following resume carefully.

    1. Extract all technical, domain and soft skills.
    2. Suggest 3 to 5 complementary skills to learn.
    3. Recommend the top 4 realistic job roles suited to the candidate.

    For each role provide:
    - Role name
    - Match percentage from 0 to 100
    - Matched skills
    - Short explanation

    Resume Text:
    {resume_text}
    """

    response = None

    for attempt in range(3):
        try:
            response = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=prompt,
                config={
                    "response_mime_type": "application/json",
                    "response_schema": ResumeAIAnalysis
                }
            )
            break

        except errors.ServerError:
            if attempt == 2:
                raise

            time.sleep(5 * (attempt + 1))

    if response is None or not response.text:
        raise RuntimeError("Gemini returned an empty response.")

    analysis = ResumeAIAnalysis.model_validate_json(
        response.text
    )

    recommendations = []

    for job in analysis.recommendations[:4]:

        top_skills = " ".join(job.matched_skills[:3])

        search_query = f"{job.role} {top_skills}".strip()

        linkedin_params = urllib.parse.urlencode({
            "keywords": search_query,
            "location": "India",
            "f_TPR": f"r{LINKEDIN_POSTED_WITHIN_SECONDS}",
            "sortBy": "DD"
        })

        linkedin_link = (
            "https://www.linkedin.com/jobs/search/?"
            + linkedin_params
        )

        clean_role = (
            job.role.replace("/", " ")
            .replace("-", " ")
        )

        naukri_slug = "-".join(
            clean_role.lower().split()
        )

        naukri_params = urllib.parse.urlencode({
            "k": search_query
        })

        naukri_link = (
            f"https://www.naukri.com/"
            f"{naukri_slug}-jobs?{naukri_params}"
        )

        recommendations.append({
            "role": job.role,
            "match_pct": job.match_pct,
            "matched_skills": job.matched_skills,
            "reason": job.reason,
            "linkedin_url": linkedin_link,
            "naukri_url": naukri_link
        })

    recommendations.sort(
        key=lambda x: x["match_pct"],
        reverse=True
    )

    top_score = (
        recommendations[0]["match_pct"]
        if recommendations else 0
    )

    return {
        "final_score": top_score,
        "matched_skills": analysis.detected_skills,
        "missing_skills": analysis.recommended_skills_to_learn,
        "recommended_jobs": recommendations
    }


# ==========================================
# SPECIFIC JOB MATCHING
# ==========================================

def analyze_specific_job(
    resume_text,
    job_description,
    job_title,
    company,
    location
):

    if not resume_text.strip():
        raise ValueError("Resume text is empty.")

    if not job_description.strip():
        raise ValueError("Job description is empty.")

    prompt = f"""

    You are an expert technical recruiter.

    Compare the candidate resume with the EXACT
    job description provided below.

    IMPORTANT RULES:

    1. Do not generate a different job title.
    2. Do not invent qualifications.
    3. Evaluate only the supplied vacancy.
    4. Calculate a realistic compatibility score
       from 0 to 100.
    5. Identify matched skills.
    6. Identify required skills missing from
       the resume.
    7. Explain the compatibility score.

    JOB TITLE:
    {job_title}

    COMPANY:
    {company}

    LOCATION:
    {location}

    RESUME:
    {resume_text}

    JOB DESCRIPTION:
    {job_description}

    """

    response = client.models.generate_content(

        model=GEMINI_MODEL,

        contents=prompt,

        config={

            "response_mime_type": "application/json",

            "response_schema": SpecificJobMatch

        }

    )

    result = SpecificJobMatch.model_validate_json(
        response.text
    )

    return result.model_dump()


# ==========================================
# HOME
# ==========================================

@app.route("/")
def home():

    if "user" in session:

        return redirect(url_for("dashboard"))

    return redirect(url_for("login"))


# ==========================================
# REGISTER
# ==========================================

@app.route("/register", methods=["GET", "POST"])
def register():

    error = None

    if request.method == "POST":

        email = request.form.get(
            "email", ""
        ).strip().lower()

        password = request.form.get(
            "password", ""
        )

        confirm_password = request.form.get(
            "confirm_password", ""
        )

        if password != confirm_password:

            error = "Passwords do not match!"

        else:

            hashed_pw = generate_password_hash(
                password
            )

            try:

                conn = sqlite3.connect(
                    BASE_DIR / "users.db"
                )

                cursor = conn.cursor()

                cursor.execute(
                    """
                    INSERT INTO users (email, password)
                    VALUES (?, ?)
                    """,
                    (email, hashed_pw)
                )

                conn.commit()
                conn.close()

                return redirect(
                    url_for(
                        "login",
                        registered="1"
                    )
                )

            except sqlite3.IntegrityError:

                error = (
                    "This Email ID is already registered!"
                )

    return render_template(
        "register.html",
        error=error
    )


# ==========================================
# LOGIN
# ==========================================

@app.route("/login", methods=["GET", "POST"])
def login():

    error = None

    success = (
        "Account created successfully! Please log in."
        if request.args.get("registered")
        else None
    )

    if request.method == "POST":

        email = request.form.get(
            "email", ""
        ).strip().lower()

        password = request.form.get(
            "password", ""
        )

        conn = sqlite3.connect(
            BASE_DIR / "users.db"
        )

        cursor = conn.cursor()

        cursor.execute(
            "SELECT password FROM users WHERE email = ?",
            (email,)
        )

        row = cursor.fetchone()

        conn.close()

        if row and check_password_hash(
            row[0],
            password
        ):

            session["user"] = email

            return redirect(
                url_for("dashboard")
            )

        else:

            error = "Invalid Email ID or Password!"

    return render_template(
        "login.html",
        error=error,
        success=success
    )


# ==========================================
# DASHBOARD
# ==========================================

@app.route("/dashboard", methods=["GET", "POST"])
def dashboard():

    if "user" not in session:

        return redirect(
            url_for("login")
        )

    global LAST_RESULTS

    results = []
    error = None

    if request.method == "POST":

        uploaded_files = request.files.getlist(
            "resumes"
        )

        if (
            not uploaded_files
            or not any(
                f.filename for f in uploaded_files
            )
        ):

            error = "Please upload at least one resume."

        else:

            all_analyzed = []

            for file in uploaded_files:

                if file and file.filename:

                    suffix = (
                        "." + file.filename.split(".")[-1]
                    )

                    with tempfile.NamedTemporaryFile(
                        delete=False,
                        suffix=suffix
                    ) as tmp:

                        file.save(tmp.name)

                        tmp_path = tmp.name

                    try:

                        raw_text = extract_text(
                            tmp_path
                        )

                    finally:

                        if os.path.exists(tmp_path):

                            os.remove(tmp_path)

                    cleaned_resume = clean_text(
                        raw_text
                    )

                    if not cleaned_resume:

                        error = (
                            f"Could not extract readable "
                            f"text from {file.filename}."
                        )

                        continue

                    try:

                        result = analyze_resume_with_ai(
                            cleaned_resume
                        )

                    except Exception as exc:

                        app.logger.exception(
                            "Resume analysis failed: %s",
                            exc
                        )

                        error = (
                            "Resume analysis failed. "
                            "Check the Flask terminal for "
                            "the exact Gemini/API error."
                        )

                        continue

                    result["candidate"] = (
                        file.filename
                    )

                    # Keep extracted resume text
                    # for individual job matching.
                    result["resume_text"] = (
                        cleaned_resume
                    )

                    all_analyzed.append(result)

            all_analyzed.sort(
                key=lambda x: x["final_score"],
                reverse=True
            )

            LAST_RESULTS = all_analyzed

            results = all_analyzed

            if not all_analyzed and not error:

                error = (
                    "No resumes could be analyzed. "
                    "Please check the uploaded files."
                )

    return render_template(

        "index.html",

        user=session["user"],

        results=results,

        error=error

    )


# ==========================================
# MATCH INDIVIDUAL JOB
# ==========================================

@app.route("/match_job", methods=["POST"])
def match_job():

    if "user" not in session:

        return jsonify({

            "success": False,

            "error": "Please log in first."

        }), 401

    data = request.get_json(
        silent=True
    ) or {}

    resume_text = data.get(
        "resume_text", ""
    ).strip()

    job_description = data.get(
        "job_description", ""
    ).strip()

    job_title = data.get(
        "job_title", ""
    ).strip()

    company = data.get(
        "company", ""
    ).strip()

    location = data.get(
        "location", ""
    ).strip()

    job_url = data.get(
        "job_url", ""
    ).strip()

    if not resume_text or not job_description:

        return jsonify({

            "success": False,

            "error": (
                "Resume text and job description "
                "are required."
            )

        }), 400

    try:

        result = analyze_specific_job(

            resume_text=resume_text,

            job_description=job_description,

            job_title=job_title,

            company=company,

            location=location

        )

        result["job_url"] = job_url

        return jsonify({

            "success": True,

            "job_match": result

        })

    except Exception:

        app.logger.exception(
            "Specific job matching failed."
        )

        return jsonify({

            "success": False,

            "error": (
                "Unable to analyse this job. "
                "Check the Flask terminal."
            )

        }), 500


# ==========================================
# CSV DOWNLOAD
# ==========================================

@app.route("/download_csv")
def download_csv():

    if "user" not in session:

        return redirect(
            url_for("login")
        )

    output = io.StringIO()

    writer = csv.writer(output)

    writer.writerow([

        "Rank",

        "Candidate",

        "Top Role Fit (%)",

        "AI-Detected Skills",

        "Recommended Skills to Learn",

        "AI-Recommended Jobs"

    ])

    for idx, r in enumerate(
        LAST_RESULTS,
        start=1
    ):

        jobs_str = ", ".join(

            f"{j['role']} ({j['match_pct']}%)"

            if isinstance(j, dict)

            else str(j)

            for j in r.get(
                "recommended_jobs",
                []
            )

        )

        writer.writerow([

            idx,

            r["candidate"],

            r["final_score"],

            ", ".join(
                r.get("matched_skills", [])
            ),

            ", ".join(
                r.get("missing_skills", [])
            ),

            jobs_str

        ])

    return Response(

        output.getvalue(),

        mimetype="text/csv",

        headers={

            "Content-Disposition":
            "attachment;filename=ai_resume_analysis.csv"

        }

    )


# ==========================================
# LOGOUT
# ==========================================

@app.route("/logout")
def logout():

    session.pop("user", None)

    return redirect(
        url_for("login")
    )


# ==========================================
# RUN APPLICATION
# ==========================================

if __name__ == "__main__":

    app.run(
        debug=True,
        use_reloader=False
    )
