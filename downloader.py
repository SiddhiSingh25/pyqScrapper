import os
import re
import shutil
import zipfile
from collections import Counter
from datetime import datetime

from cloudinary_uploader import upload_pdf
from config import (
    BASE_URL,
    CLOUDINARY_TIMEOUT,
    DOWNLOAD_TIMEOUT,
    UPLOAD_ROOT,
)


CURRENT_YEAR = datetime.now().year
KEEP_YEARS = 5
MAX_PDFS = 5
MIN_YEAR = CURRENT_YEAR - KEEP_YEARS + 1


def safe_filename(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]+", "_", value).strip("_")


def get_pdf_year(filename: str):
    """Extract a four-digit year from a PDF filename."""
    basename = os.path.basename(filename)
    years = re.findall(r"(?<!\d)(?:19|20)\d{2}(?!\d)", basename)

    if not years:
        return None

    return int(years[0])


def is_recent_pdf(filename: str) -> bool:
    year = get_pdf_year(filename)
    return year is not None and MIN_YEAR <= year <= CURRENT_YEAR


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

    resource_suffix = safe_filename(str(resource_id))
    download_url = f"{BASE_URL}/api/download/{resource_id}"
    temp_path = os.path.join(
        folder,
        f"{subject_dir}_{resource_suffix}_pyq.zip.part",
    )

    print(
        f"      Downloading resource {resource_id} ({subject_slug})",
        flush=True,
    )

    try:
        response = session.get(
            download_url,
            headers={"Referer": BASE_URL},
            stream=True,
            timeout=(15, DOWNLOAD_TIMEOUT),
        )
        response.raise_for_status()

        with open(temp_path, "wb") as file:
            for chunk in response.iter_content(chunk_size=256 * 1024):
                if chunk:
                    file.write(chunk)

        if not zipfile.is_zipfile(temp_path):
            raise ValueError(
                f"Downloaded file is not a valid ZIP: {resource_id}"
            )

        extracted_files = []

        with zipfile.ZipFile(temp_path, "r") as archive:
            # Only consider PDFs whose filenames contain a recent year.
            recent_pdfs = []

            for member in archive.infolist():
                if member.is_dir():
                    continue

                if not member.filename.lower().endswith(".pdf"):
                    continue

                year = get_pdf_year(member.filename)

                if year is not None and MIN_YEAR <= year <= CURRENT_YEAR:
                    recent_pdfs.append((year, member))

            if not recent_pdfs:
                print(
                    f"      Skipping resource {resource_id}: "
                    f"no PDF from {MIN_YEAR}-{CURRENT_YEAR}",
                    flush=True,
                )
                return {
                    "localPdfPath": None,
                    "cloudinary": None,
                    "files": [],
                    "fileCount": 0,
                    "skipped": True,
                }

            # Keep up to the 5 most recent eligible PDFs.
            recent_pdfs.sort(key=lambda item: item[0], reverse=True)
            selected_pdfs = recent_pdfs[:MAX_PDFS]
            year_totals = Counter(year for year, _ in selected_pdfs)
            year_indices = Counter()

            selected_years = [year for year, _ in selected_pdfs]
            print(
                f"      Keeping {len(selected_pdfs)} PDF(s) from {selected_years}",
                flush=True,
            )

            # Read only the selected PDFs directly from the ZIP.
            # Old or excess PDFs are never extracted or stored.
            for selected_year, selected_member in selected_pdfs:
                if year_totals[selected_year] > 1:
                    year_indices[selected_year] += 1
                    year_tag = f"{selected_year}_{year_indices[selected_year]}"
                else:
                    year_tag = str(selected_year)

                pdf_path = os.path.join(
                    folder,
                    f"{subject_dir}_{resource_suffix}_{year_tag}_pyq.pdf",
                )

                with archive.open(selected_member) as source:
                    with open(pdf_path, "wb") as destination:
                        shutil.copyfileobj(source, destination)

                extracted_files.append((selected_year, year_tag, pdf_path))

        uploaded_files = []

        for selected_year, year_tag, pdf_path in extracted_files:
            public_id = CLOUD_FOLDER(
                course_slug,
                branch_slug,
                semester,
                subject_slug,
                resource_id,
                year_tag=year_tag,
            )

            print(
                f"      Uploading resource {resource_id} ({year_tag}) to Cloudinary",
                flush=True,
            )

            cloudinary_result = upload_pdf(
                pdf_path,
                public_id=public_id,
                timeout=CLOUDINARY_TIMEOUT,
            )

            uploaded_files.append(
                {
                    "localPdfPath": os.path.relpath(pdf_path, os.getcwd()),
                    "cloudinary": cloudinary_result,
                    "year": selected_year,
                }
            )

        return {
            "files": uploaded_files,
            "localPdfPath": uploaded_files[0]["localPdfPath"],
            "cloudinary": uploaded_files[0]["cloudinary"],
            "fileCount": len(recent_pdfs),
            "selectedCount": len(uploaded_files),
            "year": uploaded_files[0]["year"],
            "skipped": False,
        }

    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


def CLOUD_FOLDER(
    course_slug,
    branch_slug,
    semester,
    subject_slug,
    resource_id,
    year_tag=None,
):
    parts = [
        safe_filename(course_slug),
        safe_filename(branch_slug),
        str(semester),
        safe_filename(subject_slug),
        safe_filename(str(resource_id)),
    ]
    if year_tag is not None:
        parts.append(safe_filename(str(year_tag)))
    return "/".join(parts)
