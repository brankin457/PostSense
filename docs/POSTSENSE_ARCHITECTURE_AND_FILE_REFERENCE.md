# PostSense — Architecture, File Reference & Development Notes

**Document purpose:** Explain the PostSense codebase, its architecture, major functions, libraries, and current development status.

**Project:** PostSense  
**Application:** Instagram visual analytics and statistical research platform  
**Primary language:** Python  
**Dashboard:** Streamlit  
**Authentication service:** FastAPI

---

# 1. Project Overview

PostSense is designed to help businesses and content creators understand how visual characteristics of social media content relate to audience engagement.

Rather than only reporting likes, comments, and views, PostSense aims to analyze the visual properties of individual posts and investigate statistical relationships between those properties and performance.

The long-term goal is to provide:
- Automated image-feature extraction.
- Visual and text analysis.
- Object and subject detection.
- Carousel-aware analytics.
- Advanced statistical inference.
- Predictive modeling.
- Data-driven creative recommendations.

PostSense is being designed as a research-oriented analytics platform. Its results should communicate sample sizes, uncertainty, missing data, and statistical limitations rather than presenting every observed relationship as a proven fact.

# 2. High-Level Architecture

The application is organized into separate functional packages.

```text
PostSense/
│
├── streamlit_app.py
├── requirements.txt
├── README.md
├── .env
│
├── postsense/
│   ├── analytics/
│   ├── config/
│   ├── dashboard/
│   ├── features/
│   ├── integrations/
│   ├── persistence/
│   ├── recommendations/
│   └── services/
│
├── data/
│   ├── account_profiles/
│   ├── media/
│   ├── processed/
│   ├── raw/
│   └── postsense.db
│
├── scripts/
├── tests/
├── docs/
└── models/
```

## Data flow

1. The Streamlit dashboard reads local configuration and displays its seven pages.
2. The separately hosted FastAPI application handles the Instagram login and callback.
3. The callback lists the professional accounts available to the authorization and, when needed, lets the user choose one.
4. The integration retrieves that account's profile and posts, downloads supported image media, and saves owner/account-scoped records to SQLite.
5. Image features are extracted only after a user requests an analysis in Photo Lab. First-photo analysis is the default; remaining carousel images are optional.
6. The dashboard keeps the selected account in Streamlit session state and runs lightweight scoring, comparisons, and readiness checks. Bootstrap analysis runs only after a request on the Statistical Analysis page.
7. The pure post-level dataset builder can combine post, image-slide, feature, and metric inputs, but is not yet connected to the dashboard service.
8. Dashboard pages display the current analyses and image measurements.

The architecture separates data collection, image processing, storage, statistical computation, and presentation. This allows each component to evolve independently.

# 3. Folder and File Reference

## Root directory

### `streamlit_app.py`
Main application entry point.

Responsibilities:
- Initialize the Streamlit application.
- Configure the dashboard.
- Register the seven dashboard pages.
- Manage navigation.
- Connect the dashboard to authentication and application services.

### `requirements.txt`
Defines the Python dependencies required by the application.

### `README.md`
Provides project setup, launch instructions, and general project documentation.

### `.env`
Contains local Meta OAuth configuration and may contain the legacy Instagram
credential imported during startup. It must never be committed or exposed;
new connection tokens are kept in the ignored local credentials database.

### `.gitignore`
Specifies files and folders Git should exclude, including sensitive configuration and local development artifacts.

### `TrackedPhotoVariables.txt`
Project reference file for tracked photo variables.

---

## `postsense/analytics/`

This package contains statistical calculations and analysis logic.

Its responsibility is to turn stored post and visual data into meaningful statistical results.

### `performance_scoring.py`
Calculates relative post-performance scores using available engagement metrics.

Identified functionality:
- Selects an available performance metric based on coverage.
- Applies logarithmic scoring.
- Calculates percentiles.
- Calculates median-absolute-deviation-based robust z-scores.

These scores are relative to the current analyzed post collection. They should not automatically be interpreted as standardized cross-account performance measures.

### `comparison_groups.py`
Groups posts into comparable cohorts.

