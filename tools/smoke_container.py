"""Verify the runtime image on a private Docker network with a disposable database."""

import argparse
import os
import secrets
import shlex
import subprocess
import time
import tomllib
from pathlib import Path
from textwrap import dedent
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
QUERY_MARKER = "ortida-synthetic-smoke-query"
HTTP_PROBE = dedent("""
    import http.client
    import json
    import os
    import sys
    import time
    from pathlib import Path

    path, expected, query_marker = sys.argv[1:]
    port = int(os.environ["PORT"])

    def get(path, host, *, https=False):
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        headers = {"Host": host}
        if https:
            headers["X-Forwarded-Proto"] = "https"
        try:
            conn.request("GET", path, headers=headers)
            response = conn.getresponse()
            return response.status, dict(response.headers.items()), response.read()
        finally:
            conn.close()

    assert os.geteuid() != 0, "Gunicorn image must run as a non-root user"
    for attempt in range(30):
        try:
            status, headers, body = get(path, "healthcheck.railway.app")
            break
        except OSError:
            if attempt == 29:
                raise
            time.sleep(1)
    assert status == int(expected), (status, expected)
    assert "no-store" in headers["Cache-Control"], headers
    if status == 503:
        assert json.loads(body) == {"status": "unavailable"}
    else:
        assert json.loads(body) == {"service": "ortida", "mode": "synthetic", "status": "ok"}
        assert get(path, "unknown.invalid")[0] == 400, "Unrecognized Host accepted"
        assert get("/en/explore", "ortida.invalid")[0] == 301, "Explorer allowed plain HTTP"
        for local_preview_path in ("/en/creators", "/en/map", "/en/connections/example", "/en/index",
                                   "/en/connections", "/en/organizations/example", "/en/coverage/leads",
                                   "/en/coverage/accounts", "/en/staff", "/en/staff/sign-in"):
            assert get(local_preview_path, "ortida.invalid", https=True)[0] == 404, "Local preview exposed on Railway"
        status, headers, page = get(f"/ru/explore?q={query_marker}", "ortida.invalid", https=True)
        assert status == 200 and b'<html lang="ru"' in page, status
        assert "Strict-Transport-Security" in headers, headers
        manifest = json.loads(Path("staticfiles/staticfiles.json").read_text(encoding="utf-8"))
        css = "/static/" + manifest["paths"]["build/styles.css"]
        assert css.encode() in page, "Page did not use the static manifest"
        status, headers, _ = get(css, "ortida.invalid", https=True)
        assert status == 200 and headers["Content-Type"].startswith("text/css"), (status, headers)
    print(f"PASS: {path} returned {expected} with a no-store response.")
""")


def docker(*args, **options):
    return subprocess.run(["docker", *args], check=True, **options)


def smoke(image):
    deploy = tomllib.loads((ROOT / "railway.toml").read_text(encoding="utf-8"))["deploy"]
    network = f"ortida-smoke-{uuid4().hex[:12]}"
    database = f"{network}-db"
    app = f"{network}-app"
    password = secrets.token_hex(24)
    env = {
        **os.environ,
        "POSTGRES_PASSWORD": password,
        "DATABASE_URL": f"postgresql://ortida:{password}@{database}/ortida",
        "DJANGO_SECRET_KEY": secrets.token_urlsafe(64),
        "DJANGO_DEBUG": "0",
        "DJANGO_ALLOWED_HOSTS": "ortida.invalid",
        "ORTIDA_MODE": "synthetic",
        "RAILWAY_ENVIRONMENT_ID": network,
        "PORT": "8019",
    }
    app_variables = (
        "DATABASE_URL", "DJANGO_SECRET_KEY", "DJANGO_DEBUG", "DJANGO_ALLOWED_HOSTS",
        "ORTIDA_MODE", "RAILWAY_ENVIRONMENT_ID", "PORT",
    )
    app_options = ["--network", network]
    for variable in app_variables:
        app_options.extend(("--env", variable))

    docker("network", "create", "--internal", network, stdout=subprocess.DEVNULL)
    try:
        docker(
            "run", "--detach", "--name", database, "--network", network,
            "--tmpfs", "/var/lib/postgresql/data", "--env", "POSTGRES_PASSWORD",
            "--env", "POSTGRES_USER=ortida", "--env", "POSTGRES_DB=ortida", "postgres:17-alpine",
            env=env, stdout=subprocess.DEVNULL,
        )
        for _ in range(60):
            probe = subprocess.run(
                ["docker", "exec", database, "pg_isready", "-h", "127.0.0.1", "-U", "ortida", "-d", "ortida"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
            )
            if probe.returncode == 0:
                break
            time.sleep(1)
        else:
            raise RuntimeError("Disposable PostgreSQL failed to start.")

        docker("run", "--detach", "--name", app, *app_options, image, env=env, stdout=subprocess.DEVNULL)
        probe_args = ("exec", app, "python", "-c", HTTP_PROBE, deploy["healthcheckPath"])
        docker(*probe_args, "503", QUERY_MARKER)
        for command in deploy["preDeployCommand"]:
            docker("run", "--rm", *app_options, image, *shlex.split(command), env=env)
        docker("exec", app, "python", "manage.py", "migrate", "--check")
        docker("exec", app, "python", "manage.py", "check", "--deploy", "--fail-level", "WARNING")
        docker("exec", app, "python", "manage.py", "seed_demo", "--creator-cohort")
        docker(*probe_args, "200", QUERY_MARKER)
        logs = docker("logs", app, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout
        if QUERY_MARKER in logs or "GET 200 " not in logs:
            raise RuntimeError("Expected access log events with request query text omitted.")
        print("PASS: non-root runtime, PostgreSQL migrations, HTTPS policy, localized HTML, static files and logs.")
    finally:
        # These names are unique to this run and no existing database or volume is mounted.
        for container in (app, database):
            subprocess.run(
                ["docker", "rm", "--force", "--volumes", container],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
            )
        docker("network", "rm", network, stdout=subprocess.DEVNULL)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", help="Previously built Ortida runtime image")
    smoke(parser.parse_args().image)
