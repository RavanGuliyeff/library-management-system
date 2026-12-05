"""Application factory (composition root): wires settings, database, clock and routers."""

from fastapi import FastAPI

from lms import __version__
from lms.api.problems import register_problem_handlers
from lms.api.routes import auth_router, catalog_router, circulation_router, members_router
from lms.clock import Clock, SystemClock
from lms.config import Settings
from lms.db import create_db_engine, init_db, make_session_factory


def create_app(settings: Settings | None = None, clock: Clock | None = None) -> FastAPI:
    settings = settings or Settings()
    engine = create_db_engine(settings.database_url)
    init_db(engine, settings)

    app = FastAPI(
        title="Library Management System",
        version=__version__,
        description="REST API for a small community library. Log in via POST /auth/login, then "
                    "use the token with the Authorize button.",
    )
    app.state.settings = settings
    app.state.clock = clock or SystemClock()
    app.state.engine = engine
    app.state.session_factory = make_session_factory(engine)

    register_problem_handlers(app)
    for router in (auth_router, catalog_router, members_router, circulation_router):
        app.include_router(router)
    return app