Identified functionality:
- Calculates post age.
- Derives posting periods.
- Creates age-based comparison groups.
- Compares performance percentiles within eligible groups.

### `bootstrap_analysis.py`
Evaluates the stability of post rankings through bootstrap resampling.

The existing implementation includes monthly block resampling when sufficient months are available. Its current purpose is ranking stability, not estimating causal effects or validating predictive models.

### `statistical_validation.py`
Evaluates whether available data is sufficiently developed for particular analyses.

Existing readiness checks use provisional thresholds for post counts, cohorts, months, and ranking stability. These are heuristics, not universal statistical guarantees.

### `metrics.py`
Contains basic engagement and performance calculations, including averages and totals.

Important development requirement: missing engagement metrics must remain unknown rather than being automatically interpreted as zero.

### `post_analysis_dataset.py`
Builds a mode-aware statistical dataset containing one observation per Instagram post.

This is a pure data-processing module. It does not access Streamlit, SQLite, the network, or local image files.

Its explicit `carousel_mode` argument accepts:
- `first_slide_only`
- `all_slides`

The builder produces a `PostAnalysisDataset` containing:
- Post-level rows.
- Slide-level rows.
- Dataset metadata.

First-slide mode selects the earliest available image in original carousel order. If that image lacks features, visual values remain missing.

All-slides mode retains individual slide records and aggregates appropriate numeric features into post-level summaries.

It preserves missing performance metrics, distinguishes zero from missing, and prevents engagement outcomes from being duplicated across carousel slides.

### `engagement.py`
Empty placeholder module for future engagement-specific statistical calculations.

### `image_features.py`
Empty placeholder in the analytics package for future statistical analysis of extracted image characteristics. This is distinct from the active image-processing module under `features/`.

### `performance_groups.py`
Empty placeholder for future performance grouping methods.

### `visualizations.py`
Empty placeholder for future analytics-specific visualization logic.

---

## `postsense/config/`

### `settings.py`
Centralizes application configuration.

Identified functionality:
- Defines the default FastAPI authentication base URL.
- Provides a helper for constructing the Instagram login URL.
- Supports the optional `INSTAGRAM_AUTH_BASE_URL` configuration override.

Centralized settings reduce hardcoded application URLs and make deployment configuration easier to manage.

---

## `postsense/dashboard/`

Contains the Streamlit presentation layer.

### `pages/`

Each page provides a distinct part of the PostSense dashboard.

#### `overview.py`
Main dashboard overview and summary information.

#### `performance.py`
Displays post-performance analytics.

#### `engagement.py`
Displays engagement insights.

#### `posting_trends.py`
Examines posting patterns and trends.

#### `statistical_analysis.py`
Displays statistical readiness and sample sizes immediately, and runs ranking-stability bootstrap only when requested.

This page is the intended home for the future advanced statistical analysis interface.

#### `photo_lab.py`
Provides image-feature analysis functionality and displays extracted visual measurements.

It reports first-photo, remaining-carousel, and total image coverage. Users can
request first-photo analysis or optional analysis of the remaining carousel
images; extraction does not run when the dashboard opens.

#### `photo_studio.py`
Provides the image-upload and creative workspace interface. Its existing upload functionality is not yet connected to persistent image-feature extraction.

### `components/`

Reusable dashboard interface elements.

#### `charts.py`
Reusable chart components.

#### `formatting.py`
Formatting helpers for values and dashboard output.

#### `html.py`
HTML-related presentation helpers.

#### `loading.py`
Loading indicators and progress-related interface components.

#### `status.py`
Reusable status indicators.

#### `styles.py`
Shared dashboard styling.

Separating components from individual pages helps maintain consistent presentation and reduces duplicated interface code.

---

## `postsense/features/`

Contains image-feature extraction, validation, and storage logic.

This package is responsible for converting images into structured information that can later be used by the statistical engine.

### `image_features.py`
Active image-analysis implementation.

