"""Publishes the next due, approved post from queue/ to Instagram.

Each post is a folder: queue/<name>/post.json plus its media files.
state.json records what was sent, so nothing is posted twice.
"""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
QUEUE = ROOT / "queue"
STATE = ROOT / "state.json"
API = "https://graph.facebook.com/v25.0"
EXPECTED_USERNAME = "earningwithusman"
MAX_BYTES = 20 * 1024 * 1024  # jsDelivr file limit
MAX_IMAGE_BYTES = 8 * 1024 * 1024  # Instagram image limit
IMAGES = {".jpg", ".jpeg"}
VIDEOS = {".mp4", ".mov"}


def api(method, path, params=None, token=None):
    url = f"{API}/{path}"
    data = None
    if params:
        encoded = urllib.parse.urlencode(params)
        if method == "GET":
            url += "?" + encoded
        else:
            data = encoded.encode()
    request = urllib.request.Request(url, data=data, method=method)
    request.add_header("Authorization", "Bearer " + (token or os.environ["IG_ACCESS_TOKEN"]))
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        body = error.read().decode(errors="replace")
        raise RuntimeError(f"Instagram API {error.code} on {path}: {body}") from None


def find_account():
    """Returns the linked Page: its id, Page token and Instagram account id."""
    fields = "id,name,access_token,instagram_business_account{id,username}"
    pages = api("GET", "me/accounts", {"fields": fields, "limit": 100}).get("data", [])
    for page in pages:
        account = page.get("instagram_business_account")
        if account and account.get("username") == EXPECTED_USERNAME:
            return {"page_id": page["id"], "page_name": page.get("name"),
                    "page_token": page.get("access_token"), "ig_id": account["id"]}
    found = [p["instagram_business_account"].get("username")
             for p in pages if p.get("instagram_business_account")]
    sys.exit(f"@{EXPECTED_USERNAME} is not reachable with this token. "
             f"Instagram accounts found: {found}. Check the Page and Instagram "
             "assets assigned to the system user.")


def check_facebook(account):
    granted = {item["permission"] for item in api("GET", "me/permissions").get("data", [])
               if item.get("status") == "granted"}
    if "pages_manage_posts" not in granted or not account["page_token"]:
        sys.exit("The token cannot post to the Facebook Page. Generate it again "
                 "with pages_manage_posts and update IG_ACCESS_TOKEN.")
    print(f"Facebook Page ready: {account['page_name']}.")


def wants_facebook(post):
    """Photo posts and photo stories go to the Page too, unless post.json says "facebook": false."""
    return (post.get("facebook", True) is True
            and post["type"] in {"image", "carousel", "story"}
            and all(Path(name).suffix.lower() in IMAGES for name in post["files"]))


def publish_facebook(account, folder, post, sha):
    endpoint = f"{account['page_id']}/photos"
    token = account["page_token"]
    urls = [media_url(folder / name, sha) for name in post["files"]]
    caption = post.get("caption", "")
    if post["type"] == "story":
        photo = api("POST", endpoint, {"url": urls[0], "published": "false"}, token)
        result = api("POST", f"{account['page_id']}/photo_stories", {"photo_id": photo["id"]}, token)
        return result["post_id"]
    if len(urls) == 1:
        result = api("POST", endpoint, {"url": urls[0], "caption": caption}, token)
        return result.get("post_id", result["id"])
    params = {"message": caption}
    for index, url in enumerate(urls):
        photo = api("POST", endpoint, {"url": url, "published": "false"}, token)
        params[f"attached_media[{index}]"] = json.dumps({"media_fbid": photo["id"]})
    return api("POST", f"{account['page_id']}/feed", params, token)["id"]


