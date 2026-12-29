# PostSense

AI-powered creative intelligence platform for social media content analysis and recommendations.

## Run locally

Install the project dependencies:

```powershell
python -m pip install -r requirements.txt
```

Start the Streamlit dashboard:

```powershell
streamlit run streamlit_app.py
```

The Instagram authentication API runs separately:

```powershell
uvicorn postsense.integrations.instagram.authentication:app --reload
```

The dashboard connects to the local authentication API at
`http://127.0.0.1:8000` by default. If the API runs at another base URL,
set `INSTAGRAM_AUTH_BASE_URL` in `.env`; the dashboard appends
`/auth/instagram/login`.

The project reads Meta OAuth configuration (and any existing legacy Instagram
credential) from `.env`. On startup, a legacy connected account is imported
into the local SQLite database. New Instagram connections and their private
tokens are stored in an ignored local credentials database; account metadata
and account-scoped analytics remain in `data/postsense.db`. Downloaded media
remains under `data/`. Protect `.env` and local data files.

Dashboard loading runs lightweight account analytics. In Photo Lab, use
**Analyze First Photos** to analyze the first image in each post; analyzing
additional carousel images is optional. Bootstrap ranking analysis runs only
when requested from Statistical Analysis.