Identified functionality:
- Opens and normalizes images using Pillow.
- Applies EXIF orientation correction.
- Converts images to RGB.
- Resizes analysis input to a maximum of 512 × 512.
- Calculates average RGB values.
- Extracts dominant colors.
- Measures brightness, saturation, contrast, color diversity, hue, and color temperature.
- Calculates highlight and shadow statistics.
- Measures edge density and image dimensions.
- Preserves the existing `sharpness` edge-filter variance proxy.
- Calculates `blur_score` as a bounded inverse-Laplacian-variance proxy; higher values indicate more blur, not universal photographic quality.

The blur/sharpness measurement was improved during development. The analyzer version was bumped from 1.0 to 1.1 so existing version 1.0 records become eligible for controlled re-extraction.

### `feature_storage.py`
Manages image-feature extraction and persistence.

Identified functions include:

**`run_feature_extraction`**
- Initializes the feature-storage schema.
- Selects all images, the first image per post, or remaining carousel images in original slide order.
- Excludes video assets and scopes every operation to the selected owner/account.
- Resolves paths under the project root.
- Checks file hashes and analyzer versions.
- Skips images that already have current completed results.
- Reports progress and pending, skipped, failed, and missing counts.
- Prevents concurrent image-analysis operations for the same account within the Streamlit process.
- Stores successful feature results.
- Records failures for individual images.

**`get_file_hash`**
Calculates a SHA-256 hash of an image file. This helps identify whether an image has changed and whether its stored features are still current.

**`get_image_feature_records`**
Retrieves completed feature records and decodes their JSON payloads.

**`get_feature_extraction_status`**
Reports hash- and analyzer-version-aware coverage for first photos, remaining
carousel photos, and all images.

### `schemas.py`
Defines Pydantic models for validating structured feature data.

Important models include:

- `ImageFeatures`: structured image measurements.
- `PostFeatures`: intended combined post-level feature representation.
- `PerformanceData`: performance metrics.
- `SubjectFeatures`: intended subject and object information.
- `CompositionFeatures`: intended composition measurements.
- `TextBrandingFeatures`: intended OCR and branding measurements.
- `AIExtractionMetadata`: extraction provenance and metadata.

Not every declared model currently has an active extraction implementation. Some are future-facing schemas.

---

## `postsense/integrations/instagram/`

Contains the Instagram integration and authentication logic.

### `authentication.py`
FastAPI authentication application. It creates and validates OAuth state,
exchanges the authorization code, and lets the user select an account when a
Meta authorization exposes more than one. Temporary tokens remain server-side;
the selected account and token are persisted by the integration. It does not
write new credentials to `.env`.

### `api.py`
Instagram data-collection functions.

Identified functionality includes:

**`fetch_instagram_data`**
Retrieves a specifically selected Instagram account and its post information.
The account ID and PostSense owner ID are passed through media and database
persistence.

**`list_instagram_accounts`**
Lists professional Instagram accounts available to the OAuth credential.

### `media_storage.py`
Downloads and stores available Instagram media assets.

Identified functionality includes:

**`download_post_media`**
Downloads image media and image children from carousel posts, records media paths, and maintains media-storage information.

Media paths and database rows include both the PostSense owner and stable
Instagram account ID. Existing media paths are reused during migration.

The current implementation skips video media children. Complete mixed-media carousel manifests are a future enhancement.

---

## `postsense/persistence/`

Responsible for database access and schema management.

### `connection.py`
Provides the database connection configuration and establishes access to the local SQLite database.

The active database is:

`data/postsense.db`

The connection helper accepts an optional database path so migration and
repository tests can use isolated temporary databases.

### `schema.py`
Defines the user, Instagram-account, account-settings, post, media, and
image-feature tables.
Posts, media, and features use composite keys scoped by owner and Instagram
account ID. Existing single-account tables are transactionally rebuilt and
their rows are assigned to the local owner without deleting historical data.

Identified functionality:

**`initialize_database`**
Creates the current tables and migrates the original schema when needed.

### `accounts.py`
Stores and retrieves owner-scoped Instagram connections. Duplicate connections
for the same user/account ID update the existing record. The legacy `.env`
connection is imported once; disconnecting an account deactivates only that
connection and leaves posts, media, and features intact.

---

## `postsense/services/`

Contains application-level orchestration.

