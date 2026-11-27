import os

from dotenv import load_dotenv

load_dotenv()

BASE_URL = "https://aktunotes.in"
MONGO_URI = os.getenv("MONGO_URI", "mongodb+srv://niya90863_db_user:H4zz0UvnhY7WVpP7@cluster0.pkrxbuc.mongodb.net/")
DB_NAME = "pyq_finder"

UPLOAD_ROOT = "uploads"
DOWNLOAD_ROOT = "db_files"
DOWNLOAD_WORKERS = max(1, int(os.getenv("DOWNLOAD_WORKERS", "8")))
DOWNLOAD_TIMEOUT = max(10, int(os.getenv("DOWNLOAD_TIMEOUT", "90")))
CLOUDINARY_TIMEOUT = max(10, int(os.getenv("CLOUDINARY_TIMEOUT", "120")))






CLOUDINARY_CLOUD_NAME = os.getenv("CLOUDINARY_CLOUD_NAME", "ythqqsbw")
CLOUDINARY_API_KEY = os.getenv("CLOUDINARY_API_KEY", "865937987794759")
CLOUDINARY_API_SECRET = os.getenv("CLOUDINARY_API_SECRET", "97TYY87-i2ydUw-8qILDriJJUfA")
CLOUDINARY_FOLDER = os.getenv("CLOUDINARY_FOLDER", "pyq")

COURSES = [
    {"name": "B.Tech", "slug": "btech"},
    # {"name": "M.Tech", "slug": "mtech"},
    # {"name": "B.Pharm", "slug": "bpharm"},
    # {"name": "M.Pharm", "slug": "mpharm"},
    # {"name": "BCA", "slug": "bca"},
    # {"name": "MCA", "slug": "mca"},
    # {"name": "BBA", "slug": "bba"},
    # {"name": "MBA", "slug": "mba"},
    # {"name": "B.Arch", "slug": "barch"},
    # {"name": "Integrated M.Tech", "slug": "mtech-integrated"},
    # {"name": "Integrated MBA", "slug": "mba-integrated"},
    # {"name": "Integrated MCA", "slug": "mca-integrated"},
    # {"name": "BFA", "slug": "bfa"},
    # {"name": "BFAD", "slug": "bfad"},
    # {"name": "BHMCT", "slug": "bhmct"},
    # {"name": "B.Voc", "slug": "bvoc"},
    # {"name": "MURP", "slug": "murp"},
]

PYQ_TITLE = "Complete Last 10 Year PYQ (2016-2026)"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/126.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,*/*",
    "Referer": BASE_URL,
}
