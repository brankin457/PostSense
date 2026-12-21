# PostSense Development Recap — December 21, 2026

*Today's goal: Get PostSense's data organized so I can start doing meaningful statistical analysis.*

## What I Worked On Today

Today was mostly about building a stronger foundation for PostSense. I made progress on how the project is organized, improved image analysis, and started connecting all the information I've collected into something that can eventually be used for statistical research.

### 1. Organized the project

I reorganized the project into smaller, more organized folders based on what each part of PostSense does.

Instead of having everything scattered around, the code is now separated into areas like:
- Instagram connections and data collection.
- Image analysis and feature extraction.
- Statistical analysis.
- Database storage.
- Dashboard pages and components.
- Future recommendations and predictions.

I also updated imports and file paths so everything would continue working after the move.

**Why this matters:** As PostSense gets bigger, I need to be able to add features without turning the entire project into one giant mess.

### 2. Fixed the Instagram connection button

I found that the dashboard's Instagram connection button was pointing to an incomplete URL.

I fixed the URL setup so it can correctly direct users to the FastAPI authentication service.

I also added tests to make sure the URL works with both the default settings and an optional custom URL.

The login route was tested using dummy credentials, but the full real Instagram login process has not yet been verified.

### 3. Improved photo analysis

I added a way for PostSense to measure image sharpness and blur.

Previously, the analyzer had a `blur_score` field, but it wasn't actually calculating anything. I updated the image analyzer and increased its version from 1.0 to 1.1.

I also added tests to check that:
- Sharp images score differently from blurred images.
- Grayscale images work.
- Low-detail images don't break the calculation.
- Tiny and invalid images are handled properly.
- The new measurements still fit the expected data structure.

All 9 image-analysis tests passed.

### 4. Made decisions about carousel analysis

I spent time figuring out how PostSense should handle Instagram carousel posts.

The big decision: **A carousel is one post, not ten separate posts.**

If a carousel receives 100 likes, those 100 likes belong to the post as a whole. I should never count them once for every image.

I established two analysis options:

- **First-slide mode:** Analyze the earliest image in the carousel. This will be the default.
- **All-slides mode:** Analyze every available image and summarize its visual characteristics.

I also established rules for missing images, videos, and incomplete feature data so PostSense doesn't accidentally make assumptions.

### 5. Built the new post analysis dataset

This was the biggest new coding milestone today!

I added two files:

- `postsense/analytics/post_analysis_dataset.py`
- `tests/test_post_analysis_dataset.py`

The new dataset builder takes information that was previously stored separately and organizes it into two datasets:

**Post-level data:** One row per Instagram post, including its performance numbers and visual summaries.

**Slide-level data:** One row per available image in a carousel, keeping individual image measurements.

It also keeps track of missing information, image coverage, and which carousel analysis mode is being used.

A few important details:
- Missing information stays missing instead of being changed to zero.
- A post without image measurements is still included.
- Likes and comments aren't duplicated across carousel slides.
- Color palettes and other information that shouldn't be averaged stay attached to individual slides.
- Duplicate post IDs are rejected.

The dataset builder is currently independent of the dashboard. I've built and tested it, but haven't connected it to the rest of the application yet.

## What I Tested

I ran several checks to make sure today's changes didn't break anything.

| Test or check | Result |
|---|---|
| New dataset builder tests | 15 passed |
| Image-analysis tests | 9 passed |
| Python syntax checks | Passed across 52 files |
| Dataset built in first-slide mode | 27 posts |
| Dataset built in all-slides mode | 27 posts |
| Slide-level dataset | 169 image records |
| Database integrity check | Passed; unchanged |
| Existing media files | Left untouched |
| Instagram API requests | None made |

My existing database contained 27 posts and 169 stored image assets. Five posts currently had completed visual feature data.

That means I can test the new dataset structure, but I still need more analyzed images before I can draw meaningful conclusions about visual performance.

## What I Have NOT Done Yet

A few things are important to remember:

- The new dataset builder is not connected to the dashboard.
- The carousel preference is not yet saved per account.
- The dashboard does not yet have a carousel-analysis toggle.
- I haven't started building the new descriptive statistics using this dataset.
- I haven't completed a real Instagram OAuth login test.
- I haven't run a new image extraction across the existing database.

I also left the existing database, media files, `.env`, `.git`, and `.venv` untouched during the latest dataset-builder work.

## Where to Pick Up Next

My next steps are:

1. Connect `post_analysis_dataset.py` to `services/dashboard.py`.
2. Add a saved carousel-analysis preference for each Instagram account.
3. Add a dashboard toggle for first-slide vs. all-slides analysis.
4. Start building descriptive statistics from the new dataset.
5. Begin exploring relationships between image characteristics and post performance.
6. Gradually introduce more advanced statistical methods as I collect more data.

## A Note to Future Me

Today was about getting PostSense ready for the next big phase: actually analyzing the relationship between what a photo looks like and how people respond to it.

I've moved from collecting information and measuring individual images toward combining everything into a dataset that can support real statistical analysis.

The new dataset builder is an important bridge between image processing and statistics. It keeps post-level performance separate from individual carousel slides, handles missing information carefully, and gives me a consistent starting point for future analysis.

**Next time: Connect the new dataset to the dashboard and start making sense of the data!**