### `dashboard.py`
Coordinates the data and calculations needed by the dashboard.

Identified responsibilities:
- Loads and analyzes the selected Instagram account.
- Applies performance scoring.
- Builds comparison groups.
- Evaluates statistical readiness.
- Uses owner/account-aware cache keys to prevent one account's data from being
  reused for another.
- Falls back to the selected account's saved data when credentials expire or
  an Instagram refresh fails.

`analyze_account` does not run image extraction or bootstrap analysis.
`run_bootstrap_analysis` preserves the existing cohort/month resampling method
and uses owner-, account-, and input-specific caching when explicitly called.

The service has not yet been connected to the new `post_analysis_dataset.py` builder.

---

## `postsense/recommendations/`

Reserved for recommendation and prediction functionality.

### `photo_ranking.py`
Empty placeholder for future image-ranking and recommendation methods.

### `prediction_model.py`
Empty placeholder for future predictive modeling.

---

## `data/`

Contains local application data.

### `postsense.db`
SQLite database containing PostSense users, Instagram connections, and
owner/account-scoped post, media, and image-feature records. Access tokens are
kept in a separate ignored local credentials database so they are not written
to this tracked analytics database.

### `instagram_credentials.db`
Local access-token storage, excluded from version control. Treat it as private
credential material; it is not encrypted by the application.

### `media/`
Locally stored image assets.

### `raw/`
Reserved for raw collected data.

### `processed/`
Reserved for processed data outputs.

### `account_profiles/`
Contains account-specific profile information.

Database and media files should be protected during development and should never be casually overwritten during testing.

---

## `tests/`

Contains offline tests for application functionality.

### `test_settings.py`
Tests authentication URL configuration, including default, override, and empty-override behavior.

### `test_image_features.py`
Tests image-feature calculations using synthetic fixtures.

### `test_post_analysis_dataset.py`
Tests post-level dataset assembly and carousel behavior.

It covers:
- First-slide-only mode.
- All-slides mode.
- Multiple carousel slides.
- Mixed image/video carousel handling.
- Missing image features.
- Missing performance metrics.
- Zero versus missing engagement values.
- Post-level observation uniqueness.
- Numeric feature aggregation.

### `test_multi_account.py`
Tests duplicate-safe connections, owner/account data separation, OAuth account
selection, account switching/cache isolation, saved-data fallback, empty
accounts, and safe single-account disconnection using local databases and
mocked API responses.

### `test_on_demand_analysis.py`
Tests that lightweight dashboard analysis does not call bootstrap, bootstrap
results are account/input-specific, and first/remaining image selection,
video exclusion, hash/version skips, failures, progress, retries, and duplicate
operation prevention work against temporary databases.

---

## `scripts/`

### `test_analysis.py`
Live integration script for running analysis against newly retrieved Instagram data. It reads an access token from `.env` and makes network/API requests; it is not a safe offline test runner.

---

## `docs/`

Project documentation, architecture references, development notes, and technical decisions.

---

# Source-verified function and class reference

The following inventory lists the actual top-level functions and classes in the current Python source under `postsense/`, `tests/`, and `scripts/`. It was checked against the source declarations. Nested helpers are noted where relevant but are not top-level declarations.

## Analytics

