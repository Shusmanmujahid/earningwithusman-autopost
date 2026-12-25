# earningwithusman auto-poster

A free GitHub Actions job checks every hour and publishes the next post that is
due and approved. It posts at most one item per run.

## One-time setup

### 1. Instagram
In the app: Settings, Account type and tools, switch to a **Business** account
(needed for automatic stories). Keep the account public.

### 2. GitHub repo
Create a **public** repo named `earningwithusman-autopost` and upload every file
from this folder, including the hidden `.github` folder. In Terminal, from
inside the unzipped folder:

    git init -b main
    git add .
    git commit -m "Auto-poster"
    git remote add origin https://github.com/YOUR_USERNAME/earningwithusman-autopost.git
    git push -u origin main

Public means anyone can see queued posts and captions. Secrets stay private.

### 3. Meta app
1. Go to developers.facebook.com, then My Apps, then Create App.
2. Choose the Instagram use case (manage messaging and content).
3. Open "API setup with Instagram login" and allow
   `instagram_business_basic` and `instagram_business_content_publish`.
4. Add @earningwithusman as an Instagram tester if asked, and accept the invite.
5. Click "Generate token" next to the account and copy it.

Meta changes these screens often, so labels may differ slightly.

### 4. GitHub token (lets the job renew the Instagram token)
GitHub, Settings, Developer settings, Fine-grained tokens. Give it access to
this repo only, with **Secrets: Read and write**. Note its expiry date.

### 5. Secrets
Repo, Settings, Secrets and variables, Actions. Add:

| Name | Value |
|---|---|
| `IG_ACCESS_TOKEN` | the Instagram token from step 3 |
| `GH_PAT` | the GitHub token from step 4 |

Never paste either token into a chat or commit it.

### 6. Test
Actions tab, "Renew Instagram token", Run workflow (works once the Instagram
token is at least 24 hours old). Then "Publish to Instagram", Run workflow with
dry run ticked.

## Adding a post
Create `queue/<name>/` with the media and a `post.json` (see `examples/`).
Set `"approved": true` when you are happy with it.

| type | files |
|---|---|
| `image` | 1 JPG |
| `carousel` | 2 to 10 JPG or MP4 |
| `reel` | 1 MP4 |
| `story` | 1 JPG or MP4 |

Files must be under 20 MB (images under 8 MB). Times use Pakistan time, +05:00.

## When something fails
GitHub emails you about failed runs. A failed post is retried next hour. If a log
says a post "may or may not be live", check Instagram first. If it is not there,
delete its entry from `state.json`.
