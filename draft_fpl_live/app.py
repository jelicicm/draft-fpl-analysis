"""FastAPI app: one page per gameweek, plus the htmx partial that refreshes it.

    dfpl-live                                  # serves on $PORT (default 8080)
    uvicorn draft_fpl_live.app:app --reload    # local development
"""
import asyncio
import logging
import os
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

import draft_fpl_config as config
from draft_fpl_live.fetch import Client
from draft_fpl_live.poller import Poller, State, is_stale

HERE = Path(__file__).parent
LOCAL_TZ = ZoneInfo(config.timezone())

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s: %(message)s')

templates = Jinja2Templates(directory=HERE / 'templates')
templates.env.globals['title'] = config.get('DFPL_LIVE_TITLE', 'Draft FPL Live')
templates.env.filters['local'] = lambda dt, fmt='%a %H:%M': dt.astimezone(LOCAL_TZ).strftime(fmt) if dt else ''


def create_app(poller=None, start_polling=True):
    state = poller.state if poller else State()
    poller = poller or Poller(Client(), state)

    @asynccontextmanager
    async def lifespan(app):
        task = asyncio.create_task(poller.run()) if start_polling else None
        yield
        if task:
            task.cancel()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)
    app.mount('/static', StaticFiles(directory=HERE / 'static'), name='static')

    def board_for(gw):
        current = state.current_gw
        if current is None:
            return None
        if gw is None or gw == current:
            return state.current
        if not 1 <= gw < current:
            raise HTTPException(404, f'GW{gw} is not available')
        return poller.past(gw)

    def context(request, gw):
        board = board_for(gw)
        now = datetime.now(timezone.utc)
        live_view = board is not None and board.gw == state.current_gw and not board.final
        return {
            'request': request,
            'board': board,
            'current_gw': state.current_gw,
            'live_view': live_view,
            'updated_at': state.updated_at,
            'stale': live_view and is_stale(state, now),
            'error': state.last_error,
        }

    # Plain `def` routes: FastAPI runs them in a thread pool, so a past
    # gameweek's first (network-bound) render doesn't block the poller.
    @app.get('/', response_class=HTMLResponse)
    def index(request: Request):
        return templates.TemplateResponse(request, 'base.html', context(request, None))

    @app.get('/gw/{gw}', response_class=HTMLResponse)
    def gameweek(request: Request, gw: int):
        return templates.TemplateResponse(request, 'base.html', context(request, gw))

    @app.get('/partial/board', response_class=HTMLResponse)
    def partial(request: Request, gw: int = None):
        return templates.TemplateResponse(request, 'board.html', context(request, gw))

    @app.get('/healthz', response_class=PlainTextResponse)
    def healthz():
        return 'ok' if state.current is not None else 'waiting for data'

    return app


app = create_app()


def main():
    """Console entry point (`dfpl-live`), used by the Docker image."""
    import uvicorn

    # Log timestamps in league time, matching the page.
    os.environ.setdefault('TZ', config.timezone())
    time.tzset()
    uvicorn.run(
        'draft_fpl_live.app:app',
        host=os.environ.get('HOST', '0.0.0.0'),
        port=int(os.environ.get('PORT', '8080')),
        proxy_headers=True,          # Fly's proxy sets X-Forwarded-*
        forwarded_allow_ips='*',
    )
