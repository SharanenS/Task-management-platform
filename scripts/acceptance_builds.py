"""Reuse exact successful images within one immutable CI checkout, never skip readiness."""

import hashlib
import json
import subprocess
from pathlib import Path


def run(command, **options):
    root = Path(options["cwd"]).resolve()
    env = options["env"]
    if (
        env.get("GITHUB_ACTIONS") != "true"
        or env.get("TASKSPACE_CI_BUILD_ONCE") != "1"
        or len(command) < 2
        or command[-2] != "build"
    ):
        return subprocess.run(command, **options)
    prefix, service = command[:-2], command[-1]
    config_result = subprocess.run(
        [*prefix, "config", "--format", "json"],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    config = json.loads(config_result.stdout)
    build = config["services"][service]["build"]
    context = Path(build["context"]).resolve().relative_to(root)
    files = subprocess.check_output(
        ["git", "ls-files", "-z", "--", str(context), "packages/security"], cwd=root
    ).split(b"\0")
    if not any(files):
        raise RuntimeError("CI build context has no tracked source")
    fingerprint = hashlib.sha256(json.dumps(build, sort_keys=True).encode())
    for name in sorted(name for name in files if name):
        fingerprint.update(name)
        fingerprint.update((root / name.decode()).read_bytes())
    tag = config["services"][service].get("image") or f"{config['name']}-{service}"
    cache_file = root / ".local/acceptance/builds.json"
    cache = json.loads(cache_file.read_text(encoding="utf-8")) if cache_file.exists() else {}

    def image_id():
        result = subprocess.run(
            ["docker", "image", "inspect", tag, "--format", "{{.Id}}"],
            capture_output=True,
            text=True,
            check=False,
        )
        return result.stdout.strip() if result.returncode == 0 else None

    digest = fingerprint.hexdigest()
    current = image_id()
    if current and cache.get(service) == {"source": digest, "image": current}:
        print(f"Verified current checkout image reused: {service}", flush=True)
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")
    result = subprocess.run(command, **options)
    if result.returncode == 0 and (current := image_id()):
        cache[service] = {"source": digest, "image": current}
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(json.dumps(cache, indent=2) + "\n", encoding="utf-8")
    return result
