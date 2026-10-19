# Live scoreboard (draft_fpl_live). The dfpl report tool is not included.
FROM python:3.12-slim

# Log timestamps in league time, matching the page.
ENV TZ=Europe/Belgrade

WORKDIR /app
COPY draft_fpl_live/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Pinned deps come from requirements.txt; --no-deps skips the dfpl
# report tool's dependencies, which the live app doesn't use.
COPY setup.py .
COPY draft_fpl_live/ draft_fpl_live/
RUN pip install --no-cache-dir --no-deps .

EXPOSE 8080
CMD ["dfpl-live"]
