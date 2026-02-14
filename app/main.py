from dotenv import load_dotenv

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .middleware import RequestIDMiddleware

from .routes import auth, onboarding, verify, credit, loans, lender, insurer, defaults, matching, admin, ui, tier, borrower



load_dotenv()


def create_app() -> FastAPI:
    app = FastAPI(title="CredLoom Backend (MVP)", version="0.1.0")

    # Middleware
    app.add_middleware(RequestIDMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Routers
    app.include_router(ui.router)
    app.include_router(auth.router)
    app.include_router(onboarding.router)
    app.include_router(verify.router)
    app.include_router(credit.router)
    app.include_router(loans.router)
    app.include_router(lender.router)
    app.include_router(insurer.router)
    app.include_router(defaults.router)
    app.include_router(matching.router)
    app.include_router(admin.router)
    app.include_router(tier.router)
    app.include_router(borrower.router)



    return app


app = create_app()
