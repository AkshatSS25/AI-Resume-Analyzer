import re
import pdfplumber
from fastapi import FastAPI, UploadFile, File, Form, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity

from db.database import SessionLocal, engine
from db import models
from db.models import User, Analysis
from core.security import (
    hash_password,
    verify_password,
    create_access_token,
    verify_token
)

# ================================
# INITIAL SETUP
# ================================

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="ResumeIQ API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

security = HTTPBearer()
model = SentenceTransformer("all-MiniLM-L6-v2")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ================================
# INDUSTRY LEVEL SKILL MAP
# ================================

SKILL_MAP = {

    # ---------------- Languages ----------------
    "python": {"aliases": ["python"], "weight": 3},
    "java": {"aliases": ["java"], "weight": 3},
    "c++": {"aliases": ["c++", "cpp"], "weight": 2},
    "javascript": {"aliases": ["javascript", "js"], "weight": 3},
    "typescript": {"aliases": ["typescript", "ts"], "weight": 2},

    # ---------------- Backend ----------------
    "rest_api": {
        "aliases": [
            "rest api", "rest apis",
            "restful api", "restful apis",
            "restful", "api development",
            "api integration", "http api"
        ],
        "weight": 3
    },

    "microservices": {
        "aliases": ["microservice", "microservices", "service architecture"],
        "weight": 3
    },

    "system_design": {
        "aliases": ["system design", "scalable architecture"],
        "weight": 3
    },

    # ---------------- Databases ----------------
    "sql": {
        "aliases": ["sql", "mysql", "postgresql", "postgres", "rdbms"],
        "weight": 3
    },

    "mongodb": {"aliases": ["mongodb", "mongo"], "weight": 2},
    "redis": {"aliases": ["redis", "caching"], "weight": 2},

    # ---------------- Cloud / DevOps ----------------
    "aws": {
        "aliases": [
            "aws", "amazon web services",
            "ec2", "s3", "lambda"
        ],
        "weight": 3
    },

    "docker": {
        "aliases": ["docker", "containerization", "dockerfile"],
        "weight": 3
    },

    "kubernetes": {
        "aliases": ["kubernetes", "k8s", "container orchestration"],
        "weight": 3
    },

    "ci_cd": {
        "aliases": [
            "ci/cd",
            "continuous integration",
            "continuous deployment",
            "github actions"
        ],
        "weight": 2
    },

    # ---------------- Frontend ----------------
    "react": {"aliases": ["react", "reactjs"], "weight": 3},
    "nodejs": {"aliases": ["node", "nodejs", "node.js"], "weight": 3},
    "tailwind": {"aliases": ["tailwind", "tailwindcss"], "weight": 2},

    # ---------------- AI / ML ----------------
    "machine_learning": {"aliases": ["machine learning", "ml"], "weight": 3},
    "deep_learning": {"aliases": ["deep learning"], "weight": 3},
    "nlp": {"aliases": ["nlp", "natural language processing"], "weight": 3},
    "tensorflow": {"aliases": ["tensorflow"], "weight": 3},
    "pytorch": {"aliases": ["pytorch"], "weight": 3},
    "pandas": {"aliases": ["pandas"], "weight": 2},
    "numpy": {"aliases": ["numpy"], "weight": 2},

    # ---------------- Tools ----------------
    "git": {"aliases": ["git", "version control"], "weight": 1},
}

ROLE_SKILLS = {
    "backend": ["python", "sql", "docker", "aws", "rest_api"],
    "frontend": ["javascript", "react", "tailwind"],
    "fullstack": ["python", "sql", "docker", "javascript", "react"],
    "machine learning": ["machine_learning", "deep_learning", "tensorflow", "pytorch"],
    "data scientist": ["machine_learning", "nlp", "pandas", "numpy"]
}


# ================================
# AUTH ROUTES
# ================================

@app.post("/signup")
def signup(email: str = Form(...), password: str = Form(...), db: Session = Depends(get_db)):
    existing_user = db.query(User).filter(User.email == email).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")

    new_user = User(
        email=email,
        password_hash=hash_password(password)
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return {"message": "User created successfully"}


@app.post("/login")
def login(email: str = Form(...), password: str = Form(...), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == email).first()

    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=400, detail="Invalid credentials")

    token = create_access_token({"user_id": user.id})

    return {
        "access_token": token,
        "token_type": "bearer"
    }


# ================================
# ANALYZE ROUTE
# ================================

@app.post("/analyze")
async def analyze_resume(
    resume: UploadFile = File(...),
    job_description: str = Form(...),
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):

    token = credentials.credentials
    payload = verify_token(token)

    if not payload:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    user_id = payload["user_id"]

    # Extract resume text
    text = ""
    with pdfplumber.open(resume.file) as pdf:
        for page in pdf.pages:
            extracted = page.extract_text()
            if extracted:
                text += extracted

    resume_text = text.lower()
    job_desc = job_description.lower()

    matched_skills = []
    missing_skills = []
    total_weight_required = 0
    total_weight_matched = 0

    # Role inference
    inferred_skills = set()
    for role, skills in ROLE_SKILLS.items():
        if role in job_desc:
            inferred_skills.update(skills)

    # Rule-based scoring
    for skill, data in SKILL_MAP.items():
        aliases = data["aliases"]
        base_weight = data["weight"]

        explicitly_required = any(
            re.search(rf"\b{re.escape(alias)}s?\b", job_desc)
            for alias in aliases
        )

        inferred_required = skill in inferred_skills

        if explicitly_required or inferred_required:
            final_weight = base_weight + (1 if explicitly_required else 0)
            total_weight_required += final_weight

            found = any(
                re.search(rf"\b{re.escape(alias)}s?\b", resume_text)
                for alias in aliases
            )

            if found:
                matched_skills.append(skill)
                total_weight_matched += final_weight
            else:
                missing_skills.append(skill)

    # Rule score
    rule_score = (
        (total_weight_matched / total_weight_required) * 100
        if total_weight_required > 0 else 0
    )

    rule_score = min(round(rule_score, 2), 100)

    # Semantic scoring
    resume_embedding = model.encode(resume_text[:3000])
    job_embedding = model.encode(job_desc[:3000])

    similarity = cosine_similarity(
        [resume_embedding],
        [job_embedding]
    )[0][0]

    semantic_score = round(float(similarity) * 100, 2)

    # Final score
    final_score = (0.7 * rule_score) + (0.3 * semantic_score)
    final_score = min(round(final_score, 2), 100)

    # Save analysis
    new_analysis = Analysis(
        user_id=user_id,
        job_description=job_description,
        rule_score=rule_score,
        semantic_score=semantic_score,
        final_score=final_score
    )

    db.add(new_analysis)
    db.commit()

    return {
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "rule_score": rule_score,
        "semantic_score": semantic_score,
        "match_score": final_score
    }


# ================================
# USER HISTORY
# ================================

@app.get("/my-analyses")
def get_my_analyses(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):

    token = credentials.credentials
    payload = verify_token(token)

    if not payload:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    user_id = payload["user_id"]

    analyses = db.query(Analysis).filter(
        Analysis.user_id == user_id
    ).all()

    return [
        {
            "id": a.id,
            "job_description": a.job_description,
            "rule_score": a.rule_score,
            "semantic_score": a.semantic_score,
            "final_score": a.final_score,
            "created_at": a.created_at
        }
        for a in analyses
    ]