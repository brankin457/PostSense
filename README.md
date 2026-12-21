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

The project reads local credentials from `.env` and stores the SQLite database and downloaded media under `data/`.