| Module | Declaration | Responsibility |
|---|---|---|
| `analytics/metrics.py` | `safe_number` | Converts a value to a finite float or returns `None`. |
| | `average_metric` | Averages usable values for a selected field across posts. |
| | `engagement_total` | Adds available likes and comments; missing components contribute nothing. This can understate totals when component coverage is incomplete, so it is not equivalent to a fully observed engagement metric. |
| `analytics/performance_scoring.py` | `valid_number` | Accepts finite, nonnegative numeric values. |
| | `calculate_engagement` | Sums likes/comments and optionally shares; returns `None` when a required component is missing. |
| | `select_performance_metric` | Chooses views, likes+comments+shares, or likes+comments based on coverage. |
| | `get_metric_value` | Gets the selected metric for one post. |
| | `score_posts` | Copies posts and adds the selected value, log value, percentile, and MAD-based robust z-score. |
| `analytics/comparison_groups.py` | `calculate_post_age` | Calculates nonnegative age in days from a timestamp. |
| | `assign_age_cohort` | Assigns an age to a configured cohort. |
| | `get_posting_period` | Derives year, quarter, and year-quarter label. |
| | `build_comparison_groups` | Builds a post-level DataFrame with age cohorts and within-cohort performance percentiles; small groups are flagged. |
| | `summarize_comparison_groups` | Aggregates post counts, performance summaries, posting years, and follower-history coverage by cohort/group. |
| `analytics/bootstrap_analysis.py` | `prepare_bootstrap_data` | Prepares finite performance values, post identifiers, months, and age cohorts for resampling. |
| | `identify_observed_top_posts` | Finds the observed top fraction by score percentile. |
| | `bootstrap_one_cohort` | Resamples one cohort by month blocks when possible, otherwise by individual post, and estimates ranking stability. |
| | `bootstrap_ranking_stability` | Runs cohort-specific ranking-stability resampling and reports ineligible cohorts. |
| `analytics/statistical_validation.py` | `count_usable_posts` | Filters posts with usable values for the selected score field. |
| | `count_distinct_months` | Counts distinct parseable timestamp months. |
| | `group_posts_by_cohort` | Groups posts by an existing or timestamp-derived age cohort. |
| | `evaluate_cohorts` | Classifies cohorts using sample size, time coverage, and optional bootstrap stability. |
| | `evaluate_data_readiness` | Returns overall readiness, warnings, recommendations, cohort summaries, and provisional guidelines. |
| `analytics/post_analysis_dataset.py` | `PostAnalysisDataset` | Frozen dataclass holding post-level and slide-level DataFrames plus metadata. |
| | `_as_sequence` | Converts a non-string sequence to a list. |
| | `_post_identifier` | Resolves and validates a post identifier. |
| | `_slide_index` | Validates a positive integer slide position. |
| | `_children` | Reads carousel children and indicates whether child data was supplied. |
| | `_feature_payload` | Reads feature mappings or JSON and validates the payload shape. |
| | `_metric_value` | Resolves supported metric aliases while preserving missing/invalid values. |
| | `_image_assets` | Identifies image positions, expected child counts, and non-image child positions. |
| | `_post_age_days` | Calculates valid post age at a specified analysis time. |
| | `_feature_value_present` | Checks whether a feature value is meaningful for coverage counting. |
| | `_has_visual_values` | Determines whether any supported visual field is present. |
| | `_numeric_summary` | Calculates mean, minimum, maximum, sample standard deviation, and valid count for a numeric feature. |
| | `build_post_analysis_dataset` | Produces one row per input post, separate slide rows, and mode/coverage/missingness metadata. |

The dataset builder accepts `first_slide_only` or `all_slides`. It leaves color aggregation deferred in all-slides mode and does not copy post metrics onto slide rows. Its outputs are not currently wired into dashboard orchestration.

## Feature extraction and schemas

| Module | Declaration | Responsibility |
|---|---|---|
| `features/image_features.py` | `_estimate_blur_score` | Computes the documented inverse-Laplacian-variance blur proxy. |
| | `analyze_image` | Normalizes and analyzes one image, returning validated image measurements. |
| `features/feature_storage.py` | `get_file_hash` | Computes a SHA-256 file hash for image-change detection. |
| | `run_feature_extraction` | Analyzes all, first-per-post, or remaining-carousel images; skips current hash/version records and reports progress/results. |
| | `is_feature_extraction_running` | Checks the per-account in-process analysis lock. |
| | `get_image_feature_records` | Retrieves completed image-feature records and decodes their feature payloads. |
| | `get_feature_extraction_status` | Returns first-photo, remaining-carousel, and total coverage counts. |
| `features/schemas.py` | `PostSenseBaseModel` | Shared Pydantic configuration; rejects undeclared extra fields. |
| | `ImageFeatures` | Validates implemented image measurements, including color, lighting, dimensions, sharpness, blur score, and edge density. |
| | `SubjectFeatures` | Defines fields for faces, people, animals, objects, and main subject; extraction is not implemented. |
| | `CompositionFeatures` | Defines composition and photography descriptors; extraction is not implemented. |
| | `EmotionFeatures` | Defines estimated emotion fields; extraction is not implemented. |
| | `TextBrandingFeatures` | Defines OCR, text coverage, logo, and call-to-action fields; extraction is not implemented. |
| | `CaptionFeatures` | Defines caption-derived text fields; automated extraction is not implemented. |
| | `TimingFeatures` | Defines timezone and derived posting-time fields; dataset generation is not implemented here. |
| | `PerformanceData` | Defines separate post performance fields; this schema does not itself retrieve or persist those metrics. |
| | `AIExtractionMetadata` | Defines extraction status, model provenance, timestamp, confidence, and raw response fields. |
| | `PostFeatures` | Combines metadata and nested feature models as a future-facing post record; it is not yet the persisted dataset format. |

