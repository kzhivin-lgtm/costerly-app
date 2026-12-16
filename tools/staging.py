"""Build a separate Pages tree or start the staging service. Never runs on main."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = "https://staging.costerly.ai"
CORE = "https://staging-core.costerly.ai"
LIVE_CORE = "https://core.costerly.ai"
LIVE_PROJECT = "rmxlwotgyytlltkmsxso"


def revision(branch, sha):
    if branch != "staging" or not re.fullmatch("[0-9a-f]{40}", sha or ""):
        raise ValueError("A staging branch deployment with a full commit SHA is required")
    return sha


def replace_checked(source, old, new, count=1):
    if source.count(old) != count:
        raise ValueError("Unexpected Pages template. Check staging isolation before deployment.")
    return source.replace(old, new)


def build_pages(dest, env):
    """Build in a new directory, leaving the checked-in production tree intact."""
    sha = revision(env.get("CF_PAGES_BRANCH"), env.get("CF_PAGES_COMMIT_SHA"))
    source = ROOT / "cloudflare"
    if dest.resolve().is_relative_to(source):
        raise ValueError("Output must be outside the production tree")
    html = replace_checked((source / "index.html").read_text(), LIVE_CORE, CORE, count=3)
    if "https://app.costerly.ai" in html:
        raise ValueError("Found production URL in staging shell")
    html = replace_checked(html, "<title>costerly.ai</title>", "<title>s.costerly.ai</title>")
    html = replace_checked(html, "/favicon-large.svg?v=2", "/favicon-staging.svg", count=2)
    manifest = json.loads((source / "version.json").read_text())
    manifest["commit"] = sha
    # Only the QA project's function receives these bindings. No fallback to
    # SUPABASE_SERVICE_ROLE_KEY, even if preview settings have been inherited.
    fn = (source / "functions/api/runtime-events.js").read_text()
    start = fn.index("  const allowedOrigins = new Set(")
    end = fn.index("  const length =", start)
    fn = fn[:start] + f"""  const origin = "{PUBLIC}";
  if (new URL(request.url).origin !== origin || request.headers.get("origin") !== origin) {{
    return response(403, "origin not allowed");
  }}
  const ref = env.QA_SUPABASE_PROJECT_REF;
  if (!/^[a-z0-9]{{20}}$/.test(ref || "") || ref === "{LIVE_PROJECT}" ||
      env.QA_SUPABASE_URL !== "https://" + ref + ".supabase.co") {{
    return response(503, "telemetry unavailable");
  }}
""" + fn[end:]
    fn = fn.replace("env.SUPABASE_", "env.QA_SUPABASE_")
    if (dest.parent / "functions").exists():
        raise ValueError("Refusing to overwrite Pages functions")
    shutil.copytree(source, dest, ignore=shutil.ignore_patterns("functions"))
    shutil.copytree(source / "functions", dest.parent / "functions")
    (dest / "index.html").write_text(html)
    (dest / "favicon-staging.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
        '<title>s.costerly.ai</title><rect width="32" height="32" rx="7" fill="#8047c7"/>'
        '<text x="16" y="24" text-anchor="middle" font-family="Arial,sans-serif" '
        'font-size="31" font-weight="700" fill="white">s</text></svg>\n'
    )
    (dest.parent / "functions/api/runtime-events.js").write_text(fn)
    (dest / "version.json").write_text(json.dumps(manifest) + "\n")


def server_environment(env):
    sha = revision(env.get("RAILWAY_GIT_BRANCH"), env.get("RAILWAY_GIT_COMMIT_SHA"))
    if env.get("RAILWAY_ENVIRONMENT_NAME") != "qa":
        raise ValueError("Only the new qa environment may serve staging")
    ref = env.get("QA_SUPABASE_PROJECT_REF", "")
    if not re.fullmatch("[a-z0-9]{20}", ref) or ref == LIVE_PROJECT:
        raise ValueError("A separate Supabase project is required")
    if env.get("QA_SUPABASE_URL") != f"https://{ref}.supabase.co":
        raise ValueError("Incorrect staging Supabase URL")
    result = dict(env, COMPANY_AUTH_ENABLED="true", COSTERLY_PUBLIC_URL=PUBLIC + "/")
    for key in ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_ANON_KEY"):
        if env.get(key) or not env.get("QA_" + key, "").strip():
            raise ValueError("Use only staging-specific Supabase bindings")
        result[key] = env["QA_" + key]
    if env.get("COSTERLY_PUBLIC_URL", PUBLIC + "/").rstrip("/") != PUBLIC:
        raise ValueError("Invalid public site for staging")
    if (ROOT / ".streamlit/secrets.toml").exists() or (Path.home() / ".streamlit/secrets.toml").exists():
        raise ValueError("Staging requires explicit environment settings only")
    return result, sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["pages", "serve"])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.mode == "pages":
        if not args.output:
            parser.error("Specify a new --output directory")
        build_pages(args.output, os.environ)
        return
    env, sha = server_environment(os.environ)
    os.chdir(ROOT)
    static = ROOT / "static"
    static.mkdir(exist_ok=True)
    if static.is_symlink() or any(p.name != "revision.txt" or p.is_symlink() for p in static.iterdir()):
        raise ValueError("Staging static folder must contain only the revision")
    (static / "revision.txt").write_text(sha + "\n")
    os.execve(sys.executable, [sys.executable, "-m", "streamlit", "run", "app.py",
              "--server.address=0.0.0.0", "--server.port=" + env.get("PORT", "8080"),
              "--server.headless=true", "--server.enableStaticServing=true"], env)


if __name__ == "__main__":
    main()
