"""Local synthetic-only acceptance. No host ports, external mail or cluster API."""

import argparse
import csv
from datetime import datetime, timedelta
import hashlib
from http.cookies import SimpleCookie
import io
import json
import os
from pathlib import Path
import secrets
import signal
import subprocess
import sys
import tempfile
import time
import uuid

from check_reports import check_browser_tools, check_reports

RECIPE = Path(__file__).resolve().parent
LABEL = "io.keller.ruphish-pilot"
REQUIRED_TESTS = (
    "test_wrong_db_password_fails_closed",
    "test_wrong_ca_fails_closed",
    "test_wrong_hostname_fails_closed",
    "test_health_and_hardening",
    "test_auth_password_change_and_csrf",
    "test_click_only_events_without_mailer",
    "test_replacement_preserves_postgres_state",
    "test_restore_into_new_database",
    "test_browser_admin_ui_flow",
    "test_logs_do_not_contain_secrets",
)
BROWSER_STEPS = (
    "bootstrap_login_requires_password_change", "password_changed_in_ui",
    "domain_created", "group_created", "template_created", "page_created",
    "sending_profile_created", "campaign_reviewed_without_tracking_or_mailer",
    "campaign_launched_without_delivery", "bootstrap_password_rejected",
    "changed_password_login",
)


def validate_artifact(path):
    try:
        bundle = json.loads(Path(path).read_text())
    except (OSError, ValueError) as error:
        raise ValueError("Unreadable artifact JSON") from error
    if not isinstance(bundle, dict):
        raise ValueError("Artifact JSON must be an object")
    errors = check_reports(bundle)
    if bundle.get("gates_passed") is not True:
        errors.append("Artifact has not passed build gates")
    if bundle.get("inputs") != json.loads((RECIPE / "inputs.json").read_text()):
        errors.append("Artifact inputs differ from approved recipe")
    if errors:
        raise ValueError("; ".join(errors))
    return bundle


def validate_browser_tools(path):
    try:
        bundle = json.loads(Path(path).read_text())
    except (OSError, ValueError) as error:
        raise ValueError("Unreadable browser tools JSON") from error
    errors = check_browser_tools(bundle)
    if isinstance(bundle, dict) and bundle.get("gates_passed") is not True:
        errors.append("Browser tools have not passed their gate")
    if errors:
        raise ValueError("; ".join(errors))
    return bundle


def browser_report_errors(report):
    """A browser run passes only with every step, no errors and no unexpected HTTP failure."""
    if not isinstance(report, dict):
        return ["Browser produced no report"]
    errors = []
    if report.get("error"):
        errors.append("Browser flow failed: " + str(report["error"]))
    if tuple(report.get("steps", ())) != BROWSER_STEPS:
        errors.append("Browser steps missing or out of order")
    for key in ("page_errors", "console_errors", "csp_violations", "failed_requests",
                "external_requests"):
        if report.get(key) != []:
            errors.append(f"Browser {key}: {str(report.get(key))[:300]}")
    http = report.get("http_errors")
    if not isinstance(http, list):
        errors.append("Browser HTTP observations missing")
    else:
        # Only the deliberately wrong bootstrap login may be refused.
        unexpected = [entry for entry in http if not (
            isinstance(entry, dict) and entry.get("phase") == "bootstrap_password_rejected"
            and entry.get("method") == "POST" and entry.get("path") == "/auth/login"
            and entry.get("status") in (400, 401, 403))]
        if unexpected:
            errors.append(f"Unexpected browser HTTP errors: {str(unexpected)[:300]}")
    if type(report.get("campaign_id")) is not int or report["campaign_id"] < 1:
        errors.append("Browser did not report a launched campaign")
    return errors


def check_results(results):
    return [f"{name}: missing or not passed" for name in REQUIRED_TESTS
            if results.get(name) != "passed"]


def require_owned(labels, run_id):
    if not isinstance(labels, dict) or labels.get(LABEL) != run_id:
        raise ValueError("Refusing cleanup of resource without exact own run label")


def parse_response(raw):
    header, separator, body = raw.partition(b"\r\n\r\n")
    if not separator:
        raise ValueError("Malformed HTTP response")
    lines = header.decode("iso-8859-1").split("\r\n")
    parts = lines[0].split()
    if len(parts) < 2 or not parts[0].startswith("HTTP/") or not parts[1].isdigit():
        raise ValueError("Malformed HTTP status")
    headers = {}
    for line in lines[1:]:
        name, separator, value = line.partition(":")
        if not separator:
            raise ValueError("Malformed HTTP header")
        headers.setdefault(name.lower(), []).append(value.strip())
    return int(parts[1]), headers, body


def insist(condition, message):
    if not condition:
        raise AssertionError(message)


def finish_lab(lab):
    try:
        lab.check_logs()
    finally:
        lab.close()


def check_no_default_route(text):
    lines = text.splitlines()
    if not lines or lines[0].split()[:4] != ["Iface", "Destination", "Gateway", "Flags"]:
        raise ValueError("Missing kernel routing table")
    for line in lines[1:]:
        fields = line.split()
        if len(fields) < 4:
            raise ValueError("Malformed kernel route")
        destination, flags = int(fields[1], 16), int(fields[3], 16)
        if destination == 0 and flags & 1:
            raise ValueError("External default route present")