## Configuration, persistence, services, and Instagram integration

| Module | Declaration | Responsibility |
|---|---|---|
| `config/settings.py` | `load_credentials` | Reads local `.env` configuration through `python-dotenv`; the document task did not read `.env` values. |
| | `get_instagram_login_url` | Constructs the FastAPI login URL using the optional configured base URL or local default. |
| `persistence/connection.py` | `get_connection` | Opens a configured SQLite connection. |
| | `db_session` | Provides a context-managed database session. |
| `persistence/schema.py` | `initialize_database` | Creates owner/account-scoped tables and migrates legacy post, media, and feature records transactionally. |
| `persistence/accounts.py` | `list_accounts` | Lists a user's active Instagram account metadata without exposing credentials. |
| | `save_account_connection` | Upserts one user/account relationship and delegates the token to private storage. |
| `persistence/credentials.py` | `save_account_token` | Stores an access token in the ignored local credential database. |
| | `delete_account_token` | Removes one user's token for one Instagram account. |
| `services/dashboard.py` | `load_instagram_data` | Refreshes one account using owner/account-specific cache keys. |
| | `analyze_account` | Runs lightweight performance scoring, age-cohort comparisons, and readiness evaluation using owner/account-specific cache keys. |
| | `bootstrap_session_state_key` | Builds a stable session-state key from user, account, and the analysis input fingerprint. |
| | `run_bootstrap_analysis` | Runs and caches the existing bootstrap method when explicitly requested. |
| `integrations/instagram/api.py` | `list_instagram_accounts` | Retrieves professional accounts available to an OAuth authorization. |
| | `fetch_instagram_data` | Retrieves a selected account's profile/posts and available insights, follows pagination, then invokes account-scoped media storage. Its nested request and insight helpers are local to this function. |
| `integrations/instagram/authentication.py` | `health_check` | Serves the authentication service health endpoint. |
| | `instagram_login` | Builds the Meta authorization redirect and tracks a temporary OAuth state. |
| | `instagram_callback` | Validates callback state, exchanges the code, and lets the user choose among assigned accounts. |
| `integrations/instagram/media_storage.py` | `download_file` | Streams image content to a temporary file before replacing the destination; rejects non-image responses and returns an existing destination if encountered. |
| | `download_post_media` | Reuses or downloads image posts/carousel image children and attaches media-asset metadata; video children are skipped. |
| | `save_instagram_data` | Upserts owner/account-scoped post rows and replaces only that post's media-asset rows. |

## Dashboard pages and reusable components

| Module | Declaration | Responsibility |
|---|---|---|
| `dashboard/pages/overview.py` | `render` | Renders the overview page. |
| `dashboard/pages/performance.py` | `render` | Renders performance analysis. |
| `dashboard/pages/engagement.py` | `render` | Renders engagement information. |
| `dashboard/pages/posting_trends.py` | `render` | Renders posting trends. |
| `dashboard/pages/statistical_analysis.py` | `render` | Renders readiness and current statistical outputs. |
| `dashboard/pages/photo_lab.py` | `render` | Starts/explores image-feature extraction and displays stored image measurements. |
| `dashboard/pages/photo_studio.py` | `render` | Renders the creative/upload workspace; upload is not connected to persistent extraction. |
| `dashboard/components/charts.py` | `style_chart` | Applies shared chart styling. |
| `dashboard/components/formatting.py` | `format_number` | Formats numeric values for display. |
| `dashboard/components/html.py` | `render_html` | Renders the project's supported HTML snippets. |
| `dashboard/components/loading.py` | `show_loading_screen` | Displays the shared loading interface. |
| `dashboard/components/status.py` | `get_readiness_color`, `get_readiness_label` | Maps readiness states to display colors and labels. |
| `dashboard/components/styles.py` | `apply_global_styles` | Applies shared dashboard CSS. |

