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
    html = replace_checked(html, "/favicon-large.svg?v=2", "/favicon-staging.svg", count=2)
    manifest = json.loads((source / "version.json").read_text())
    manifest["commit"] = sha
    # The public shell never receives credentials. Use only the explicitly
    # provisioned Pages secret on the staging hostname, never preview origins.
    fn = (source / "functions/api/runtime-events.js").read_text()
    start = fn.index("  const allowedOrigins = new Set(")
    end = fn.index("  const length =", start)
    fn = fn[:start] + f"""  const origin = "{PUBLIC}";
  if (new URL(request.url).origin !== origin || request.headers.get("origin") !== origin) {{
    return response(403, "origin not allowed");
  }}
  const database = {{
    SUPABASE_URL: "https://{LIVE_PROJECT}.supabase.co",
    SUPABASE_SERVICE_ROLE_KEY: env.SHARED_SUPABASE_SERVICE_ROLE_KEY,
  }};
""" + fn[end:].replace("env.SUPABASE_", "database.SUPABASE_")
    if (dest.parent / "functions").exists():
        raise ValueError("Refusing to overwrite Pages functions")
    shutil.copytree(source, dest, ignore=shutil.ignore_patterns("functions"))
    shutil.copytree(source / "functions", dest.parent / "functions")
    (dest / "index.html").write_text(html)
    (dest / "favicon-staging.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
        '<title>costerly.ai</title><rect width="32" height="32" rx="7" fill="#8047c7"/>'
        '<text x="16" y="24" text-anchor="middle" font-family="Arial,sans-serif" '
        'font-size="31" font-weight="700" fill="white">s</text></svg>\n'
    )
    (dest.parent / "functions/api/runtime-events.js").write_text(fn)
    (dest / "version.json").write_text(json.dumps(manifest) + "\n")


def server_environment(env):
    sha = revision(env.get("RAILWAY_GIT_BRANCH"), env.get("RAILWAY_GIT_COMMIT_SHA"))
    if env.get("RAILWAY_ENVIRONMENT_NAME") != "qa":
        raise ValueError("Only the new qa environment may serve staging")
    keys = ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_ANON_KEY")
    if any(env.get(key) for key in keys):
        raise ValueError("Unexpected unscoped database binding on staging")
    shared = any("SHARED_" + key in env for key in keys)
    if shared:
        if env.get("RAILWAY_SERVICE_NAME") != "costerly-qa":
            raise ValueError("Shared data requires the designated staging service")
        if env.get("SHARED_SUPABASE_URL") != f"https://{LIVE_PROJECT}.supabase.co":
            raise ValueError("Unexpected shared Supabase project")
        for key in ("ANTHROPIC_API_KEY", "GOOGLE_VISION_API_KEY", "MISTRAL_API_KEY"):
            if not env.get(key, "").strip():
                raise ValueError(f"Missing staging provider setting: {key}")
    else:
        # Keep the original isolated environment available for a deliberate rollback.
        ref = env.get("QA_SUPABASE_PROJECT_REF", "")
        if not re.fullmatch("[a-z0-9]{20}", ref) or ref == LIVE_PROJECT:
            raise ValueError("A separate Supabase project is required in isolated mode")
        if env.get("QA_SUPABASE_URL") != f"https://{ref}.supabase.co":
            raise ValueError("Incorrect staging Supabase URL")
    prefix = "SHARED_" if shared else "QA_"
    result = dict(env, COMPANY_AUTH_ENABLED="true", COSTERLY_PUBLIC_URL=PUBLIC + "/",
                  COSTERLY_DETECTION_VERSION="14.11")
    for key in keys:
        value = env.get(prefix + key, "").strip()
        if not value:
            raise ValueError(f"Missing staging database binding: {prefix}{key}")
        result[key] = value
        result.pop("QA_" + key, None)
        result.pop("SHARED_" + key, None)
    result.pop("QA_SUPABASE_PROJECT_REF", None)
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
    mode = "shared" if "SHARED_SUPABASE_URL" in os.environ else "isolated"
    print(f"Staging {sha[:8]}: {mode} database", flush=True)
    os.chdir(ROOT)
    static = ROOT / "static"
    static.mkdir(exist_ok=True)
    if static.is_symlink() or any(p.name != "revision.txt" or p.is_symlink() for p in static.iterdir()):
        raise ValueError("Staging static folder must contain only the revision")
    (static / "revision.txt").write_text(sha + "\n")
    os.execve(sys.executable, [sys.executable, "-m", "tools.serve", "run", "app.py",
              "--server.address=0.0.0.0", "--server.port=" + env.get("PORT", "8080"),
              "--server.headless=true", "--server.enableStaticServing=true"], env)


if __name__ == "__main__":
    main()
