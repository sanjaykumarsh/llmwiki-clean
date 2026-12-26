# LLMwiki

LLMwiki turns your documents into a linked wiki. Upload a document and Google Gemini writes a summary page, creates or updates pages for the main ideas, and links them together. You can then read the wiki, ask it questions and see how the pages connect.

## What it does

- **Builds pages from documents**: PDF, Word (`.docx`), text, Markdown and HTML files
- **Answers questions** from the wiki, naming the pages it used. Useful answers can be saved as new pages
- **Checks the wiki** for broken links, pages nothing links to, contradictions and gaps
- **Shows an interactive graph** of how pages connect
- **Lets you edit** any page as Markdown
- **Keeps projects separate**, and lets you share one with other users as read-only or read-write

## Get started

You need a [Gemini API key](https://aistudio.google.com/apikey), and either Docker or Python 3.11 or newer.

### With Docker

```bash
git clone https://github.com/sanjaykumarsh/llmwiki-clean.git
cd llmwiki-clean
docker compose up -d
```

### With Python

```bash
git clone https://github.com/sanjaykumarsh/llmwiki-clean.git
cd llmwiki-clean
python -m venv .venv
.venv\Scripts\Activate.ps1      # Windows
source .venv/bin/activate       # macOS or Linux
pip install -r requirements.txt
python server.py
```

### First steps

1. Open http://localhost:8000 and create your account. **The first account created is the owner**: only it can change the Gemini key, so create yours before anyone else can connect.
2. Click the **Settings** gear and add your Gemini API key.
3. Create a project.
4. Click **Add** under *Raw Sources* and upload a document.
5. Select the document and click **Compile Into Wiki**.
6. Read the new pages, open **Interactive Graph**, or ask something in the **Query** tab.

The model can be changed at the top right: Gemini 3.5 Flash-Lite is the fast default, and Gemini 3.8 Flash suits harder questions.

## Settings

Everything is optional. To change a setting, copy `.env.example` to `.env` and edit it.

| Setting | What it does |
|---|---|
| `GEMINI_API_KEY` | Your Gemini key, if you prefer not to add it in the app |
| `SECRET_KEY` | Signs logins. Created for you if empty; example and short keys are refused |
| `HOST`, `PORT` | Address and port without Docker. The default is this computer only, port 8000 |
| `LLMWIKI_PORT` | Port with Docker |
| `DATABASE_URL` | Where the SQLite database is kept, without Docker |
| `CORS_ORIGINS` | Other websites allowed to call the API. None by default |

## Privacy and security

- The text of your documents and wiki pages is sent to Google Gemini when you build pages, ask questions or check the wiki. Don't upload anything you may not share with Google.
- The server accepts connections only from this computer unless you change that. Before opening it to others, put it behind HTTPS.
- Passwords are stored as bcrypt hashes, and sign-ins last 30 minutes.
- Keep `.env` and `llmwiki.db` private. Git ignores both.

## How it works

| File | Purpose |
|---|---|
| `server.py` | FastAPI server: pages, projects, uploads and the API |
| `agent.py` | Gemini prompts for building pages, answering and checking |
| `auth.py`, `settings.py` | Sign-in, and saved settings |
| `database.py` | SQLite tables: users, projects, memberships, wiki pages, documents |
| `index.html`, `app.js`, `styles.css` | The web page, with a D3.js graph |
| `wiki_schema.md` | The rules Gemini follows when writing pages |

Pages use `[[page-name]]` links and front matter, the same style as Obsidian. They are stored in the database, not as files.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

The tests don't call Gemini, so they need no key.

## More guides

- [Quick start](QUICKSTART.md) and [quick reference](QUICK_REFERENCE.md)
- [Installation](INSTALL.md), [Docker](DOCKER_GUIDE.md) and the [deployment checklist](DEPLOYMENT_CHECKLIST.md)
- [API reference](API_REFERENCE.md). The running server also shows its API at http://localhost:8000/docs
- [Database and projects](SQLITE_MIGRATION.md)

## License

Licensed under the [Apache License 2.0](LICENSE).
