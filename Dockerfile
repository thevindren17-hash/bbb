# Telegram bot container. Runs in webhook mode on Cloud Run (WEBHOOK_URL set)
# or polling mode anywhere else (WEBHOOK_URL unset) - see bot.py's main().

FROM python:3.12-slim AS runner
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Only the top-level .py files are needed at runtime - this naturally
# excludes dashboard/ and migrations/ (directories, not matched by *.py)
# without needing a longer explicit copy list.
COPY *.py ./

RUN addgroup --system app && adduser --system --ingroup app app
USER app

# Only used in webhook mode (polling mode never listens on a port) -
# Cloud Run still requires a container to EXPOSE/listen on $PORT for
# health checks in that mode.
ENV PORT=8080
EXPOSE 8080

CMD ["python3", "bot.py"]
