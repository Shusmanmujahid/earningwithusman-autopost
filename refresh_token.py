"""Renews the 60-day Instagram token and saves it back to the repo secret."""
import json
import os
import subprocess
import urllib.error
import urllib.parse
import urllib.request


def main():
    query = urllib.parse.urlencode({
        "grant_type": "ig_refresh_token",
        "access_token": os.environ["IG_ACCESS_TOKEN"],
    })
    url = "https://graph.instagram.com/refresh_access_token?" + query
    try:
        with urllib.request.urlopen(url, timeout=60) as response:
            data = json.load(response)
    except urllib.error.HTTPError as error:
        # Never print the URL: it contains the token.
        raise SystemExit(f"Token refresh failed with HTTP {error.code}") from None

    token = data["access_token"]
    print(f"::add-mask::{token}")
    subprocess.run(
        ["gh", "secret", "set", "IG_ACCESS_TOKEN"],
        input=token, text=True, check=True,
    )
    print(f"Token renewed, valid for {data.get('expires_in', 0) // 86400} days")


if __name__ == "__main__":
    main()
