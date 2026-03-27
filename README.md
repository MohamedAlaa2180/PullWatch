# PR Typo Bot

GitHub App webhook service that checks pull request **title** and **body** with **Hunspell** and posts a **new** issue comment with suggestions.

## Requirements

- Docker (recommended) with `libhunspell` and `hunspell-en-us` (see [Dockerfile](Dockerfile))
- For **production** webhooks: a public HTTPS URL (Fly.io, Railway, Render, a VPS, etc.)
- For **local development** with [smee.io](https://smee.io/): [Node.js](https://nodejs.org/) (for the `smee-client` CLI)

## GitHub App setup

1. Create a **GitHub App** (user: [New GitHub App](https://github.com/settings/apps/new); org: org **Settings → GitHub Apps → New**).
2. **Webhook**: enable; **Webhook URL** = `https://<your-host>/webhook` (see [Local testing with smee.io](#local-testing-with-smeeio) for development); create a strong **Webhook secret** and save it as `WEBHOOK_SECRET`.
3. **Permissions**
   - **Issues**: Read and write (PR comments use the Issues comments API).
   - **Pull requests**: Read.
   - **Metadata**: Read (default).
4. **Subscribe to events**: **Pull request** (the app filters to `opened` and `edited` by default).
5. **Install** the app on the account or org that owns the repositories you want checked.
6. Note the **App ID** and generate/download a **private key** (PEM).

### If comments fail with `403` / “Resource not accessible by integration”

The installation token can call the API, but **creating** an issue comment needs **Issues: Read and write** on the app, and the install must **accept** that permission.

1. **GitHub App** → your app → **Permissions & events**: set **Repository permissions → Issues** to **Read and write**, then **Save changes**.
2. GitHub usually shows a banner that installs must be updated. Go to **Settings → Applications → Installed GitHub Apps** (or `https://github.com/settings/installations`) → your app → **Configure**.
3. Open **Permissions** (or follow the review prompt) and **Approve** / **Save** so the new scopes apply to **Alaa-portfolio** (or “All repositories”).
4. Trigger the webhook again.

If Issues is already “Read and write”, try **Configure** once and save anyway, or reinstall the app on that account.

## Configuration

Copy [.env.example](.env.example) to `.env` and set:

| Variable | Description |
|----------|-------------|
| `GITHUB_APP_ID` | Numeric App ID from the app settings page |
| `GITHUB_APP_PRIVATE_KEY` | PEM on **one line** with literal `\n` between lines, or base64 of the full `.pem` |
| `GITHUB_APP_PRIVATE_KEY_FILE` | Optional path inside the container to a mounted `.pem` (use instead of inline key; easier with Docker) |
| `WEBHOOK_SECRET` | Same value as in the GitHub App webhook settings |
| `COMMENT_SKIP_IF_CLEAN` | If `true` (default), no comment is posted when Hunspell finds no issues |
| `SKIP_WEBHOOK_VERIFY` | If `true`, skips `X-Hub-Signature-256` checks (**local dev only**; unsafe in production) |

Optional paths (defaults match Debian/Ubuntu dictionary packages):

- `HUNSPELL_DIC_PATH` → `hunspell_dic_path` (default `/usr/share/hunspell/en_US.dic`)
- `HUNSPELL_AFF_PATH` → `hunspell_aff_path` (default `/usr/share/hunspell/en_US.aff`)

## Run with Docker

```bash
docker build -t pr-typo-bot .
docker run --env-file .env -p 8000:8000 pr-typo-bot
```

**Important:** The image **copies** `app/` at build time. After any change under `app/`, **rebuild** before `docker run`, or the container still runs old code (e.g. outdated `config.py`). Stop the old container, then:

```bash
docker build -t pr-typo-bot .
docker run --env-file .env -p 8000:8000 pr-typo-bot
```

If you are unsure the image is fresh: `docker build --no-cache -t pr-typo-bot .`

**`docker run --env-file` and the private key:** Docker’s env file format does **not** support a PEM pasted across multiple lines (each line must look like `KEY=value`, so extra lines break parsing). Either:

- Put the key on **one line** with `\n` where the line breaks were (see [.env.example](.env.example)), or  
- Save the GitHub `.pem` on the host and **mount** it, then set `GITHUB_APP_PRIVATE_KEY_FILE` to the path **inside the container**:

```bash
docker run --env-file .env -v /absolute/path/to/your-app.private-key.pem:/run/github-app-key.pem:ro -p 8000:8000 pr-typo-bot
```

In `.env`, use `GITHUB_APP_PRIVATE_KEY_FILE=/run/github-app-key.pem` and remove or leave empty `GITHUB_APP_PRIVATE_KEY`.

Expose port **8000** behind HTTPS at your reverse proxy or platform.

## API

- `GET /health` — liveness check
- `POST /webhook` — GitHub webhook endpoint (expects `X-Hub-Signature-256`)

## Behavior

- On `pull_request` with `action` `opened` or `edited`, the app loads the latest PR via the REST API, normalizes title/body (strips fenced code, inline code, URLs, `@mentions`, `#123` refs), runs Hunspell, and posts a **new** comment.
- If `COMMENT_SKIP_IF_CLEAN=true` and there are no findings, **no comment** is posted (reduces noise on repeated edits).

## Local development

You need `libhunspell` and dictionaries on the host, or run inside Docker (recommended).

### Local testing with smee.io

[smee.io](https://smee.io/) gives you a public HTTPS URL. GitHub posts webhooks there; the **smee client** running on your machine forwards them to this app on `http://127.0.0.1:8000/webhook`.

1. **Create a channel**  
   Open [smee.io](https://smee.io/), click **Start a new channel**, and copy the **Webhook Proxy URL** (looks like `https://smee.io/...`).

2. **Configure the GitHub App**  
   - **Webhook URL** = that smee URL (no `/webhook` suffix on the smee host).  
   - **Webhook secret** = a long random string; put the same value in `.env` as `WEBHOOK_SECRET`.

3. **Run the bot** (from the repo root, with `.env` filled in):

   ```bash
   docker build -t pr-typo-bot .
   docker run --env-file .env -p 8000:8000 pr-typo-bot
   ```

4. **Run the smee client** (second terminal, after Node.js is installed):

   ```bash
   npm install -g smee-client
   smee -u https://smee.io/YOUR_CHANNEL -t http://127.0.0.1:8000/webhook
   ```

   Equivalent using port and path:

   ```bash
   smee -u https://smee.io/YOUR_CHANNEL -p 8000 -P /webhook
   ```

   Replace `https://smee.io/YOUR_CHANNEL` with the URL from step 1. Leave this process running while you test.

5. **Trigger an event**  
   Open or edit a PR in a repo where the app is installed; watch the container logs and the PR for a comment.

**Notes**

- `GET http://127.0.0.1:8000/health` should respond while the container is up.
- If you prefer not to install globally:  
  `npx --yes --package smee-client smee -u https://smee.io/YOUR_CHANNEL -t http://127.0.0.1:8000/webhook`
- If webhooks return **401** even with a matching secret, the relay may have **changed the JSON body** (GitHub’s signature is over exact bytes). For **local dev only**, set `SKIP_WEBHOOK_VERIFY=true` in `.env` (see [.env.example](.env.example)). **Never** use that in production.
- smee is for **development**; use a real host URL for production.

## License

MIT (add a `LICENSE` file if you need a formal license.)
