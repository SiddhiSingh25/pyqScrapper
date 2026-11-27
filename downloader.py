# import os
# import re
# import zipfile

# import requests

# from cloudinary_uploader import upload_pdf
# from config import (
#     BASE_URL,
#     CLOUDINARY_TIMEOUT,
#     DOWNLOAD_ROOT,
#     DOWNLOAD_TIMEOUT,
#     UPLOAD_ROOT,
# )


# def safe_filename(value: str) -> str:
#     return re.sub(r"[^a-zA-Z0-9_-]+", "_", value).strip("_")


# def download_and_store_pyq(
#     session,
#     resource_id,
#     course_slug,
#     branch_slug,
#     semester,
#     subject_slug,
# ):
#     if not resource_id:
#         return None

#     course_dir = safe_filename(course_slug)
#     branch_dir = safe_filename(branch_slug)
#     subject_dir = safe_filename(subject_slug)

#     folder = os.path.join(
#         UPLOAD_ROOT,
#         course_dir,
#         branch_dir,
#         str(semester),
#         subject_dir,
#     )

#     os.makedirs(folder, exist_ok=True)

#     resource_suffix = safe_filename(str(resource_id))
#     pdf_path = os.path.join(
#         folder,
#         f"{subject_dir}_{resource_suffix}_pyq.pdf",
#     )
#     download_url = f"{BASE_URL}/api/download/{resource_id}"

#     print(f"      Downloading resource {resource_id} ({subject_slug})", flush=True)
#     response = session.get(
#         download_url,
#         headers={"Referer": BASE_URL},
#         stream=True,
#         timeout=(15, DOWNLOAD_TIMEOUT),
#     )
#     response.raise_for_status()

#     temp_path = pdf_path + ".part"

#     with open(temp_path, "wb") as file:
#         for chunk in response.iter_content(chunk_size=256 * 1024):
#             if chunk:
#                 file.write(chunk)

#     print(f"      Extracting files from resource {resource_id}", flush=True)
#     if not zipfile.is_zipfile(temp_path):
#         os.remove(temp_path)
#         raise ValueError(f"Downloaded file is not a valid ZIP: {resource_id}")

#     pdf_files = []

#     with zipfile.ZipFile(temp_path, "r") as archive:
#         extract_root = os.path.realpath(folder)

#         for member in archive.infolist():
#             target = os.path.realpath(os.path.join(folder, member.filename))

#             if os.path.commonpath([extract_root, target]) != extract_root:
#                 raise ValueError(f"Unsafe ZIP entry: {member.filename}")

#         archive.extractall(folder)

#         pdf_files = [
#             os.path.join(folder, name)
#             for name in archive.namelist()
#             if name.lower().endswith(".pdf") and not name.endswith("/")
#         ]

#     os.remove(temp_path)

#     if not pdf_files:
#         print(f"      No PDF found in resource {resource_id}", flush=True)
#         return {
#             "localPdfPath": None,
#             "cloudinary": None,
#             "fileCount": 0,
#         }

#     # Keep one canonical local PDF and upload it to Cloudinary.
#     local_pdf = pdf_files[0]

#     if local_pdf != pdf_path:
#         os.replace(local_pdf, pdf_path)
#         local_pdf = pdf_path

#     public_id = CLOUD_FOLDER(
#         course_slug,
#         branch_slug,
#         semester,
#         subject_slug,
#         resource_id,
#     )
#     print(f"      Uploading resource {resource_id} to Cloudinary", flush=True)
#     cloudinary_result = upload_pdf(
#         local_pdf,
#         public_id=public_id,
#         timeout=CLOUDINARY_TIMEOUT,
#     )

#     return {
#         "localPdfPath": os.path.relpath(local_pdf, os.getcwd()),
#         "cloudinary": cloudinary_result,
#         "fileCount": len(pdf_files),
#     }


# def CLOUD_FOLDER(
#     course_slug,
#     branch_slug,
#     semester,
#     subject_slug,
#     resource_id,
# ):
#     return "/".join(
#         [
#             safe_filename(course_slug),
#             safe_filename(branch_slug),
#             str(semester),
#             safe_filename(subject_slug),
#             safe_filename(str(resource_id)),
#         ]
#     )








import os
import re
import shutil
import zipfile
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
    pdf_path = os.path.join(
        folder,
        f"{subject_dir}_{resource_suffix}_pyq.pdf",
    )

    download_url = f"{BASE_URL}/api/download/{resource_id}"
    temp_path = pdf_path + ".zip.part"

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
                    "fileCount": 0,
                    "skipped": True,
                }

            # If multiple PDFs exist, keep the newest eligible one.
            recent_pdfs.sort(key=lambda item: item[0], reverse=True)
            selected_year, selected_member = recent_pdfs[0]

            print(
                f"      Keeping PDF from {selected_year}",
                flush=True,
            )

            # Read the selected PDF directly from the ZIP.
            # Old PDFs are never extracted or stored.
            with archive.open(selected_member) as source:
                with open(pdf_path, "wb") as destination:
                    shutil.copyfileobj(source, destination)

        public_id = CLOUD_FOLDER(
            course_slug,
            branch_slug,
            semester,
            subject_slug,
            resource_id,
        )

        print(
            f"      Uploading resource {resource_id} to Cloudinary",
            flush=True,
        )

        cloudinary_result = upload_pdf(
            pdf_path,
            public_id=public_id,
            timeout=CLOUDINARY_TIMEOUT,
        )

        return {
            "localPdfPath": os.path.relpath(pdf_path, os.getcwd()),
            "cloudinary": cloudinary_result,
            "fileCount": len(recent_pdfs),
            "year": selected_year,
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
):
    return "/".join(
        [
            safe_filename(course_slug),
            safe_filename(branch_slug),
            str(semester),
            safe_filename(subject_slug),
            safe_filename(str(resource_id)),
        ]
    )
