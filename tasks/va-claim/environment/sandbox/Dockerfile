# Stand-in for the VA Lighthouse APIs and the simulated veteran. Runs as its own
# service so the agent's container holds none of its code, data or records.
FROM python:3.12.16-slim-bookworm@sha256:e697c81897302a4c4333bade000d98038fbb21eb064f8ee1fd42d02ebcd9d337
WORKDIR /srv
COPY server.py data.json grader_token.txt /srv/
RUN mkdir -p /var/lib/lighthouse
EXPOSE 8080
CMD ["python", "/srv/server.py", "8080"]
