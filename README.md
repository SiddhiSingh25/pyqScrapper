# AKTU PYQ Scraper

This project crawls AKTU Notes, saves every PYQ PDF locally in `uploads/`, uploads it to Cloudinary, and stores metadata in MongoDB.

## Setup

```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

Add your Cloudinary credentials to `.env`.

## Run

```bash
python main.py
```

Paper downloads and Cloudinary uploads run concurrently, with four workers by
default. Set `DOWNLOAD_WORKERS` in the environment to change the worker count
(for example, `DOWNLOAD_WORKERS=6`). Catalog discovery remains sequential.

## Run from the web page

```bash
python web_app.py
```

Open `http://127.0.0.1:8000` and click **Start full scrape**. The page shows the
scraper status and console output. It runs the same full workflow as
`python main.py`; MongoDB and Cloudinary credentials must be configured first.
The web server listens on this computer only.

## Output

PDFs are stored under:

```text
uploads/<course>/<branch>/<semester>/<subject>/<subject>_<resource-id>_pyq.pdf
```

MongoDB collections:

- `courses` (`name`, `shortName`)
- `branches` (`courseId`, `name`, `shortName`)
- `subjects` (`name`, `slug`, `aliases`)
- `curriculums` (`courseId`, `branchId`, `subjectId`, `subjectCode`)
- `questionPapers` (`curriculumIds`, `fileAssetId`)
- `fileAssets` (`url`)