def reviewed_selection_refs(reviewed):
    def reference(resource):
        return {"id": resource["id"], "revision": str(resource["revision"])}
    return {
        "groups": [reference(resource) for resource in reviewed["groups"]],
        **{name: reference(reviewed[name]) for name in ("template", "page", "smtp")},
    }


def export_matches_clicks(rows, clicks):
    """Every API click is exactly one CSV row with the same identity, type and time."""
    def key(event_id, recipient, email, time):
        return (str(event_id), str(recipient or ""), email, time)
    exported = [key(row["Event ID"], row["Recipient ID"], row["Email"], row["Time (UTC)"])
                for row in rows if row["Event"] == "Clicked Link"]
    expected = [key(e["id"], e["recipient_id"], e["email"], e["time"]) for e in clicks]
    return bool(expected) and sorted(exported) == sorted(expected)


def redact(text, credentials):
    for value in sorted(set(credentials), key=len, reverse=True):
        if value:
            text = text.replace(value, "[REDACTED]")
    return text


class CurlSession:
    def __init__(self, lab, container):
        self.lab, self.container, self.cookies = lab, container, {}

    def request(self, method, path, *, data=None, form=None, bearer=None,
                origin="http://127.0.0.1:3333", port=3333, allow_failure=False):
        insist(path.startswith("/") and "\n" not in path, "Invalid local request path")
        insist(port in (3333, 8081), "Only local pilot listeners allowed")
        options = {
            "url": f"http://127.0.0.1:{port}{path}", "request": method,
            "noproxy": "*", "connect-timeout": "1", "max-time": "3",
        }
        headers = ["Accept: application/json", f"Origin: {origin}"]
        if self.cookies:
            headers.append("Cookie: " + "; ".join(f"{k}={v}" for k, v in self.cookies.items()))
        if bearer:
            headers.append("Authorization: Bearer " + bearer)
        if data is not None:
            headers.append("Content-Type: application/json")
            options["data-binary"] = json.dumps(data)
        if form is not None:
            from urllib.parse import urlencode
            headers.append("Content-Type: application/x-www-form-urlencoded")
            options["data-binary"] = urlencode(form)

        def quote(value):
            return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace(
                "\r", "\\r").replace("\n", "\\n") + '"'

        config = "silent\nshow-error\ninclude\n"
        config += "".join(f"{key} = {quote(value)}\n" for key, value in options.items())
        config += "".join(f"header = {quote(header)}\n" for header in headers)
        result = self.lab.command(["exec", "-i", self.container, "curl", "-q", "--config", "-"],
                                  payload=config.encode(), check=not allow_failure, timeout=10)
        if result.returncode:
            return 0, {}, b""
        status, response_headers, body = parse_response(result.stdout)
        for value in response_headers.get("set-cookie", []):
            cookie = SimpleCookie()
            cookie.load(value)
            for name, morsel in cookie.items():
                self.cookies[name] = morsel.value
        return status, response_headers, body

    def json(self, method, path, expected=200, **kwargs):
        status, _, body = self.request(method, path, **kwargs)
        insist(status == expected, f"{method} {path.split('?')[0]} returned {status}, expected {expected}")
        return json.loads(body)

    def session(self):
        return self.json("GET", "/auth/session")

    def login(self, password):
        token = self.session()["csrf_token"]
        status, _, _ = self.request("POST", "/auth/login", form={
            "username": "admin", "password": password, "csrf_token": token})
        insist(status == 200, "Local admin login failed")


