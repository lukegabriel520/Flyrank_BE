import os
from dotenv import load_dotenv
from fastapi import FastAPI
from supabase import create_client, Client
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

class AuthBody(BaseModel):
    email: str | None = None
    password: str | None = None

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise RuntimeError("Missing SUPABASE_URL or SUPABASE_KEY in .env")

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

app = FastAPI(title="Auth API", version="1.0")


@app.get("/")
def root():
    return {"message": "Server running and connected to Supabase"}

@app.post("/auth/signup", status_code=201)
def signup(body: AuthBody):
    if not body.email or not body.password:
        raise HTTPException(status_code=400, detail={"error": "Bad Request"})
    res = supabase.auth.sign_up({"email": body.email, "password": body.password})
    if res.user is None:
        raise HTTPException(status_code=400, detail={"error": "Signup failed"})
    return res.user

@app.post("/auth/login")
def login(body: AuthBody):
    if not body.email or not body.password:
        raise HTTPException(status_code=400, detail={"error": "Bad Request"})
    try:
        res = supabase.auth.sign_in_with_password(
            {"email": body.email, "password": body.password}
        )
    except Exception:
        raise HTTPException(
            status_code=401, detail={"error": "Invalid login credentials"}
        )
    if res.session is None:
        raise HTTPException(
            status_code=401, detail={"error": "Invalid login credentials"}
        )
    return {
        "access_token": res.session.access_token,
        "refresh_token": res.session.refresh_token,
    }