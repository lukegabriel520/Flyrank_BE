import os
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from pydantic import BaseModel
from supabase import Client, create_client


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


def get_current_user(request: Request):
    auth = request.headers.get("Authorization")
    if not auth or not auth.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail={"error": "Access token required"},
        )
    token = auth.removeprefix("Bearer ").strip()
    if not token:
        raise HTTPException(
            status_code=401,
            detail={"error": "Access token required"},
        )
    try:
        res = supabase.auth.get_user(token)
    except Exception:
        raise HTTPException(
            status_code=401,
            detail={"error": "Invalid or expired token"},
        )
    if res.user is None:
        raise HTTPException(
            status_code=401,
            detail={"error": "Invalid or expired token"},
        )
    return res.user


@app.get("/")
def root():
    return {"message": "Server running and connected to Supabase"}


@app.get("/public/info")
def public_info():
    return {"message": "Welcome stranger! This info is public."}


@app.get("/protected/profile")
def protected_profile(user=Depends(get_current_user)):
    return {
        "id": user.id,
        "email": user.email,
        "created_at": user.created_at,
    }


@app.get("/protected/dashboard")
def protected_dashboard(user=Depends(get_current_user)):
    return {"message": f"Welcome {user.email}", "user_id": user.id}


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


@app.post("/auth/logout", status_code=204)
def logout(user=Depends(get_current_user)):
    supabase.auth.sign_out()
    return Response(status_code=204)