class LocalLab:
    def __init__(self, bundle, browser=None):
        self.bundle, self.browser = bundle, browser
        self.run_id = uuid.uuid4().hex
        self.name = "ruphish-" + self.run_id
        self.resources, self.removed, self.logs, self.apps = [], set(), {}, []
        self.metrics = []
        self.browser_report = None
        self.schema_diagnostics = {}
        self.directory = tempfile.TemporaryDirectory(prefix=self.name + "-", dir="/tmp/opencode")
        self.root = Path(self.directory.name)
        os.chmod(self.root, 0o700)
        self.passwords = {name: secrets.token_urlsafe(32)
                          for name in ("database", "super", "bootstrap", "changed", "initial_api")}
        self.app, self.db, self.db_ip = None, None, None
        self.closed = False

    def command(self, args, *, payload=None, check=True, timeout=60):
        result = subprocess.run(["podman", *args], input=payload, capture_output=True,
                                check=False, timeout=timeout)
        if check and result.returncode:
            message = redact(result.stderr.decode(errors="replace"), self.passwords.values())[-1500:]
            raise RuntimeError(f"Local Podman {args[0]} failed ({result.returncode}): {message}")
        return result

    def secret_file(self, name, contents):
        path = self.root / name
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        data = contents.encode() if isinstance(contents, str) else contents
        descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
        return path

    def inspect(self, kind, identity):
        prefix = [] if kind == "container" else [kind]
        return json.loads(self.command([*prefix, "inspect", identity]).stdout)[0]

    def owned(self, kind, identity):
        info = self.inspect(kind, identity)
        if kind == "container":
            labels = info["Config"].get("Labels")
        else:
            labels = info.get("Labels", info.get("labels"))
        require_owned(labels, self.run_id)
        return info

    def remove(self, kind, identity):
        if (kind, identity) in self.removed:
            return
        self.owned(kind, identity)
        prefix = [] if kind == "container" else [kind]
        flags = ["--force"] if kind == "container" else []
        self.command([*prefix, "rm", *flags, identity])
        self.removed.add((kind, identity))

    def setup(self):
        image = json.loads(self.command(["image", "inspect", self.bundle["image_id"]]).stdout)[0]
        insist("sha256:" + image["Id"].removeprefix("sha256:") == self.bundle["image_id"],
                "Local artifact image identity differs")
        pg_image = self.bundle["inputs"]["postgres"]
        if self.command(["image", "exists", pg_image], check=False).returncode:
            self.command(["pull", pg_image], timeout=180)
        self.make_certificates()
        self.command(["network", "create", "--internal", "--disable-dns",
                      "--label", f"{LABEL}={self.run_id}", self.name])
        self.resources.append(("network", self.name))
        network = self.owned("network", self.name)
        insist(network["internal"] and not network["dns_enabled"], "Network isolation missing")
        insist(not network["ipv6_enabled"], "Unexpected IPv6-enabled fixture network")
        volume = self.name + "-pg"
        self.command(["volume", "create", "--label", f"{LABEL}={self.run_id}", volume])
        self.resources.append(("volume", volume))
        self.secret_file("pg/super-password", self.passwords["super"])
        self.secret_file("pg/pg_hba.conf", "local all all trust\n"
                         "hostssl all all all scram-sha-256\nhostnossl all all all reject\n")
        init = self.secret_file(
            "pg/init.sql",
            f"CREATE ROLE ruphish LOGIN PASSWORD '{self.passwords['database']}';\n"
            "CREATE DATABASE ruphish OWNER ruphish ENCODING 'UTF8';\n")
        env = self.secret_file("pg.env", "POSTGRES_PASSWORD_FILE=/fixture/super-password\n"
                               "POSTGRES_INITDB_ARGS=--encoding=UTF8 --auth-host=scram-sha-256\n")
        self.db = self.command([
            "run", "-d", "--name", self.name + "-db", "--label", f"{LABEL}={self.run_id}",
            "--network", self.name, "--dns", "127.0.0.1",
            "--userns", "keep-id:uid=999,gid=999", "--user", "999:999",
            "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges",
            "--memory", "1g", "--cpus", "1", "--pids-limit", "128",
            "--tmpfs", "/tmp:rw,noexec,nosuid,size=32m,mode=1777",
            "--tmpfs", "/var/run/postgresql:rw,noexec,nosuid,size=8m,mode=1777",
            "--volume", f"{volume}:/var/lib/postgresql:U",
            "--volume", f"{self.root / 'pg'}:/fixture:ro,Z",
            "--volume", f"{init}:/docker-entrypoint-initdb.d/00-pilot.sql:ro,Z",
            "--env-file", str(env), pg_image,
            "-c", "ssl=on", "-c", "ssl_cert_file=/fixture/server.pem",
            "-c", "ssl_key_file=/fixture/server.key", "-c", "ssl_min_protocol_version=TLSv1.2",
            "-c", "password_encryption=scram-sha-256", "-c", "hba_file=/fixture/pg_hba.conf",
        ]).stdout.decode().strip()
        self.resources.append(("container", self.db))
        self.db_ip = self.inspect("container", self.db)["NetworkSettings"]["Networks"][self.name]["IPAddress"]
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            logs = self.command(["logs", self.db], check=False)
            ready = b"init process complete" in logs.stdout + logs.stderr
            if ready:
                try:
                    if self.sql("SELECT 1 FROM pg_database WHERE datname='ruphish';") == "1":
                        return
                except RuntimeError:
                    pass
            if not self.inspect("container", self.db)["State"]["Running"]:
                raise RuntimeError("PostgreSQL fixture exited before initialization")
            time.sleep(0.25)
        raise TimeoutError("PostgreSQL fixture initialization timed out")

    def make_certificates(self):
        def openssl(*args):
            subprocess.run(["openssl", *args], cwd=self.root, capture_output=True,
                           check=True, timeout=30)
        (self.root / "pg").mkdir(mode=0o700)
        for prefix in ("ca", "wrong-ca"):
            openssl("req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2",
                    "-subj", "/CN=Ruphish disposable pilot CA",
                    "-addext", "basicConstraints=critical,CA:TRUE",
                    "-keyout", prefix + ".key", "-out", prefix + ".pem")
        openssl("req", "-new", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN=ruphish-db",
                "-keyout", "pg/server.key", "-out", "server.csr")
        self.secret_file("server.ext", "subjectAltName=DNS:ruphish-db\nextendedKeyUsage=serverAuth\n")
        openssl("x509", "-req", "-in", "server.csr", "-CA", "ca.pem", "-CAkey", "ca.key",
                "-CAcreateserial", "-days", "2", "-extfile", "server.ext", "-out", "pg/server.pem")
        for path in self.root.rglob("*"):
            if path.is_file():
                os.chmod(path, 0o600)

    def sql(self, statement, database="postgres"):
        insist(database in ("postgres", "ruphish", "restored", "browser"), "Unknown fixture DB")
        return self.command(["exec", "-i", self.db, "psql", "-U", "postgres", "-d",
                             database, "-v", "ON_ERROR_STOP=1", "-Atq"],
                            payload=(statement + "\n").encode()).stdout.decode().strip()

    def schema_snapshot(self, database):
        # Schema/catalog definitions only; never rows, password hashes or keys.
        queries = {
            "columns": "SELECT coalesce(json_agg(t),'[]') FROM "
                       "(SELECT table_schema,table_name,column_name,udt_name,column_default,"
                       "is_nullable,is_identity FROM information_schema.columns "
                       "WHERE table_schema IN ('ruphish','public') "
                       "ORDER BY table_schema,table_name,ordinal_position) t;",
            "indexes": "SELECT coalesce(json_agg(t),'[]') FROM "
                       "(SELECT schemaname,tablename,indexname,indexdef FROM pg_indexes "
                       "WHERE schemaname IN ('ruphish','public') ORDER BY schemaname,indexname) t;",
            "settings": "SELECT coalesce(json_agg(t),'[]') FROM "
                        "(SELECT setconfig FROM pg_db_role_setting "
                        "WHERE setdatabase IN (0,(SELECT oid FROM pg_database "
                        "WHERE datname=current_database()))) t;",
            "views": "SELECT coalesce(json_agg(t),'[]') FROM "
                     "(SELECT c.relname,pg_get_viewdef(c.oid) AS definition FROM pg_class c "
                     "WHERE c.relnamespace='ruphish'::regnamespace AND c.relkind='v' "
                     "ORDER BY c.relname) t;",
            "constraints": "SELECT coalesce(json_agg(t),'[]') FROM "
                           "(SELECT c.conname,c.contype,c.convalidated,"
                           "pg_get_constraintdef(c.oid) AS definition FROM pg_constraint c "
                           "JOIN pg_class t ON t.oid=c.conrelid "
                           "WHERE t.relnamespace='ruphish'::regnamespace AND c.contype<>'n' "
                           "ORDER BY t.relname,c.conname) t;",
            "migration": "SELECT coalesce(json_agg(t),'[]') FROM "
                         "(SELECT version,success,encode(checksum,'hex') AS checksum "
                         "FROM ruphish._sqlx_migrations ORDER BY version) t;",
        }
        return {name: json.loads(self.sql("SET search_path=ruphish,pg_catalog; " + query, database))
                for name, query in queries.items()}

    def start_app(self, suffix, *, database="ruphish", password=None, ca="ca.pem", host="ruphish-db"):
        password = self.passwords["database"] if password is None else password
        self.passwords["db-" + suffix] = password
        config = {
            "admin_server": {"listen_url": "127.0.0.1:3333", "use_tls": False},
            "phish_server": {"listen_url": "127.0.0.1:8081", "use_tls": False},
            "db_name": "postgres", "db_path": "",
            "postgres": {"host": host, "port": 5432, "database": database, "username": "ruphish",
                         "password_env": "RUPHISH_PG_PASSWORD", "tls": "verify_identity",
                         "ca_path": "/fixture/ca.pem", "connect_timeout_seconds": 3,
                         "acquire_timeout_seconds": 3, "lock_timeout_seconds": 3,
                         "statement_timeout_seconds": 10},
            "logging": {"filename": "", "level": "warn"},
        }
        config_file = self.secret_file(suffix + ".json", json.dumps(config))
        env = self.secret_file(
            suffix + ".env", f"RUPHISH_PG_PASSWORD={password}\n"
            f"GOPHISH_INITIAL_ADMIN_PASSWORD={self.passwords['bootstrap']}\n"
            f"GOPHISH_INITIAL_ADMIN_API_TOKEN={self.passwords['initial_api']}\n")
        identity = self.command([
            "run", "-d", "--name", self.name + "-" + suffix,
            "--label", f"{LABEL}={self.run_id}", "--network", self.name,
            "--dns", "127.0.0.1", "--add-host", f"ruphish-db:{self.db_ip}",
            "--add-host", f"wrong-db:{self.db_ip}",
            "--userns", "keep-id:uid=10001,gid=10001", "--user", "10001:10001",
            "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges",
            "--memory", "512m", "--cpus", "1", "--pids-limit", "128",
            "--tmpfs", "/tmp:rw,noexec,nosuid,size=32m,mode=1777",
            "--volume", f"{config_file}:/etc/ruphish/config.json:ro,Z",
            "--volume", f"{self.root / ca}:/fixture/ca.pem:ro,Z",
            "--env-file", str(env), self.bundle["image_id"],
            "--config", "/etc/ruphish/config.json", "--disable-mailer",
        ]).stdout.decode().strip()
        self.resources.append(("container", identity))
        self.apps.append(identity)
        return identity

    def wait_ready(self, identity):
        api = CurlSession(self, identity)
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            if not self.inspect("container", identity)["State"]["Running"]:
                self.capture_logs(identity)
                detail = redact(self.logs[identity].decode(errors="replace"),
                                self.passwords.values())[-2000:]
                raise RuntimeError("Ruphish exited before readiness: " + detail)
            if api.request("GET", "/health/ready", allow_failure=True)[0] == 200:
                return
            time.sleep(0.25)
        raise TimeoutError("Ruphish readiness timed out")

    def capture_logs(self, identity):
        result = self.command(["logs", identity], check=False)
        self.logs[identity] = result.stdout + result.stderr

    def expect_database_failure(self, suffix, **kwargs):
        identity = self.start_app(suffix, **kwargs)
        api = CurlSession(self, identity)
        deadline = time.monotonic() + 25
        while time.monotonic() < deadline:
            info = self.inspect("container", identity)
            if not info["State"]["Running"]:
                break
            insist(api.request("GET", "/health/ready", allow_failure=True)[0] != 200,
                    "Invalid database configuration became ready")
            time.sleep(0.25)
        info = self.inspect("container", identity)
        insist(not info["State"]["Running"] and info["State"]["ExitCode"] == 1,
                "Invalid DB/TLS configuration did not exit closed")
        self.capture_logs(identity)
        insist(b"sqlite" not in self.logs[identity].lower(), "Unexpected SQLite fallback")
        difference = self.command(["diff", identity]).stdout.lower()
        insist(b"ruphish.db" not in difference, "Unexpected SQLite file")
        self.remove("container", identity)

    def stop_app(self, identity):
        start = time.monotonic()
        self.command(["stop", "--time", "30", identity], timeout=35)
        state = self.inspect("container", identity)["State"]
        insist(state["ExitCode"] == 0 and time.monotonic() - start <= 31,
                "SIGTERM was not graceful within 30 seconds")
        self.capture_logs(identity)

    def check_logs(self):
        for identity in self.apps:
            if ("container", identity) not in self.removed:
                self.capture_logs(identity)
        for logs in self.logs.values():
            insist(not any(value.encode() in logs for value in self.passwords.values()),
                    "A secret appeared in application logs")

    def measure(self, identity):
        result = self.command(["exec", identity, "cat", "/sys/fs/cgroup/memory.peak"],
                              check=False)
        if result.returncode == 0 and result.stdout.strip().isdigit():
            self.metrics.append({"memory_peak_bytes": int(result.stdout)})
        else:
            raise RuntimeError("Cannot measure app cgroup memory peak")

    def close(self):
        failures = []
        # A signal may arrive after Podman creates a resource but before its
        # ID is registered. Discover by exact run label, then reverify each ID.
        inventories = (
            ("container", ["ps", "-aq"]),
            ("volume", ["volume", "ls", "--quiet"]),
            ("network", ["network", "ls", "--quiet"]),
        )
        for kind, arguments in inventories:
            try:
                identities = self.command(
                    [*arguments, "--filter", f"label={LABEL}={self.run_id}"]
                ).stdout.decode().split()
                if kind == "container":
                    # Containers joined to another one's network namespace go first.
                    identities.sort(key=lambda identity: not self.inspect(
                        "container", identity)["HostConfig"]["NetworkMode"].startswith("container:"))
                for identity in identities:
                    self.remove(kind, identity)
            except (ValueError, RuntimeError, subprocess.SubprocessError) as error:
                failures.append(type(error).__name__)
        if failures:
            raise RuntimeError("Own fixture cleanup failed: " + ",".join(failures))
        self.directory.cleanup()
        self.closed = True


