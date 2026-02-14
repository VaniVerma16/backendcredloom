# CredLoom Backend (MVP)

## Run locally (SQLite)
```bash
cd credloom_backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# optional: override DB
# export DATABASE_URL=sqlite:///./credloom.db

uvicorn app.main:app --reload
```

## Notes
- This MVP returns placeholder calldata for intents. Replace `services/intent_service.py` with ABI encoding once your contracts are ready.
- Provider verifications are stubbed: `/verify/submit` marks verified and stores proof hash + score.
# backendcredloom
