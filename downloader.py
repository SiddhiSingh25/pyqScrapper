import os
import re
import zipfile

import requests

from cloudinary_uploader import upload_pdf
from config import BASE_URL, DOWNLOAD_ROOT, UPLOAD_ROOT


def safe_filename(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]+", "_", value).strip("_")


def download_and_store_pyq(
    session,
    resource_id,
    course_slug,
    branch_slug,
    semester,
    subject_slug,
):
    if not resource_id:
        return None

    course_dir = safe_filename(course_slug)
    branch_dir = safe_filename(branch_slug)
    subject_dir = safe_filename(subject_slug)

    folder = os.path.join(
        UPLOAD_ROOT,
        course_dir,
        branch_dir,
        str(semester),
        subject_dir,
    )

    os.makedirs(folder, exist_ok=True)

    pdf_path = os.path.join(folder, f"{subject_dir}_pyq.pdf")
    download_url = f"{BASE_URL}/api/download/{resource_id}"

    response = session.get(
        download_url,
        headers={"Referer": BASE_URL},
        stream=True,
        timeout=(15, 180),
    )
    response.raise_for_status()

    temp_path = pdf_path + ".part"

    with open(temp_path, "wb") as file:
        for chunk in response.iter_content(chunk_size=256 * 1024):
            if chunk:
                file.write(chunk)

    if not zipfile.is_zipfile(temp_path):
        os.remove(temp_path)
        raise ValueError(f"Downloaded file is not a valid ZIP: {resource_id}")

    pdf_files = []

    with zipfile.ZipFile(temp_path, "r") as archive:
        extract_root = os.path.realpath(folder)

        for member in archive.infolist():
            target = os.path.realpath(os.path.join(folder, member.filename))

            if os.path.commonpath([extract_root, target]) != extract_root:
                raise ValueError(f"Unsafe ZIP entry: {member.filename}")

        archive.extractall(folder)

        pdf_files = [
            os.path.join(folder, name)
            for name in archive.namelist()
            if name.lower().endswith(".pdf") and not name.endswith("/")
        ]

    os.remove(temp_path)

    if not pdf_files:
        return {
            "localPdfPath": None,
            "cloudinary": None,
            "fileCount": 0,
        }

    # Keep one canonical local PDF and upload it to Cloudinary.
    local_pdf = pdf_files[0]

    if local_pdf != pdf_path:
        os.replace(local_pdf, pdf_path)
        local_pdf = pdf_path

    cloudinary_result = upload_pdf(
        local_pdf,
        public_id=(
            f"{CLOUD_FOLDER(course_slug, branch_slug, semester, subject_slug)}"
        ),
    )

    return {
        "localPdfPath": os.path.relpath(local_pdf, os.getcwd()),
        "cloudinary": cloudinary_result,
        "fileCount": len(pdf_files),
    }


def CLOUD_FOLDER(course_slug, branch_slug, semester, subject_slug):
    return "/".join(
        [
            safe_filename(course_slug),
            safe_filename(branch_slug),
            str(semester),
            safe_filename(subject_slug),
        ]
    )