`streamlit_app.py` is module-level application setup and navigation; it has no top-level function or class declarations. It registers the seven page render functions through Streamlit navigation.

## Tests and scripts

| Module | Declaration | Responsibility |
|---|---|---|
| `tests/test_image_features.py` | `ImageFeatureBlurTests` | Offline `unittest` cases for sharpness/blur behavior and feature validation. |
| `tests/test_post_analysis_dataset.py` | `image_asset`, `image_features` | Build synthetic asset and feature fixtures. |
| | `PostAnalysisDatasetTests` | Offline tests for one-row-per-post, carousel modes, missingness, coverage, and aggregation. |
| `tests/test_settings.py` | `InstagramLoginUrlTests` | Tests default, override, and empty-override login URL construction. |

The tests use Python's standard-library `unittest`; `pytest` is not a declared or installed project dependency. `scripts/test_analysis.py` has no top-level function/class declarations. It is an executable integration script that reads an Instagram token from `.env` and makes live Instagram requests, so it is not an offline test and was not run for this documentation review.

# 4. Libraries and Technologies

The following are the exact direct dependencies declared in `requirements.txt`. Installed package metadata in the project `.venv` was checked on 2026-12-21; all ten installed versions matched their pins. The import names `PIL` and `dotenv` correspond to the distributions `Pillow` and `python-dotenv`.

| Direct dependency | Pin | Current use |
|---|---:|---|
| `altair` | `6.3.0` | Declarative dashboard charts. |
| `fastapi` | `0.165.2` | Separate authentication web application and routes. |
| `numpy` | `2.5.5` | Image calculations, numeric validation, and statistical operations. |
| `pandas` | `3.1.2` | Tabular analysis, grouping, and post-level dataset assembly. |
| `Pillow` | `13.0.0` | Image loading, normalization, and visual measurements. |
| `pydantic` | `2.14.4` | Feature model validation. |
| `python-dotenv` | `1.2.4` | Local OAuth configuration loading and one-time legacy credential import. |
| `requests` | `2.34.2` | Instagram/Meta API and media HTTP requests. |
| `streamlit` | `1.68.0` | Dashboard and page navigation. |
| `uvicorn` | `0.55.0` | ASGI server for FastAPI. |

Python 3.12.10 is the interpreter reported by the project `.venv` during this inspection. SQLite is accessed through Python's standard-library `sqlite3` module, not a separate pinned package.

## Standard-library modules

The source import scan found these Python standard-library modules; they are not `requirements.txt` dependencies: `collections` (including `collections.abc`), `contextlib`, `dataclasses`, `datetime`, `hashlib`, `html`, `json`, `math`, `mimetypes`, `os`, `pathlib`, `secrets`, `sqlite3`, `tempfile`, `typing`, `unittest`, and `urllib` (including `urllib.parse`).

## Future statistical libraries (not installed)

The following packages are not in the current requirements and were not installed in `.venv` on the inspection date. They are options for future, scoped statistical work—not current PostSense capabilities:

- **SciPy:** common hypothesis tests, probability distributions, and numerical methods.
- **statsmodels:** interpretable regression, generalized linear models, robust inference, and diagnostics.
- **scikit-learn:** predictive pipelines, clustering, preprocessing, and validation.
- **PyMC:** Bayesian and hierarchical models.
- **ArviZ:** Bayesian posterior summaries and diagnostics.

These packages should be introduced only when a specific implementation requires them.

Meta OAuth and the Instagram Graph API are external services, not Python package dependencies. Git and the `.venv` are development/environment tools, not entries in `requirements.txt`.

