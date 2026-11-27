import os

import cloudinary
import cloudinary.uploader

from config import (
    CLOUDINARY_API_KEY,
    CLOUDINARY_API_SECRET,
    CLOUDINARY_CLOUD_NAME,
    CLOUDINARY_FOLDER,
)


def configure_cloudinary():
    if not all(
        [
            CLOUDINARY_CLOUD_NAME,
            CLOUDINARY_API_KEY,
            CLOUDINARY_API_SECRET,
        ]
    ):
        raise ValueError(
            "Set CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, and "
            "CLOUDINARY_API_SECRET in your .env file or environment."
        )

    cloudinary.config(
        cloud_name=CLOUDINARY_CLOUD_NAME,
        api_key=CLOUDINARY_API_KEY,
        api_secret=CLOUDINARY_API_SECRET,
        secure=True,
    )


def upload_pdf(local_path: str, public_id: str, timeout: int):
    configure_cloudinary()

    result = cloudinary.uploader.upload(
        local_path,
        public_id=f"{CLOUDINARY_FOLDER}/{public_id}",
        resource_type="raw",
        overwrite=True,
        invalidate=True,
        use_filename=False,
        unique_filename=False,
        timeout=timeout,
    )

    return {
        "publicId": result.get("public_id"),
        "url": result.get("secure_url"),
        "bytes": result.get("bytes"),
        "format": result.get("format"),
        "resourceType": result.get("resource_type"),
    }
