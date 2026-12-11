import os
import re
import json
import pymupdf
from google import genai
from google.genai import types

EMPTY_PROFILE = {
    "full_name": None,
    "college": None,
    "department": None,
    "year_of_study": None,
    "email": None,
    "phone": None,
    "skills": [],
    "portfolio_url": None,
    "summary_note": None,
}

KNOWN_SKILLS = [
    "Python", "C++", "Java", "JavaScript", "TypeScript", "SQL", "MySQL",
    "PostgreSQL", "MongoDB", "HTML", "CSS", "React", "Node.js", "Express.js",
    "FastAPI", "Flask", "Django", "Spring Boot", "Pandas", "NumPy",
    "Scikit-learn", "TensorFlow", "PyTorch", "LangChain", "LangGraph",
    "Git", "GitHub", "Docker", "Linux", "AWS", "Data Structures", "Algorithms",
    "OOP", "Machine Learning", "Deep Learning", "REST API", "Prisma", "Streamlit"
]

def extract_text_from_pdf(file_path: str) -> str:
    text_parts = []
    with pymupdf.open(file_path) as doc:
        for page in doc:
            text_parts.append(page.get_text("text"))
    return "\n".join(text_parts).strip()

def regex_parse_resume(text: str) -> dict:
    data = EMPTY_PROFILE.copy()
    lines = [line.strip() for line in text.splitlines() if line.strip()]

    for line in lines[:5]:
        if "@" not in line and not any(ch.isdigit() for ch in line) and 2 <= len(line.split()) <= 5:
            data["full_name"] = line
            break

    email_match = re.search(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", text)
    if email_match:
        data["email"] = email_match.group(0)

    phone_match = re.search(r"(?:\+91[\s-]?)?[6-9]\d{9}|\+?\d[\d\s-]{8,13}\d", text)
    if phone_match:
        data["phone"] = phone_match.group(0).strip()

    url_match = re.search(
        r"https?://(?:www\.)?(?:github\.com|linkedin\.com|[a-zA-Z0-9-]+\.(?:github\.io|vercel\.app|netlify\.app|in|com))[^\s,)]*",
        text,
    )
    if url_match:
        data["portfolio_url"] = url_match.group(0)

    for line in lines:
        if re.search(r"\b(Institute|University|College|IIT|NIT|IIIT)\b", line, re.I):
            data["college"] = re.split(r"\||CGPA|GPA|20\d{2}", line)[0].strip(" -–,")
            break

    dept_match = re.search(
        r"(?:B\.?\s?Tech|B\.?\s?E|M\.?\s?Tech|B\.?\s?Sc)?[\s\-–]*(?:in\s+)?((?:Computer Science|Artificial Intelligence|Data Science|Information Technology|Electronics|Electrical|Mechanical|Civil|CSE|ECE|EEE|AI\s*&\s*DS|AIDS|AIML)[^\n|]*)",
        text,
        re.I,
    )
    if dept_match:
        data["department"] = dept_match.group(1).strip(" -–,")

    if re.search(r"\b(1st|First)\s+Year\b", text, re.I) or "2030" in text:
        data["year_of_study"] = "1st Year"
    elif re.search(r"\b(2nd|Second)\s+Year\b", text, re.I) or "2029" in text:
        data["year_of_study"] = "2nd Year"
    elif re.search(r"\b(3rd|Third)\s+Year\b", text, re.I) or "2028" in text:
        data["year_of_study"] = "3rd Year"
    elif re.search(r"\b(4th|Fourth|Final)\s+Year\b", text, re.I) or "2027" in text:
        data["year_of_study"] = "Final Year"

    found_skills = []
    if re.search(r"(?<![a-zA-Z0-9+#])C(?![a-zA-Z0-9+#])", text):
        found_skills.append("C")
    for skill in KNOWN_SKILLS:
        pattern = r"(?<![a-zA-Z0-9])" + re.escape(skill) + r"(?![a-zA-Z0-9])"
        if re.search(pattern, text, re.I):
            found_skills.append(skill)
    data["skills"] = found_skills

    for i, line in enumerate(lines):
        if re.match(r"^(summary|professional summary|objective|about me)\b", line, re.I) and i + 1 < len(lines):
            data["summary_note"] = " ".join(lines[i + 1 : i + 3])[:300]
            break

    return data

def parse_resume(file_path: str) -> dict:
    raw_text = extract_text_from_pdf(file_path)
    if not raw_text:
        return EMPTY_PROFILE.copy()

    baseline = regex_parse_resume(raw_text)

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return baseline

    try:
        client = genai.Client(api_key=api_key)
        prompt = f"""
        Extract student details from this resume text into JSON with exact keys:
        full_name, college, department, year_of_study ("1st Year", "2nd Year", "3rd Year", or "Final Year"),
        email, phone, skills (list of strings), portfolio_url, summary_note.
        Use null or [] if missing.

        Resume text:
        {raw_text[:8000]}
        """
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
            config=types.GenerateContentConfig(response_mime_type="application/json"),
        )
        ai_data = json.loads(response.text)
        for k in EMPTY_PROFILE:
            if ai_data.get(k):
                baseline[k] = ai_data[k]
    except Exception:
        pass

    return baseline