---

# 5. Statistical Architecture and Data Integrity

A central PostSense design principle is that an Instagram post is one statistical observation, even when it contains multiple images.

## Carousel analysis modes

### First-slide-only mode (implemented in the dataset builder)

The first available image in original carousel order represents the post's visual characteristics.

This is the default analysis mode.

### All-slides mode (implemented in the dataset builder)

All available image slides contribute to a post-level visual summary.

The system retains individual slide measurements while calculating appropriate post-level summaries.

The original post's likes, comments, shares, and other performance metrics remain attached to the post itself.

They are never copied onto each slide as independent engagement observations.

These modes are currently explicit inputs to `build_post_analysis_dataset`; there is no persisted account preference or dashboard toggle yet. All-slides mode summarizes supported numeric visual fields and retains slide-level values. RGB/hex colors are not averaged.

## Why this matters

If a carousel has five images and receives 1,000 likes, the statistical dataset must contain one post with 1,000 likes—not five separate observations with 1,000 likes each.

This prevents pseudo-replication and artificially inflated sample sizes.

## Missing-data principles

PostSense must distinguish:
- A metric that is genuinely zero.
- A metric that was not provided.
- A visual feature that has not been extracted.
- A feature that was extracted and found to be absent.

Missing values should remain explicitly missing rather than being replaced with zero.

## Statistical reporting principles

Every future statistical finding should communicate:
- Number of observations.
- Effect size.
- Uncertainty interval.
- Missing-data coverage.
- Selected carousel analysis mode.
- Important modeling assumptions.
- Whether the result is exploratory or validated.

Observational relationships should not be presented as causal effects.

---

# 6. Current Development Status

## Completed

- Project package restructuring.
- Import migration and package initialization.
- Dependency manifest.
- Dashboard navigation verification.
- Seven-page offline dashboard verification.
- FastAPI authentication entry-point repair.
- Configurable Instagram authentication base URL.
- Image-feature extraction improvement.
- Analyzer version 1.1.
- Offline image-feature tests.
- Post-level statistical dataset builder.
- Dataset-builder support for first-slide-only and all-slides modes (not yet dashboard-integrated).
- Slide-level and post-level data separation.
- Missing-data and duplicate-observation protections.
- Offline synthetic dataset tests.

## Not yet implemented

- Connecting the new post-level dataset builder to `services/dashboard.py`.
- Persisted per-account carousel preferences.
- Dashboard toggle for carousel analysis modes.
- Complete mixed-media carousel-child manifests.
- OCR and text localization.
- Object and subject detection.
- Persisted post-level feature summaries.
- Advanced regression and Bayesian analysis.
- Historical performance snapshots.
- Automated creative recommendations.

## Existing local data snapshot

The last inspected database contained:

- 27 Instagram posts.
- 169 image assets.
- 41 completed image-feature records.
- 5 posts with visual-feature data.
- 128 image assets without completed feature records.

The latest dataset integration check produced 27 post-level rows in each carousel mode and 169 slide-level rows.

These figures describe the inspected local snapshot and may change as new account data is collected.

---

# 7. Immediate Next Development Milestones

1. Review and integrate the post-level dataset builder into the dashboard service.
2. Add a persisted per-account carousel-mode preference.
3. Add a first-slide-only / all-slides control to the dashboard.
4. Display post-level and slide-level feature coverage.
5. Build descriptive statistics and exploratory visualizations.
6. Add correlation analysis and effect-size calculations.
7. Implement bootstrap uncertainty intervals and multiple-testing correction.
8. Expand image analysis through OCR, text localization, and object detection.
9. Introduce regression and Bayesian methods when sufficient data is available.

---

# 8. Architectural Philosophy

PostSense should be built around reliable data, reproducible measurements, and statistically defensible conclusions.

The goal is not simply to identify which posts performed well. The goal is to investigate which visual characteristics are associated with performance, understand uncertainty, and help creators make better-informed creative decisions.

Every image should produce structured information. Every post should produce one valid statistical observation. Every result should explain what the data supports—and what it does not.

**PostSense: Less guessing. Less analyzing. More creating.**