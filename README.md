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
Create an app at developers.facebook.com with the Instagram use case. Under
Permissions and features, add `instagram_basic`, `instagram_content_publish`,
`pages_show_list`, `pages_read_engagement` and `business_management`.
Also add the Page use case (Manage everything on your Page) with
`pages_manage_posts`.

### 4. System user token
In business.facebook.com/settings, under Users, System users:
1. Add an admin system user.
2. Assign it the app, the Facebook Page and the Instagram account.
3. Generate a token for the app with expiry **Never** and the same permissions.

The Page and the Instagram account must be linked to each other.

### 5. Secret
Repo, Settings, Secrets and variables, Actions. Add `IG_ACCESS_TOKEN` with the
token from step 4. Never paste it into a chat or commit it.

### 6. Test
Actions tab, "Publish to Instagram", Run workflow with dry run ticked. It checks
the token and the account, and posts nothing.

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

## Facebook Page
Image and photo-carousel posts also go to the Facebook Page. Add
`"facebook": false` to `post.json` to skip it. Reels and stories go to Instagram
only. A failed Facebook post is not retried: check the Page and post it by hand.

## When something fails
GitHub emails you about failed runs. A failed post is retried next hour. If a log
says a post "may or may not be live", check Instagram first. If it is not there,
delete its entry from `state.json`.
