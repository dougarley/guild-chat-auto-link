FROM python:3.13-slim AS base
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY bot.py .
COPY fonts/ fonts/

# Check the Tooltip image drawing; the test files stay out of the final image.
FROM base AS test
COPY test_tooltip.py .
COPY fixtures/ fixtures/
RUN python test_tooltip.py && touch /tested

FROM base
# The marker makes the build depend on the test stage, so a failing check fails the build.
COPY --from=test /tested /tested
ENV CACHE_FILE=/data/item_cache.json PYTHONUNBUFFERED=1
VOLUME /data
CMD ["python", "bot.py"]