class PilotAcceptance:
    """Actual tests, not simulations: every method drives the local fixture."""

    def __init__(self, lab):
        self.lab = lab
        self.api = None
        self.campaign = None
        self.group = None
        self.key = None

    def test_wrong_db_password_fails_closed(self):
        self.lab.expect_database_failure("wrong-password", password=secrets.token_urlsafe(32))

    def test_wrong_ca_fails_closed(self):
        self.lab.expect_database_failure("wrong-ca", ca="wrong-ca.pem")

    def test_wrong_hostname_fails_closed(self):
        self.lab.expect_database_failure("wrong-hostname", host="wrong-db")

    def test_health_and_hardening(self):
        self.lab.app = self.lab.start_app("valid")
        self.lab.wait_ready(self.lab.app)
        info = self.lab.inspect("container", self.lab.app)
        host = info["HostConfig"]
        insist(info["Config"]["User"] == "10001:10001", "App is not UID/GID 10001")
        insist(host["ReadonlyRootfs"] and not host["Privileged"], "Rootfs/security contract")
        insist(not host.get("PortBindings"), "Published ports forbidden")
        status = self.lab.command(["exec", self.lab.app, "cat", "/proc/1/status"]).stdout.decode()
        fields = dict(line.split(":", 1) for line in status.splitlines() if ":" in line)
        insist(all(int(fields[name].strip(), 16) == 0
                   for name in ("CapEff", "CapPrm", "CapBnd")), "Capabilities not dropped")
        insist(any("no-new-privileges" in item for item in host["SecurityOpt"]), "NNP missing")
        insist(0 < host["Memory"] <= 536870912, "App memory limit missing")
        routes = self.lab.command(["exec", self.lab.app, "cat", "/proc/net/route"]).stdout.decode()
        check_no_default_route(routes)
        resolv = self.lab.command(["exec", self.lab.app, "cat", "/etc/resolv.conf"]).stdout
        insist(b"nameserver 127.0.0.1" in resolv, "External DNS resolver configured")
        session = CurlSession(self.lab, self.lab.app)
        insist(session.request("GET", "/health/live")[0] == 200, "Liveness failed")
        insist(session.request("GET", "/health/ready")[0] == 200, "Readiness failed")
        self.lab.command(["exec", self.lab.app, "/usr/local/bin/ruphish-healthcheck"])
        ssl = self.lab.sql(
            "SELECT count(*) FROM pg_stat_ssl s JOIN pg_stat_activity a USING(pid) "
            "WHERE a.usename='ruphish' AND s.ssl;"
        )
        insist(int(ssl) > 0, "Application PostgreSQL connection is not TLS")
        self.lab.measure(self.lab.app)

    def test_auth_password_change_and_csrf(self):
        self.api = CurlSession(self.lab, self.lab.app)
        self.api.session()
        status, _, _ = self.api.request("POST", "/auth/login", form={
            "username": "admin", "password": self.lab.passwords["bootstrap"]})
        insist(status == 403, "Login without CSRF accepted")
        self.api.login(self.lab.passwords["bootstrap"])
        session = self.api.session()
        insist(session["user"]["password_change_required"] is True, "Password change not required")
        status, _, _ = self.api.request("POST", "/api/groups/", data={
            "name": "blocked-before-reset", "targets": [{"email": "blocked@example.test"}]},
            bearer=self.lab.passwords["initial_api"])
        insist(status in (401, 403), "Protected write before password reset accepted")
        reset = {"password": self.lab.passwords["changed"],
                 "confirm_password": self.lab.passwords["changed"],
                 "csrf_token": session["csrf_token"]}
        status, _, _ = self.api.request("POST", "/auth/password/reset", form=reset,
                                       origin="https://untrusted.invalid")
        insist(status == 403, "Foreign origin accepted")
        status, _, _ = self.api.request("POST", "/auth/password/reset", form=reset)
        insist(status == 200, "Required password reset failed")
        session = self.api.session()
        insist(session["user"]["password_change_required"] is False, "Password reset not persisted")
        user = self.api.json("GET", f"/api/users/{session['user']['id']}")
        self.key = user["api_key"]
        self.lab.passwords["api"] = self.key
        anonymous = CurlSession(self.lab, self.lab.app)
        insist(anonymous.request("GET", "/api/groups/")[0] == 401, "Anonymous API accepted")
        status, _, _ = self.api.request("POST", "/api/groups/", data={
            "name": "blocked-without-csrf", "targets": [{"email": "blocked@example.test"}]})
        insist(status == 403, "Browser write without CSRF accepted")
        insist(self.lab.sql("SELECT count(*) FROM ruphish.users WHERE username='admin';",
                            database="ruphish") == "1", "Admin not persisted in PostgreSQL")

    def test_click_only_events_without_mailer(self):
        policy = self.api.json("GET", "/api/settings", bearer=self.key)["policy"]
        for flag in ("verification_enabled", "sending_profile_test_required",
                     "reporting_mailboxes_enabled", "webhooks_enabled"):
            insist(policy[flag] is False, f"Unsafe synthetic fixture policy: {flag}")
        self.api.json("POST", "/api/domains/", data={
            "name": "Local pilot only", "origin": "http://127.0.0.1:8081", "enabled": True},
            bearer=self.key, expected=201)
        bodies = {
            "groups": {"name": "synthetic-persistence-marker",
                       "targets": [{"email": "synthetic@example.test"}]},
            "templates": {"name": "Pilot text", "subject": "Synthetic pilot",
                          "text": "Synthetic click-only test: {{.URL}}"},
            "pages": {"name": "Form-free pilot", "html": "<h1>Synthetic pilot only</h1>",
                      "redirect_url": ""},
            "smtp": {"name": "Disabled local discard", "interface_type": "SMTP",
                     "host": "127.0.0.1:9", "from_address": "training@example.test",
                     "username": "", "ignore_cert_errors": False, "headers": []},
        }
        resources = {name: self.api.json("POST", f"/api/{name}/", data=body,
                                       bearer=self.key, expected=201)
                     for name, body in bodies.items()}
        self.group = resources["groups"]["id"]
        refs = {name: {"id": value["id"], "revision": str(value["revision"])}
                for name, value in resources.items()}
        request = {
            "name": "Synthetic click-only pilot", "url": "http://127.0.0.1:8081",
            "selection": {"groups": [refs["groups"]], "template": refs["templates"],
                          "page": refs["pages"], "smtp": refs["smtp"]},
            "policy": {"track_opens": False, "redirect_url": ""},
        }
        prepared = self.api.json("POST", "/api/campaigns/prepare", data=request, bearer=self.key)
        insist(prepared["mailer_enabled"] is False, "Campaign mailer is enabled")
        insist(prepared["policy"]["track_opens"] is False, "Open tracking enabled")
        request["selection"] = reviewed_selection_refs(prepared["selection"])
        campaign = self.api.json("POST", "/api/campaigns/", data=request,
                                 bearer=self.key, expected=201)
        self.campaign = campaign["id"]
        token = campaign["results"][0]["id"]
        status, _, body = self.api.request("GET", "/?rid=" + token, port=8081)
        insist(status == 200 and b"Synthetic pilot only" in body, "Personal link failed")
        insist(b"<form" not in body.lower(), "Participant page contains form")
        self.assert_campaign_state(self.api)

    def assert_campaign_state(self, api):
        results = api.json("GET", f"/api/campaigns/{self.campaign}/results?source=public",
                           bearer=self.key)
        insist(results["track_opens"] is False, "Open tracking state changed")
        events = results["events"]
        kinds = [event["kind"].get("value") for event in events]
        insist("link_clicked" in kinds, "Synthetic click not recorded")
        insist("email_opened" not in kinds and "form_submitted" not in kinds,
                "Unexpected open/submission")
        clicks = [event for event in events if event["kind"].get("value") == "link_clicked"]
        for event in clicks:
            insist(event["email"] == "synthetic@example.test", "Wrong synthetic recipient")
            stamp = datetime.fromisoformat(event["time"].replace("Z", "+00:00"))
            insist(stamp.utcoffset() == timedelta(0), "Event timestamp not UTC")
        status, headers, raw = api.request(
            "GET", f"/api/campaigns/{self.campaign}/export?format=csv&scope=events",
            bearer=self.key)
        insist(status == 200 and "content-disposition" in headers, "CSV export failed")
        rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
        insist(export_matches_clicks(rows, clicks), "CSV export does not match API click events")
        groups = api.json("GET", "/api/groups/", bearer=self.key)
        insist(any(item["id"] == self.group and item["name"] == "synthetic-persistence-marker"
                   for item in groups), "Marker missing")

    def test_replacement_preserves_postgres_state(self):
        old = self.lab.app
        self.lab.stop_app(old)
        self.lab.remove("container", old)
        self.lab.app = self.lab.start_app("replacement")
        insist(self.lab.app != old, "Container not actually replaced")
        self.lab.wait_ready(self.lab.app)
        self.api = CurlSession(self.lab, self.lab.app)
        self.api.login(self.lab.passwords["changed"])
        insist(self.api.session()["user"]["password_change_required"] is False,
                "Password-change state lost")
        self.assert_campaign_state(self.api)

    def test_restore_into_new_database(self):
        backup = self.lab.command(
            ["exec", self.lab.db, "pg_dump", "-U", "postgres", "-Fc", "-d", "ruphish"]).stdout
        self.lab.secret_file("backup.dump", backup)
        self.lab.sql("CREATE DATABASE restored OWNER ruphish TEMPLATE template0 ENCODING 'UTF8';")
        # PostgreSQL deparse/reparse changes five equivalent CHECK expressions.
        # Ruphish's strict text inventory rejects that ordinary DDL roundtrip.
        # Bootstrap the exact same version's canonical schema, then restore
        # data+sequence values+migration rows from the consistent full archive.
        initializer = self.lab.start_app("restore-schema", database="restored")
        self.lab.wait_ready(initializer)
        self.lab.stop_app(initializer)
        tables = self.lab.sql(
            "SELECT string_agg(format('%I.%I',schemaname,tablename),',') "
            "FROM pg_tables WHERE schemaname='ruphish';", database="restored")
        insist(bool(tables), "Canonical restore schema has no tables")
        self.lab.sql("TRUNCATE TABLE " + tables + " RESTART IDENTITY CASCADE;",
                     database="restored")
        self.lab.command(["exec", "-i", self.lab.db, "pg_restore", "-U", "postgres",
                          "--data-only", "--disable-triggers", "--single-transaction",
                          "-d", "restored"], payload=backup)
        disabled = self.lab.sql(
            "SELECT count(*) FROM pg_trigger g JOIN pg_class t ON t.oid=g.tgrelid "
            "WHERE t.relnamespace='ruphish'::regnamespace AND g.tgenabled='D';",
            database="restored")
        insist(disabled == "0", "Restore left disabled triggers")
        self.lab.schema_diagnostics = {
            "source": self.lab.schema_snapshot("ruphish"),
            "restored": self.lab.schema_snapshot("restored"),
        }
        insist(self.lab.schema_diagnostics["source"] == self.lab.schema_diagnostics["restored"],
                "Restored canonical schema/catalog differs from source")
        restored = self.lab.start_app("restored", database="restored")
        self.lab.wait_ready(restored)
        api = CurlSession(self.lab, restored)
        api.login(self.lab.passwords["changed"])
        self.assert_campaign_state(api)
        self.lab.measure(restored)
        self.lab.stop_app(restored)

    def test_browser_admin_ui_flow(self):
        # Own fresh database and app: the API cases keep their bootstrap state.
        self.lab.sql("CREATE DATABASE browser OWNER ruphish ENCODING 'UTF8';")
        app = self.lab.start_app("browser", database="browser")
        self.lab.wait_ready(app)
        secrets_dir = self.lab.root / "browser"
        for name in ("bootstrap", "changed"):
            self.lab.secret_file(f"browser/{name}", self.lab.passwords[name])
        result = self.lab.command([
            "run", "--rm", "--name", self.lab.name + "-playwright",
            "--label", f"{LABEL}={self.lab.run_id}", "--network", f"container:{app}",
            # Joining the app's netns needs its user namespace too; UID 10001 reads our 0600 files.
            "--userns", f"container:{app}", "--user", "10001:10001",
            "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges",
            "--memory", "2g", "--cpus", "2", "--pids-limit", "512",
            "--tmpfs", "/tmp:rw,nosuid,size=512m,mode=1777", "--env", "HOME=/tmp",
            "--volume", f"{RECIPE / 'browser_flow.mjs'}:/e2e/flow.mjs:ro,Z",
            "--volume", f"{secrets_dir}:/secrets:ro,Z",
            "--workdir", "/opt/e2e", self.lab.browser["image_id"], "node", "/e2e/flow.mjs",
        ], check=False, timeout=300)
        output = result.stdout + result.stderr
        insist(not any(value.encode() in output for value in self.lab.passwords.values()),
                "A secret appeared in browser output")
        lines = result.stdout.decode(errors="replace").strip().splitlines()
        try:
            report = json.loads(lines[-1]) if lines else None
        except ValueError:
            report = None
        self.lab.browser_report = report
        errors = browser_report_errors(report)
        if report is None:
            errors.append(redact(result.stderr.decode(errors="replace"),
                                 self.lab.passwords.values())[-800:])
        insist(not errors and result.returncode == 0, "; ".join(errors) or "Browser exited non-zero")
        # Independent check of what the UI claimed, via API and database.
        api = CurlSession(self.lab, app)
        api.session()
        status, _, _ = api.request("POST", "/auth/login", form={
            "username": "admin", "password": self.lab.passwords["bootstrap"],
            "csrf_token": api.session()["csrf_token"]})
        insist(status != 200, "Bootstrap password still accepted after UI change")
        api.login(self.lab.passwords["changed"])
        insist(api.session()["user"]["password_change_required"] is False, "UI reset not persisted")
        names = {"domains": "UI local pilot only", "groups": "synthetic-ui-group",
                 "templates": "UI pilot text", "pages": "UI form-free page",
                 "smtp": "UI disabled local discard"}
        for family, name in names.items():
            insist(any(item.get("name") == name for item in api.json("GET", f"/api/{family}/")),
                   f"UI-created {family} resource missing")
        campaign = report["campaign_id"]
        results = api.json("GET", f"/api/campaigns/{campaign}/results")
        insist(results["track_opens"] is False, "UI campaign tracks opens")
        kinds = {event["kind"].get("value") for event in results["events"]}
        insist(not kinds & {"email_sent", "email_opened", "email_error"},
               "UI campaign delivered or tracked mail")
        sent = self.lab.sql("SELECT count(*) FROM ruphish.events WHERE kind IN "
                            "('email_sent','email_opened','email_error');", database="browser")
        insist(sent == "0", "Delivery events in browser database")
        self.lab.measure(app)
        self.lab.stop_app(app)

    def test_logs_do_not_contain_secrets(self):
        self.lab.check_logs()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("artifact")
    parser.add_argument("output")
    parser.add_argument("browser_tools")
    parser.add_argument("--abort-after-start", action="store_true")
    args = parser.parse_args()
    try:
        bundle = validate_artifact(args.artifact)
        browser = validate_browser_tools(args.browser_tools)
    except ValueError as error:
        parser.exit(2, f"Artifact rejected: {error}\n")
    output = Path(args.output)
    if output.is_symlink() or (output.exists() and any(output.iterdir())):
        parser.exit(2, "Pilot output must be a fresh empty directory\n")
    output.mkdir(mode=0o700, parents=True, exist_ok=True)
    lab = LocalLab(bundle, browser)
    results = {}
    failure = None

    def abort(_signum, _frame):
        raise InterruptedError("Pilot interrupted")

    signal.signal(signal.SIGTERM, abort)
    signal.signal(signal.SIGINT, abort)
    try:
        lab.setup()
        if args.abort_after_start:
            raise InterruptedError("Controlled abort requested")
        suite = PilotAcceptance(lab)
        for name in REQUIRED_TESTS:
            print(f"Running {name}", flush=True)
            getattr(suite, name)()
            results[name] = "passed"
        insist(not check_results(results), "Required runtime tests missing")
    except (AssertionError, ValueError, RuntimeError, OSError, subprocess.SubprocessError,
            InterruptedError, KeyError) as error:
        failure = f"{type(error).__name__}: {error}"
    finally:
        try:
            finish_lab(lab)
        except (AssertionError, ValueError, RuntimeError, OSError, subprocess.SubprocessError) as error:
            failure = f"Cleanup/log verification failed: {type(error).__name__}"
    if failure:
        # No successful report is ever written for partial/aborted runs.
        (output / "failure.json").write_text(json.dumps({
            "passed": False, "error": failure, "tests": results,
            "schema_diagnostics": lab.schema_diagnostics, "browser_report": lab.browser_report,
            "run_id": lab.run_id, "own_resources_cleaned": lab.closed,
        }, indent=2) + "\n")
        parser.exit(1, failure + "\n")
    report = {
        "passed": True, "tests": results, "image_id": bundle["image_id"],
        "source_commit": bundle["source_commit"], "source_patches": bundle["source_patches"],
        "postgres": bundle["inputs"]["postgres"], "resources": lab.metrics,
        "own_resources_cleaned": True, "external_sends": 0, "published": False,
        "browser_image_id": browser["image_id"], "browser_steps": list(BROWSER_STEPS),
    }
    (output / "pilot.json").write_text(json.dumps(report, indent=2) + "\n")
    print("All local PostgreSQL pilot cases passed; own resources cleaned.")


if __name__ == "__main__":
    main()