def load_json(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def validate(folder, post):
    kind = post.get("type")
    files = post.get("files", [])
    if kind not in {"image", "carousel", "reel", "story"}:
        raise ValueError(f"unknown type: {kind}")
    if kind == "carousel" and not 2 <= len(files) <= 10:
        raise ValueError("a carousel needs 2 to 10 files")
    if kind != "carousel" and len(files) != 1:
        raise ValueError(f"a {kind} needs exactly 1 file")
    if len(post.get("caption", "")) > 2200:
        raise ValueError("caption is longer than 2200 characters")
    allowed = {
        "image": IMAGES,
        "carousel": IMAGES | VIDEOS,
        "reel": VIDEOS,
        "story": IMAGES | VIDEOS,
    }[kind]
    for name in files:
        path = folder / name
        if not path.is_file():
            raise ValueError(f"missing file: {name}")
        suffix = path.suffix.lower()
        if suffix not in allowed:
            raise ValueError(f"{name}: wrong format (images must be JPG)")
        limit = MAX_IMAGE_BYTES if suffix in IMAGES else MAX_BYTES
        if path.stat().st_size > limit:
            raise ValueError(f"{name}: file is too large")


def due_time(post):
    when = datetime.fromisoformat(post["publish_at"])
    if when.tzinfo is None:
        raise ValueError("publish_at needs a timezone, for example +05:00")
    return when


def next_post(state):
    due = []
    for manifest in sorted(QUEUE.glob("*/post.json")):
        name = manifest.parent.name
        if name in state:
            continue
        try:
            post = load_json(manifest, {})
            if post.get("approved") is not True:
                continue
            when = due_time(post)
            if when > datetime.now(timezone.utc):
                continue
            validate(manifest.parent, post)
        except (ValueError, KeyError) as error:
            print(f"::warning::Skipping {name}: {error}")
            continue
        due.append((when, name, manifest.parent, post))
    return min(due, key=lambda item: item[:2]) if due else None


def media_url(path, sha):
    repo = os.environ["GITHUB_REPOSITORY"]
    relative = urllib.parse.quote(path.relative_to(ROOT).as_posix())
    return f"https://cdn.jsdelivr.net/gh/{repo}@{sha}/{relative}"


def wait_until_ready(container_id):
    for _ in range(60):
        status = api("GET", container_id, {"fields": "status_code,status"})
        if status.get("status_code") == "FINISHED":
            return
        if status.get("status_code") in {"ERROR", "EXPIRED"}:
            raise RuntimeError(f"Instagram rejected the media: {status}")
        time.sleep(10)
    raise RuntimeError("Instagram took too long to process the media")


def file_params(path, sha):
    key = "image_url" if path.suffix.lower() in IMAGES else "video_url"
    return {key: media_url(path, sha)}


def create_container(user_id, folder, post, sha):
    kind = post["type"]
    paths = [folder / name for name in post["files"]]
    endpoint = f"{user_id}/media"

    if kind == "carousel":
        children = []
        for path in paths:
            params = file_params(path, sha)
            params["is_carousel_item"] = "true"
            if "video_url" in params:
                params["media_type"] = "VIDEO"
            child = api("POST", endpoint, params)["id"]
            wait_until_ready(child)
            children.append(child)
        params = {"media_type": "CAROUSEL", "children": ",".join(children)}
    else:
        params = file_params(paths[0], sha)
        if kind == "reel":
            params["media_type"] = "REELS"
        elif kind == "story":
            params["media_type"] = "STORIES"

    if kind != "story":
        params["caption"] = post.get("caption", "")
    container = api("POST", endpoint, params)["id"]
    wait_until_ready(container)
    return container


def git(*args):
    subprocess.run(["git", *args], cwd=ROOT, check=True)


def save_state(state, message):
    STATE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    git("add", "state.json")
    git("commit", "-m", message)
    git("pull", "--rebase")
    git("push")


def main():
    dry_run = os.environ.get("DRY_RUN") == "true"
    state = load_json(STATE, {})

    stuck = [name for name, entry in state.items() if entry["status"] == "publishing"]
    for name in stuck:
        print(f"::warning::{name} may or may not be live. Check Instagram. "
              "If it is not there, delete its entry from state.json.")

    if dry_run:
        account = find_account()
        print(f"Token works: connected to @{EXPECTED_USERNAME}.")
        check_facebook(account)

    item = next_post(state)
    if item is None:
        print("Nothing is due.")
        return
    _, name, folder, post = item
    print(f"Next post: {name} ({post['type']})")
    if dry_run:
        print("Dry run: nothing was sent.")
        return

    account = find_account()
    user_id = account["ig_id"]

    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    container = create_container(user_id, folder, post, sha)

    # Record the attempt first: if the run dies here, we never post twice.
    now = datetime.now(timezone.utc).isoformat()
    state[name] = {"status": "publishing", "at": now}
    save_state(state, f"Publishing {name}")

    result = api("POST", f"{user_id}/media_publish", {"creation_id": container})
    state[name] = {"status": "published", "media_id": result["id"], "at": now}
    save_state(state, f"Published {name}")
    print(f"Published {name}")

    if not wants_facebook(post):
        return
    # Recorded the same way, so the Page never gets the same post twice.
    state[name]["facebook"] = {"status": "publishing"}
    save_state(state, f"Publishing {name} to Facebook")
    try:
        post_id = publish_facebook(account, folder, post, sha)
    except (RuntimeError, OSError) as error:
        state[name]["facebook"] = {"status": "failed", "error": str(error)[:500]}
        save_state(state, f"Facebook failed for {name}")
        sys.exit(f"{name} is on Instagram, but Facebook failed: {error}")
    state[name]["facebook"] = {"status": "published", "post_id": post_id}
    save_state(state, f"Published {name} to Facebook")
    print(f"Published {name} to Facebook")


if __name__ == "__main__":
    main()
