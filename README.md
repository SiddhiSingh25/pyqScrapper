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
uploads/<course>/<branch>/<semester>/<subject>/<subject>_pyq.pdf
```

MongoDB collections:

- `courses`
- `branches`
- `subjects`
- `subjectOfferings`
- `questionPapers`

Each `questionPapers` document contains `localPdfPath` and `cloudinary.url`.
