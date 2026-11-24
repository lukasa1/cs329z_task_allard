# Agent workspace for the VA 526EZ claim intake task: the synthetic claims file,
# the firm's policy and API guide, reference law, and two small client tools.
# The VA sandbox itself runs in a separate service (see docker-compose.yaml).
FROM python:3.12.16-slim-bookworm@sha256:e697c81897302a4c4333bade000d98038fbb21eb064f8ee1fd42d02ebcd9d337

WORKDIR /app
COPY case/ /app/case/
COPY docs/ /app/docs/
COPY reference/ /app/reference/
COPY tools/va-api tools/ask-veteran /usr/local/bin/
RUN chmod 755 /usr/local/bin/va-api /usr/local/bin/ask-veteran && mkdir -p /logs
