# CurbSight in one container: the web app, the city rules and both detector models.
#
#   docker build -t curbsight .
#   docker run --rm -p 8000:8000 curbsight          then open http://localhost:8000
#
# A host such as Render sets the PORT variable; the app listens on it (on 8000 when it isn't set).

FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# The app runs as an ordinary user, not root.
RUN useradd --create-home --uid 1000 user
WORKDIR /home/user/app

# Libraries first: Docker reuses this layer until requirements-app.txt changes, so a code change
# doesn't reinstall everything.
COPY requirements-app.txt .
RUN pip install -r requirements-app.txt

# The models: copied when they are in the build folder (my laptop), downloaded from the GitHub
# release and checked when they aren't (a host building from the repo).
COPY ml/ ml/
RUN python -m ml.get_models

COPY rules/ rules/
COPY app/ app/

# The app's settings for a public server:
#   STORAGE    the database and photos go in /tmp: free servers forget their disk on restart anyway
#   PUBLIC_DEMO no locations kept, and the screen says photos are visible to anyone (D32)
#   MEMORY_ARENA=0  about 210 MB less memory, about 20% slower, so it fits a 512 MB server
#   MALLOC_ARENA_MAX=2  glibc keeps at most 2 memory pools instead of one per busy thread:
#                       after six 12 MP uploads, 297 MB instead of 390 MB (measured at 0.1 CPU, 512 MB)
ENV CURBSIGHT_STORAGE=/tmp/curbsight \
    CURBSIGHT_PUBLIC_DEMO=1 \
    CURBSIGHT_MEMORY_ARENA=0 \
    MALLOC_ARENA_MAX=2

USER user
EXPOSE 8000
CMD exec uvicorn app.main:create_app --factory --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers --forwarded-allow-ips "*"
