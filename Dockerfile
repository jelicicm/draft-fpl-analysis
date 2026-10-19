# Live scoreboard (draft_fpl_live). The dfpl report tool is not included.
FROM python:3.12-slim

# Log timestamps in league time, matching the page.
ENV TZ=Europe/Belgrade

WORKDIR /app
COPY draft_fpl_live/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY draft_fpl_live/ draft_fpl_live/

EXPOSE 8080
CMD ["uvicorn", "draft_fpl_live.app:app", "--host", "0.0.0.0", "--port", "8080", "--proxy-headers"]
